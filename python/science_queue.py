"""Run the later ChessLab iterations, one change at a time.

The mix (03) is trained by run_mix.sh. This queue waits for its decision,
saves that result, then tests the next change on whatever was kept.
A change stays only when it scores more than 12 points out of 24 against
the current champion. At 12-12 it stays only if its mean material is at
least zero. Each finished iteration is written into results/ and pushed.
"""
from __future__ import annotations

import csv
import json
import subprocess
import time
import urllib.request
from pathlib import Path

import chess

from library_build import feature_key, phase_name

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "tools/stockfish/stockfish-linux-x86-64-universal"
STATUS = ROOT / "runs/science/status.json"
OPENINGS = ROOT / "data/library/openings"
OPENING_URL = "https://raw.githubusercontent.com/lichess-org/chess-openings/master/{name}.tsv"
CHAMPION_01 = ROOT / "runs/two-hour-tuning/transformer_latest.pt"
CHAMPION_FILE = ROOT / "runs/science/champion.json"
RULE = (
    "Keep a change only if it scores more than 12 points out of 24 against the "
    "current champion. At 12-12, keep it only when its mean material is at least 0."
)


def run(command: list[str]) -> None:
    print("RUN", " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def write_status(**fields) -> None:
    STATUS.parent.mkdir(parents=True, exist_ok=True)
    current = {}
    if STATUS.exists():
        current = json.loads(STATUS.read_text())
    current.update(fields)
    STATUS.write_text(json.dumps(current, indent=2) + "\n")


def score_csv(path: Path, name: str) -> dict:
    points = 0.0
    material = []
    with path.open() as handle:
        for row in csv.DictReader(handle):
            white = row["white"] == name
            result = row["result"]
            if result == "1/2-1/2":
                points += 0.5
            elif (result == "1-0" and white) or (result == "0-1" and not white):
                points += 1.0
            advantage = float(row["white_material_advantage"])
            material.append(advantage if white else -advantage)
    mean_material = sum(material) / len(material)
    return {"points": points, "games": len(material), "mean_material_pawns": round(mean_material, 2)}


def kept(summary: dict) -> bool:
    return summary["points"] > 12 or (
        summary["points"] == 12 and summary["mean_material_pawns"] >= 0
    )


def duel(name: str, checkpoint: Path, champion: dict, out: Path, *, book: bool, quiet: int) -> dict:
    if (out / "summary.json").exists():
        return score_csv(out / "games.csv", name)
    out.mkdir(parents=True, exist_ok=True)
    command = [
        "uv", "run", "--locked", "python", "python/iteration_matches.py",
        "--name-a", name, "--checkpoint-a", str(checkpoint),
        "--name-b", champion["name"], "--checkpoint-b", champion["checkpoint"],
        "--games", "24", "--max-plies", "80", "--opening-plies", "8",
        "--depth", "2", "--seed", "20261214", "--out-dir", str(out),
    ]
    if book:
        command.extend(["--book-for", name, "--book-plies", "16"])
        command.append("--book")
        command.extend(str(path) for path in sorted(OPENINGS.glob("*.tsv")))
    if champion.get("book"):
        command.extend(["--book-for", champion["name"]])
        if "--book" not in command:
            command.append("--book")
            command.extend(str(path) for path in sorted(OPENINGS.glob("*.tsv")))
    if quiet:
        command.extend(["--quiet-for", f"{name}={quiet}"])
    if champion.get("quiet_plies"):
        command.extend(["--quiet-for", f"{champion['name']}={champion['quiet_plies']}"])
    run(command)
    return score_csv(out / "games.csv", name)


def decide(name: str, summary: dict, run_dir: Path) -> bool:
    decision = {"rule": RULE, "versus_champion": summary, "kept": kept(summary)}
    (run_dir / "decision.json").write_text(json.dumps(decision, indent=2) + "\n")
    print(f"DECISION {name}", json.dumps(decision), flush=True)
    return decision["kept"]


def publish(slug: str, title: str, body: str, reference_files: list[Path]) -> None:
    note = ROOT / "results" / f"{slug}.md"
    note.write_text(body)
    reference = ROOT / "results/reference" / slug
    reference.mkdir(parents=True, exist_ok=True)
    for path in reference_files:
        if path.exists():
            target = reference / path.name
            target.write_bytes(path.read_bytes())
    index = ROOT / "results/README.md"
    index_line = f"- [{title}]({slug}.md)\n"
    index_text = index.read_text()
    if index_line not in index_text:
        index.write_text(index_text.replace("\n- [", f"\n{index_line}- [", 1))
    readme = ROOT / "README.md"
    readme_text = readme.read_text()
    section = f"\n## {title}\n\n{body.split('## ', 1)[-1] if body.startswith('# ') else body}\n"
    # The note starts with a title. The README gets the same sections without that title line.
    readme_body = "\n".join(body.splitlines()[2:]).strip() + "\n"
    block = f"## {title}\n\n{readme_body}\n"
    if f"## {title}\n" not in readme_text:
        marker = "## 02 · Library"
        readme_text = readme_text.replace(marker, block + marker, 1)
    intro = "Notes are short iterations:"
    if intro in readme_text and f"results/{slug}.md" not in readme_text:
        readme_text = readme_text.replace(
            intro,
            f"{intro} [{slug[:2]}](results/{slug}.md),",
            1,
        )
    readme.write_text(readme_text)
    rel = [str(note.relative_to(ROOT)), "README.md", "results/README.md"]
    rel.extend(str(path.relative_to(ROOT)) for path in reference.iterdir())
    run(["git", "add", "--", *rel])
    message = ROOT / "runs/science/commit-message.txt"
    message.write_text(f"Record {title}.\n")
    committed = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT)
    if committed.returncode != 0:
        subprocess.run(["git", "commit", "-F", str(message)], cwd=ROOT, check=True)
        trailer = subprocess.run(
            ["git", "log", "-1", "--format=%B"], cwd=ROOT, capture_output=True, text=True, check=True)
        if "Co-authored-by:" in trailer.stdout:
            subprocess.run(["git", "commit", "--amend", "-F", str(message)], cwd=ROOT, check=True)
        subprocess.run(["git", "push", "origin", "main"], cwd=ROOT, check=True)
    write_status(latest=slug)


