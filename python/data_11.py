"""Iteration 11. One change: a hundred times more training positions.

The network stays the small residual transformer (width 128, 2 layers).
The 814 validation rows and the 816 test rows stay frozen.

New rows come first from Lichess games where a player is a grandmaster,
then from other elite games if a bucket is still open. Each game can give
an opening, a middlegame, an ending, and up to two positions after a capture.
Stockfish 19 at depth 10 writes the new lesson. The match is 24 games
against 10, with the same books and the same search on both sides.
"""
from __future__ import annotations

import csv
import io
import json
import subprocess
import zipfile
from multiprocessing import get_context
from pathlib import Path

import chess
import chess.pgn

from library_build import phase_name

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs" / "data-11"
BASE = ROOT / "runs" / "mix-05" / "positions.jsonl"
CAPTURES = ROOT / "runs" / "size-09" / "labeled.jsonl"
RAW = ROOT / "data" / "library" / "raw"
ZIPS = RAW / "elite"
ENGINE = ROOT / "tools" / "stockfish" / "stockfish-linux-x86-64-universal"
SEED = 20261214
DEPTH = 10
WORKERS = 8
TRAIN_NOW = 12_370
TRAIN_TARGET = TRAIN_NOW * 100
NEW_TARGET = TRAIN_TARGET - TRAIN_NOW
QUOTA = {
    "opening": 306_158,
    "middlegame": 428_620,
    "endgame": 244_926,
    "capture": 244_926,
}
GM_TITLES = ('[WhiteTitle "GM"]', '[BlackTitle "GM"]', '[WhiteTitle "WGM"]', '[BlackTitle "WGM"]')


def status_path() -> Path:
    return OUT / "status.json"


def write_status(**updates) -> None:
    data = {}
    if status_path().exists():
        data = json.loads(status_path().read_text(encoding="utf-8"))
    data.update(updates)
    status_path().write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def key_from_fen(fen: str) -> str:
    return " ".join(fen.split()[:4])


def is_gm_text(text: str) -> bool:
    return any(title in text for title in GM_TITLES)


def candidates(game: chess.pgn.Game) -> list[tuple[str, chess.Board]]:
    """One opening, one middlegame, one ending, and up to two captures."""
    board = game.board()
    found: dict[str, chess.Board] = {}
    for ply, move in enumerate(game.mainline_moves(), 1):
        board.push(move)
        if board.is_game_over(claim_draw=False):
            break
        phase = phase_name(board)
        if phase == "opening" and ply >= 8 and "opening" not in found:
            found["opening"] = board.copy(stack=False)
        elif phase == "middlegame" and ply >= 16 and "middlegame" not in found:
            found["middlegame"] = board.copy(stack=False)
        elif phase == "endgame" and "endgame" not in found:
            found["endgame"] = board.copy(stack=False)
    picked = [(name, position) for name, position in found.items()]
    base = found.get("middlegame") or found.get("opening") or found.get("endgame")
    if base is None:
        return picked
    captures = 0
    for move in sorted(base.legal_moves, key=lambda item: item.uci()):
        if not base.is_capture(move):
            continue
        child = base.copy(stack=False)
        child.push(move)
        if child.is_game_over(claim_draw=False) or not child.is_valid():
            continue
        picked.append(("capture", child))
        captures += 1
        if captures == 2:
            break
    return picked


def iter_games(handle, wanted):
    """Yield games whose header text passes wanted. Other games are skipped."""
    buf: list[str] = []
    saw_move = False
    for line in handle:
        if line.strip() == "" and saw_move:
            text = "".join(buf)
            buf = []
            saw_move = False
            if wanted(text):
                game = chess.pgn.read_game(io.StringIO(text))
                if game is not None:
                    yield game
            continue
        buf.append(line)
        if line[:1].isdigit():
            saw_move = True
    if buf and saw_move:
        text = "".join(buf)
        if wanted(text):
            game = chess.pgn.read_game(io.StringIO(text))
            if game is not None:
                yield game


def full(counts: dict[str, int]) -> bool:
    return all(counts[name] >= QUOTA[name] for name in QUOTA)


def accept(bucket: str, fen: str, seen: set[str], counts: dict[str, int]) -> bool:
    if counts[bucket] >= QUOTA[bucket]:
        return False
    key = key_from_fen(fen)
    if key in seen:
        return False
    seen.add(key)
    counts[bucket] += 1
    return True


