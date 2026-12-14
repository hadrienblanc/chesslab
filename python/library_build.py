"""Build a labeled-ready library of openings, middlegames and endgames."""
from __future__ import annotations

import argparse
import json
import zlib
from pathlib import Path

import chess
import chess.pgn


def phase_name(board: chess.Board) -> str:
    """Classify a position by how many pieces are still on the board."""
    pieces = len(board.piece_map())
    if pieces >= 24:
        return "opening"
    if pieces <= 12:
        return "endgame"
    return "middlegame"


def split_for(game_id: str) -> str:
    bucket = zlib.crc32(game_id.encode()) % 10
    if bucket == 0:
        return "test"
    if bucket == 1:
        return "validation"
    return "train"


def feature_key(board: chess.Board) -> str:
    return " ".join(board.fen().split()[:4])


def read_epd_boards(path: Path) -> list[chess.Board]:
    text = path.read_bytes().replace(b"\x00", b"").decode("utf-8", errors="replace")
    boards = []
    for line in text.splitlines():
        # EPD is a 4-field FEN, then opcodes. A semicolon may sit on the last field.
        tokens = line.replace(";", " ").split()
        if len(tokens) < 4 or tokens[0].startswith("#"):
            continue
        try:
            board = chess.Board(" ".join(tokens[:4]))
        except ValueError:
            continue
        if board.is_valid():
            boards.append(board)
    return boards


def collect_pgn(path: Path, per_phase: int, max_games: int, seen: set[str]) -> list[dict]:
    counts = {"opening": 0, "middlegame": 0, "endgame": 0}
    rows = []
    with path.open(encoding="utf-8", errors="replace") as handle:
        for game_index in range(max_games):
            if all(counts[name] >= per_phase for name in counts):
                break
            game = chess.pgn.read_game(handle)
            if game is None:
                break
            if game_index and game_index % 5000 == 0:
                print(f"PGN {game_index} games, counts={counts}", flush=True)
            board = game.board()
            seen_phases: set[str] = set()
            game_id = f"elite-2025-11:{game_index}"
            for move in game.mainline_moves():
                board.push(move)
                phase = phase_name(board)
                if phase in seen_phases or counts[phase] >= per_phase:
                    continue
                key = feature_key(board)
                if key in seen:
                    continue
                seen.add(key)
                seen_phases.add(phase)
                counts[phase] += 1
                rows.append({
                    "fen": board.fen(),
                    "phase": phase,
                    "source": "lichess-elite-2025-11",
                    "game_id": game_id,
                    "split": split_for(game_id),
                })
    print(f"PGN done, counts={counts}, rows={len(rows)}", flush=True)
    return rows


def collect_epd(path: Path, phase: str, source: str, seen: set[str]) -> list[dict]:
    rows = []
    for index, board in enumerate(read_epd_boards(path)):
        key = feature_key(board)
        if key in seen:
            continue
        seen.add(key)
        game_id = f"{source}:{index}"
        rows.append({
            "fen": board.fen(),
            "phase": phase_name(board) if phase == "auto" else phase,
            "source": source,
            "game_id": game_id,
            "split": split_for(game_id),
        })
    return rows


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=True) + "\n")


def load_labeled_splits(path: Path):
    groups = {name: ([], []) for name in ("train", "validation", "test")}
    by_phase: dict[str, int] = {}
    by_source: dict[str, int] = {}
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            row = json.loads(line)
            if "label" not in row:
                raise ValueError(f"{path}:{line_number} has no Stockfish label")
            split = row["split"]
            if split not in groups:
                raise ValueError(f"unknown split {split}")
            groups[split][0].append(chess.Board(row["fen"]))
            groups[split][1].append(float(row["label"]))
            by_phase[row["phase"]] = by_phase.get(row["phase"], 0) + 1
            by_source[row["source"]] = by_source.get(row["source"], 0) + 1
    for name, (boards, _labels) in groups.items():
        if not boards:
            raise ValueError(f"split {name} is empty in {path}")
    summary = {
        "positions": sum(by_phase.values()),
        "by_phase": by_phase,
        "by_source": by_source,
        "by_split": {name: len(items[0]) for name, items in groups.items()},
    }
    return groups, summary


def main():
    parser = argparse.ArgumentParser(description="Collect opening, middlegame and endgame positions.")
    parser.add_argument("--pgn", type=Path, required=True)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--per-phase", type=int, default=2000)
    parser.add_argument("--max-games", type=int, default=100000)
    args = parser.parse_args()
    seen: set[str] = set()
    rows = collect_pgn(args.pgn, args.per_phase, args.max_games, seen)
    suites = (
        (args.raw_dir / "STS.epd", "middlegame", "sts"),
        (args.raw_dir / "silent-but-deadly.epd", "auto", "silent-but-deadly"),
        (args.raw_dir / "fortresses.epd", "endgame", "fortresses"),
        (args.raw_dir / "kaufman.epd", "auto", "kaufman"),
    )
    for path, phase, source in suites:
        extra = collect_epd(path, phase, source, seen)
        print(f"EPD {source}: {len(extra)}", flush=True)
        rows.extend(extra)
    write_jsonl(args.out, rows)
    print(f"WROTE {len(rows)} {args.out}", flush=True)


if __name__ == "__main__":
    main()