def wait_mix() -> dict:
    decision_path = ROOT / "runs/mix-03/decision.json"
    while not decision_path.exists():
        write_status(latest="03-running", told="03-running", complete=False, needs_help=False,
                     waiting="mix decision")
        time.sleep(30)
    return json.loads(decision_path.read_text())


def note_03(decision: dict) -> str:
    versus_01 = decision["versus_01"]
    versus_02 = decision["versus_02"]
    outcome = "kept" if decision["kept"] else "rejected"
    return f"""# 03 · Mix

## What we did

One change. The piece count stays in the code. The network learns only the correction toward Stockfish's note. Same library, width 128, same 2-ply search.

## Result

The mix is {outcome}.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against 01 | {versus_01['points']} / {versus_01['games']} | {versus_01['mean_material_pawns']} |
| Against 02 | {versus_02['points']} / {versus_02['games']} | {versus_02['mean_material_pawns']} |

{RULE}

Raw tables: [reference/03-mix](reference/03-mix).
"""


def load_rows(path: Path) -> list[dict]:
    rows = []
    with path.open() as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def write_rows(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def held_keys(rows: list[dict]) -> set[str]:
    keys = set()
    for row in rows:
        if row["split"] in {"validation", "test"}:
            keys.add(feature_key(chess.Board(row["fen"])))
    return keys


def stage_played(champion: dict) -> dict:
    matches = ROOT / "runs/mix-04-matches"
    if not (matches / "positions.jsonl").exists():
        run([
            "uv", "run", "--locked", "python", "python/training_matches.py",
            "--engine", str(ENGINE), "--checkpoint", champion["checkpoint"],
            "--out-dir", str(matches), "--games", "48", "--max-plies", "60",
            "--opening-plies", "8", "--depth", "2", "--label-depth", "10",
            "--seed", "20261215",
        ])
    original = load_rows(ROOT / "data/library/labeled.jsonl")
    protected = held_keys(original)
    seen = {feature_key(chess.Board(row["fen"])) for row in original}
    extra = []
    for row in load_rows(matches / "positions.jsonl"):
        key = feature_key(chess.Board(row["fen"]))
        if key in protected or key in seen:
            continue
        seen.add(key)
        row["split"] = "train"
        row["game_id"] = "played:" + row["game_id"]
        extra.append(row)
    combined = [row for row in original if row["split"] == "train"] + extra
    combined.extend(row for row in original if row["split"] != "train")
    out_rows = ROOT / "runs/mix-04/positions.jsonl"
    write_rows(out_rows, combined)
    run_dir = ROOT / "runs/mix-04"
    if not (run_dir / "TRAINING_COMPLETE").exists():
        run([
            "uv", "run", "--locked", "python", "python/train.py",
            "--positions", str(out_rows), "--epochs", "16", "--batch-size", "128",
            "--learning-rate", "0.001", "--transformer-width", "128",
            "--transformer-trials", "1", "--residual", "--transformer-only",
            "--seed", "20261214", "--run-dir", str(run_dir),
        ])
    summary = duel("04", run_dir / "transformer_latest.pt", champion, ROOT / "runs/duel-04",
                   book=False, quiet=0)
    keep = decide("04", summary, run_dir)
    publish(
        "04-played",
        "04 · Played positions",
        f"""# 04 · Played positions

## What we did

One change, on top of the kept mix. Forty-eight games against Stockfish 19 at skill 3. Stockfish at full strength noted the positions that were reached. Those notes joined the training set. The validation and test positions stayed as they were.

## Result

This change is {"kept" if keep else "rejected"}.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against {champion['name']} | {summary['points']} / {summary['games']} | {summary['mean_material_pawns']} |

{RULE}
""",
        [run_dir / "decision.json", ROOT / "runs/duel-04/games.csv", run_dir / "training_metrics_transformer.csv"],
    )
    if keep:
        champion = {**champion, "name": "04", "checkpoint": str(run_dir / "transformer_latest.pt"),
                    "rows": str(out_rows)}
    return champion


def stage_flip(champion: dict) -> dict:
    source = Path(champion.get("rows") or ROOT / "data/library/labeled.jsonl")
    rows = load_rows(source)
    protected = held_keys(rows)
    seen = {feature_key(chess.Board(row["fen"])) for row in rows}
    added = []
    for row in rows:
        if row["split"] != "train":
            continue
        board = chess.Board(row["fen"]).mirror()
        key = feature_key(board)
        if key in protected or key in seen:
            continue
        seen.add(key)
        added.append({
            **row,
            "fen": board.fen(),
            "phase": phase_name(board),
            "source": row["source"] + "-mirror",
            "game_id": row["game_id"] + ":mirror",
            "split": "train",
        })
    out_rows = ROOT / "runs/mix-05/positions.jsonl"
    write_rows(out_rows, [row for row in rows if row["split"] == "train"] + added +
               [row for row in rows if row["split"] != "train"])
    run_dir = ROOT / "runs/mix-05"
    if not (run_dir / "TRAINING_COMPLETE").exists():
        run([
            "uv", "run", "--locked", "python", "python/train.py",
            "--positions", str(out_rows), "--epochs", "16", "--batch-size", "128",
            "--learning-rate", "0.001", "--transformer-width", "128",
            "--transformer-trials", "1", "--residual", "--transformer-only",
            "--seed", "20261214", "--run-dir", str(run_dir),
        ])
    summary = duel("05", run_dir / "transformer_latest.pt", champion, ROOT / "runs/duel-05",
                   book=False, quiet=0)
    keep = decide("05", summary, run_dir)
    publish(
        "05-flip",
        "05 · Flipped board",
        f"""# 05 · Flipped board

## What we did

One change. Each training position was mirrored, colors swapped, and added beside the original. The note stays the same because it is already from the side to move. Validation and test positions were not mirrored into the training set.

## Result

This change is {"kept" if keep else "rejected"}.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against {champion['name']} | {summary['points']} / {summary['games']} | {summary['mean_material_pawns']} |

{RULE}
""",
        [run_dir / "decision.json", ROOT / "runs/duel-05/games.csv"],
    )
    if keep:
        champion = {**champion, "name": "05", "checkpoint": str(run_dir / "transformer_latest.pt"),
                    "rows": str(out_rows)}
    return champion


def ensure_openings() -> None:
    OPENINGS.mkdir(parents=True, exist_ok=True)
    for name in "abcde":
        path = OPENINGS / f"{name}.tsv"
        if path.exists() and path.stat().st_size > 0:
            continue
        urllib.request.urlretrieve(OPENING_URL.format(name=name), path)


def stage_book(champion: dict) -> dict:
    ensure_openings()
    out = ROOT / "runs/duel-06"
    summary = duel("06", Path(champion["checkpoint"]), champion, out, book=True, quiet=0)
    run_dir = ROOT / "runs/book-06"
    run_dir.mkdir(parents=True, exist_ok=True)
    keep = decide("06", summary, run_dir)
    publish(
        "06-book",
        "06 · Opening book",
        f"""# 06 · Opening book

## What we did

One change, at play time only. The same weights as the champion. For the first 16 plies, a named opening line supplies the move when the position is in the Lichess opening list. The champion plays without that book.

## Result

This change is {"kept" if keep else "rejected"}.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against {champion['name']} | {summary['points']} / {summary['games']} | {summary['mean_material_pawns']} |

{RULE}
""",
        [run_dir / "decision.json", out / "games.csv"],
    )
    if keep:
        champion = {**champion, "name": "06", "book": True}
    return champion


def stage_quiet(champion: dict) -> dict:
    out = ROOT / "runs/duel-07"
    summary = duel("07", Path(champion["checkpoint"]), champion, out,
                   book=bool(champion.get("book")), quiet=1)
    run_dir = ROOT / "runs/quiet-07"
    run_dir.mkdir(parents=True, exist_ok=True)
    keep = decide("07", summary, run_dir)
    publish(
        "07-quiet",
        "07 · Capture extension",
        f"""# 07 · Capture extension

## What we did

One change, at play time only. The same weights. After the 2-ply search, if the last move was a capture, the side to move may play one more capture or stand pat. The champion does not get this extension.

## Result

This change is {"kept" if keep else "rejected"}.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against {champion['name']} | {summary['points']} / {summary['games']} | {summary['mean_material_pawns']} |

{RULE}
""",
        [run_dir / "decision.json", out / "games.csv"],
    )
    if keep:
        champion = {**champion, "name": "07", "quiet_plies": 1}
    return champion


def main() -> None:
    write_status(latest="03-running", told="03-running", complete=False, needs_help=False)
    decision = wait_mix()
    publish(
        "03-mix",
        "03 · Mix",
        note_03(decision),
        [ROOT / "runs/mix-03/decision.json", ROOT / "runs/duel-03-01/games.csv",
         ROOT / "runs/duel-03-02/games.csv", ROOT / "runs/mix-03/training_metrics_transformer.csv"],
    )
    if decision["kept"]:
        champion = {
            "name": "03",
            "checkpoint": str(ROOT / "runs/mix-03/transformer_latest.pt"),
            "book": False,
            "quiet_plies": 0,
            "rows": str(ROOT / "data/library/labeled.jsonl"),
        }
    else:
        champion = {
            "name": "01",
            "checkpoint": str(CHAMPION_01),
            "book": False,
            "quiet_plies": 0,
            "rows": "",
        }
    CHAMPION_FILE.write_text(json.dumps(champion, indent=2) + "\n")
    def step(name: str, function):
        nonlocal champion
        try:
            champion = function(champion)
            CHAMPION_FILE.write_text(json.dumps(champion, indent=2) + "\n")
        except Exception as error:
            current = json.loads(STATUS.read_text()) if STATUS.exists() else {}
            errors = current.get("errors", [])
            errors.append(f"{name}: {error}")
            write_status(errors=errors, needs_help=True)
            print("STAGE_FAILED", name, error, flush=True)

    if decision["kept"] and ENGINE.exists():
        step("04", stage_played)
        if champion["name"] in {"03", "04"}:
            step("05", stage_flip)
    elif decision["kept"]:
        write_status(needs_help=True, error="Stockfish binary missing, played-position stage skipped")
    step("06", stage_book)
    step("07", stage_quiet)
    write_status(latest="queue-complete", complete=True, champion=champion["name"])
    print("SCIENCE_QUEUE_COMPLETE", champion["name"], flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        write_status(needs_help=True, error=str(error), complete=False)
        raise
