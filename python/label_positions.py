"""Add a Stockfish score to every library position."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import chess
import chess.engine


def cp_to_target(centipawns: int) -> float:
    """Map a side-to-move score in centipawns onto [-1, 1]. A mate is ±1."""
    if abs(centipawns) >= 10_000:
        return 1.0 if centipawns > 0 else -1.0
    return math.tanh(centipawns / 400.0)


def label_board(engine: chess.engine.SimpleEngine, board: chess.Board, depth: int) -> float:
    info = engine.analyse(board, chess.engine.Limit(depth=depth))
    centipawns = info["score"].pov(board.turn).score(mate_score=10_000)
    if centipawns is None:
        raise RuntimeError(f"Stockfish returned no score for {board.fen()}")
    return cp_to_target(centipawns)


def main():
    parser = argparse.ArgumentParser(description="Label library positions with Stockfish.")
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--src", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--depth", type=int, default=10)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    done: dict[str, float] = {}
    if args.out.exists():
        with args.out.open(encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                if "label" in row:
                    done[row["fen"]] = float(row["label"])
    rows = [json.loads(line) for line in args.src.read_text(encoding="utf-8").splitlines() if line.strip()]
    engine = chess.engine.SimpleEngine.popen_uci(str(args.engine))
    try:
        engine.configure({"Threads": args.threads, "Hash": 256, "Skill Level": 20})
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("w", encoding="utf-8") as handle:
            for index, row in enumerate(rows, 1):
                if row["fen"] not in done:
                    done[row["fen"]] = label_board(engine, chess.Board(row["fen"]), args.depth)
                row["label"] = round(done[row["fen"]], 6)
                row["label_depth"] = args.depth
                handle.write(json.dumps(row, ensure_ascii=True) + "\n")
                if index % 100 == 0 or index == len(rows):
                    handle.flush()
                    print(f"LABELED {index}/{len(rows)}", flush=True)
    finally:
        engine.quit()


if __name__ == "__main__":
    main()