def row_for(bucket: str, board: chess.Board, source: str, game_id: str) -> dict:
    suffix = "-capture" if bucket == "capture" else ""
    return {
        "fen": board.fen(),
        "phase": phase_name(board),
        "source": source + suffix,
        "game_id": game_id,
        "split": "train",
        "bucket": bucket,
    }


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=True) + "\n")
    temporary.replace(path)


def remember(rows: list[dict], seen: set[str], counts: dict[str, int]) -> None:
    for row in rows:
        seen.add(key_from_fen(row["fen"]))
        bucket = row.get("bucket")
        if bucket in counts:
            counts[bucket] += 1


def months() -> list[str]:
    found = sorted(path.name[len("lichess_elite_"):-len(".zip")] for path in ZIPS.glob("lichess_elite_*.zip"))
    if not found:
        raise SystemExit("no elite month is on disk")
    return found


def open_month(month: str):
    archive = ZIPS / f"lichess_elite_{month}.zip"
    zipped = zipfile.ZipFile(archive)
    names = [name for name in zipped.namelist() if name.endswith(".pgn")]
    if len(names) != 1:
        zipped.close()
        raise RuntimeError(f"{month} zip has {names}")
    raw = zipped.open(names[0])
    return zipped, io.TextIOWrapper(raw, encoding="utf-8", errors="replace")


def harvest(month: str, source: str, wanted, seen, counts, row_cap: int | None) -> list[dict]:
    rows: list[dict] = []
    zipped, handle = open_month(month)
    games = 0
    try:
        for game_index, game in enumerate(iter_games(handle, wanted), 1):
            if full(counts):
                break
            if row_cap is not None and len(rows) >= row_cap:
                break
            games += 1
            game_id = f"{source}-{month}:{game_index}"
            for bucket, board in candidates(game):
                fen = board.fen()
                if not accept(bucket, fen, seen, counts):
                    continue
                rows.append(row_for(bucket, board, f"{source}-{month}", game_id))
            if games % 5000 == 0:
                print(f"READ {source} {month} games={games} rows={sum(counts.values())}", flush=True)
    finally:
        handle.close()
        zipped.close()
    print(f"MONTH {source} {month} games={games} added={len(rows)}", flush=True)
    return rows


def add_known_captures(seen: set[str], counts: dict[str, int]) -> list[dict]:
    dest = OUT / "months" / "captures-09.jsonl"
    if dest.exists():
        rows = load_jsonl(dest)
        remember(rows, seen, counts)
        print(f"KEEP captures rows={len(rows)}", flush=True)
        return rows
    rows = []
    if not CAPTURES.exists():
        return rows
    with CAPTURES.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip() or counts["capture"] >= QUOTA["capture"]:
                continue
            item = json.loads(line)
            if item.get("split") != "train" or not str(item.get("source", "")).endswith("-capture"):
                continue
            if "label" not in item:
                continue
            if not accept("capture", item["fen"], seen, counts):
                continue
            item = dict(item)
            item["bucket"] = "capture"
            item["split"] = "train"
            rows.append(item)
    write_jsonl(dest, rows)
    print(f"CAPTURES kept={len(rows)}", flush=True)
    return rows


def collect() -> dict[str, int]:
    marker = OUT / "COLLECT_COMPLETE"
    state_path = OUT / "collect.json"
    if marker.exists() and state_path.exists():
        return json.loads(state_path.read_text(encoding="utf-8"))["counts"]
    seen: set[str] = set()
    counts = {name: 0 for name in QUOTA}
    with BASE.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                seen.add(key_from_fen(json.loads(line)["fen"]))
    print(f"BASE keys={len(seen)}", flush=True)
    add_known_captures(seen, counts)
    names = months()
    for index, month in enumerate(names, 1):
        dest = OUT / "months" / f"{month}-gm.jsonl"
        if dest.exists():
            rows = load_jsonl(dest)
            remember(rows, seen, counts)
            print(f"KEEP gm {month} rows={len(rows)}", flush=True)
        elif not full(counts):
            rows = harvest(month, "lichess-gm", is_gm_text, seen, counts, None)
            write_jsonl(dest, rows)
        write_status(stage="collect-gm", counts=counts, last_month=month, month_index=index)
        if full(counts):
            break
    if not full(counts):
        for index, month in enumerate(names, 1):
            dest = OUT / "months" / f"{month}-fill.jsonl"
            if dest.exists():
                rows = load_jsonl(dest)
                remember(rows, seen, counts)
                print(f"KEEP fill {month} rows={len(rows)}", flush=True)
            else:
                remaining = sum(QUOTA[name] - counts[name] for name in QUOTA)
                months_left = len(names) - index + 1
                share = max(500, remaining // max(months_left, 1))
                rows = harvest(month, "lichess-elite", lambda _text: True, seen, counts, share)
                write_jsonl(dest, rows)
            write_status(stage="collect-fill", counts=counts, last_month=month)
            if full(counts):
                break
    state = {"counts": counts, "new_rows": sum(counts.values()), "target": NEW_TARGET}
    state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    marker.write_text("ok\n", encoding="utf-8")
    print(f"COLLECT {json.dumps(counts)}", flush=True)
    return counts


def iter_new_rows():
    folder = OUT / "months"
    for path in sorted(folder.glob("*.jsonl")):
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)


def label_new() -> None:
    if (OUT / "LABEL_COMPLETE").exists():
        print("LABEL already complete", flush=True)
        return
    labels: dict[str, float] = {}
    label_path = OUT / "labels.jsonl"
    if label_path.exists():
        with label_path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    item = json.loads(line)
                    labels[item["fen"]] = float(item["label"])
    pending = []
    seen = set()
    for row in iter_new_rows():
        fen = row["fen"]
        if fen in seen:
            continue
        seen.add(fen)
        if "label" in row or fen in labels:
            continue
        pending.append(fen)
    print(f"LABEL pending={len(pending)} done={len(labels)}", flush=True)
    chunks = [pending[start:start + 80] for start in range(0, len(pending), 80)]
    if chunks:
        label_path.parent.mkdir(parents=True, exist_ok=True)
        with label_path.open("a", encoding="utf-8") as handle:
            with get_context("fork").Pool(WORKERS) as pool:
                jobs = ((chunk, str(ENGINE), DEPTH) for chunk in chunks)
                for index, labeled in enumerate(pool.imap_unordered(_label_chunk, jobs), 1):
                    for fen, label in labeled:
                        labels[fen] = label
                        handle.write(json.dumps({"fen": fen, "label": label}) + "\n")
                    handle.flush()
                    if index % 20 == 0 or index == len(chunks):
                        print(f"LABELED chunks {index}/{len(chunks)}", flush=True)
    (OUT / "LABEL_COMPLETE").write_text("ok\n", encoding="utf-8")


def _label_chunk(payload: tuple[list[str], str, int]) -> list[tuple[str, float]]:
    fens, engine_path, depth = payload
    import chess as chess_mod
    import chess.engine
    from label_positions import label_board as score

    engine = chess.engine.SimpleEngine.popen_uci(engine_path)
    labeled = []
    try:
        engine.configure({"Threads": 1, "Hash": 32, "Skill Level": 20})
        for fen in fens:
            labeled.append((fen, round(score(engine, chess_mod.Board(fen), depth), 6)))
    finally:
        engine.quit()
    return labeled


def assemble() -> Path:
    dest = OUT / "positions.jsonl"
    if (OUT / "POSITIONS_COMPLETE").exists() and dest.exists():
        print("POSITIONS already complete", flush=True)
        return dest
    labels: dict[str, float] = {}
    label_path = OUT / "labels.jsonl"
    if label_path.exists():
        with label_path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    item = json.loads(line)
                    labels[item["fen"]] = float(item["label"])
    counts = {"train": 0, "validation": 0, "test": 0}
    temporary = dest.with_suffix(".jsonl.tmp")
    with temporary.open("w", encoding="utf-8") as out, BASE.open(encoding="utf-8") as base:
        for line in base:
            if not line.strip():
                continue
            row = json.loads(line)
            counts[row["split"]] += 1
            out.write(line if line.endswith("\n") else line + "\n")
        for row in iter_new_rows():
            label = row.get("label", labels.get(row["fen"]))
            if label is None:
                raise SystemExit(f"missing label for {row['fen']}")
            written = {
                "fen": row["fen"],
                "phase": row["phase"],
                "source": row["source"],
                "game_id": row["game_id"],
                "split": "train",
                "label": label,
                "label_depth": row.get("label_depth", DEPTH),
            }
            counts["train"] += 1
            out.write(json.dumps(written, ensure_ascii=True) + "\n")
    if counts["validation"] != 814 or counts["test"] != 816:
        temporary.unlink(missing_ok=True)
        raise SystemExit(f"frozen splits moved: {counts}")
    temporary.replace(dest)
    (OUT / "POSITIONS_COMPLETE").write_text(json.dumps(counts) + "\n", encoding="utf-8")
    print(f"POSITIONS {counts}", flush=True)
    return dest


def run(command: list[str]) -> None:
    print("RUN", " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def train(positions: Path) -> None:
    if (OUT / "TRAINING_COMPLETE").exists():
        print("TRAIN already complete", flush=True)
        return
    run([
        "uv", "run", "--locked", "python", "python/train.py",
        "--positions", str(positions),
        "--epochs", "16", "--batch-size", "128", "--learning-rate", "0.001",
        "--transformer-width", "128", "--transformer-layers", "2",
        "--transformer-trials", "1", "--residual", "--transformer-only",
        "--seed", str(SEED), "--run-dir", str(OUT),
    ])


def match() -> None:
    dest = OUT / "duel-11-10"
    if (dest / "summary.json").exists():
        print("MATCH already complete", flush=True)
        return
    dest.mkdir(parents=True, exist_ok=True)
    openings = sorted((ROOT / "data/library/openings").glob("*.tsv"))
    books = [
        ROOT / "data/library/openings/gm2001.bin",
        ROOT / "data/library/openings/komodo.bin",
        ROOT / "data/library/openings/rodent.bin",
    ]
    champion = ROOT / "runs/mix-05/transformer_latest.pt"
    run([
        "uv", "run", "--locked", "python", "python/iteration_matches.py",
        "--name-a", "11", "--checkpoint-a", str(OUT / "transformer_latest.pt"),
        "--name-b", "10", "--checkpoint-b", str(champion),
        "--games", "24", "--opening-plies", "8", "--depth", "2",
        "--seed", str(SEED), "--book-plies", "16", "--out-dir", str(dest),
        "--polyglot", *[str(path) for path in books],
        "--polyglot-for", "11", "--polyglot-for", "10",
        "--opening-book", *[str(path) for path in openings],
        "--quiet-for", "11=1", "--quiet-for", "10=1",
        "--check-for", "11=1", "--check-for", "10=1",
    ])


def decide() -> dict:
    summary = json.loads((OUT / "duel-11-10" / "summary.json").read_text(encoding="utf-8"))
    material = []
    terminations: dict[str, int] = {}
    with (OUT / "duel-11-10" / "games.csv").open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            white = row["white"] == "11"
            advantage = float(row["white_material_advantage"])
            material.append(advantage if white else -advantage)
            terminations[row["termination"]] = terminations.get(row["termination"], 0) + 1
    points = summary["players"]["11"]["points"]
    mean = sum(material) / len(material) if material else 0.0
    kept = points > 12 or (points == 12 and mean >= 0)
    counts = {}
    if (OUT / "collect.json").exists():
        counts = json.loads((OUT / "collect.json").read_text(encoding="utf-8")).get("counts", {})
    decision = {
        "kept": kept,
        "points_11": points,
        "points_10": summary["players"]["10"]["points"],
        "games": summary["games"],
        "mean_material_11": round(mean, 2),
        "terminations": terminations,
        "think": summary.get("think", {}),
        "train_target": TRAIN_TARGET,
        "counts": counts,
        "width": 128,
        "layers": 2,
        "epochs": 16,
        "label_depth": DEPTH,
    }
    (OUT / "decision.json").write_text(json.dumps(decision, indent=2) + "\n", encoding="utf-8")
    print("DECISION", json.dumps(decision), flush=True)
    return decision


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if not ENGINE.exists():
        write_status(stage="error", complete=False, errors=["stockfish missing"])
        raise SystemExit("stockfish is missing")
    if status_path().exists() and json.loads(status_path().read_text(encoding="utf-8")).get("complete"):
        print("DATA11_COMPLETE", flush=True)
        return
    write_status(stage="collect", complete=False, errors=[])
    counts = collect()
    write_status(stage="label", counts=counts)
    label_new()
    write_status(stage="assemble")
    positions = assemble()
    write_status(stage="train")
    train(positions)
    write_status(stage="match")
    match()
    decision = decide()
    write_status(stage="done", complete=True, kept=decision["kept"], counts=counts)
    print("DATA11_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
