"""Play one finished iteration against an earlier one.

Each opening is played twice, with colors swapped. The score is the game
result under the official rules. A game ends in checkmate, stalemate,
insufficient material, a 50-move or threefold claim, or the arbiter's
75-move and fivefold stops.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import chess.pgn
import torch

import chess.polyglot

from models import load_model
from opening_book import PolyglotBooks, line_openings, load_opening_book
from tournament import Agent, play, random_opening, score_interval


def record(scores: dict, name: str, points: float) -> None:
    row = scores[name]
    row["games"] += 1
    row["points"] += points
    if points == 1.0:
        row["wins"] += 1
    elif points == 0.5:
        row["draws"] += 1
    else:
        row["losses"] += 1


def main():
    parser = argparse.ArgumentParser(description="Color-swapped match between two iterations.")
    parser.add_argument("--name-a", required=True)
    parser.add_argument("--checkpoint-a", type=Path, required=True)
    parser.add_argument("--name-b", required=True)
    parser.add_argument("--checkpoint-b", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--games", type=int, default=24)
    parser.add_argument("--max-plies", type=int, default=None,
                        help="Optional stop for a test. A stopped game is unfinished, not a draw.")
    parser.add_argument("--opening-plies", type=int, default=8)
    parser.add_argument("--depth", type=int, choices=(1, 2), default=2)
    parser.add_argument("--seed", type=int, default=20261214)
    parser.add_argument("--quiet-for", action="append", default=[],
                        help="name=plies. That iteration extends capture sequences.")
    parser.add_argument("--book", type=Path, nargs="+", default=None,
                        help="TSV opening lines. Used only with --book-for.")
    parser.add_argument("--book-for", action="append", default=[],
                        help="Iteration name that plays the named opening lines.")
    parser.add_argument("--polyglot", type=Path, nargs="+", default=None,
                        help="Polyglot .bin books. Every listed move is playable.")
    parser.add_argument("--polyglot-for", action="append", default=[],
                        help="Iteration name that plays the Polyglot book.")
    parser.add_argument("--opening-book", type=Path, nargs="+", default=None,
                        help="Named lines used as the shared starts, instead of random moves.")
    parser.add_argument("--book-plies", type=int, default=16)
    args = parser.parse_args()
    if args.games < 2 or args.games % 2:
        parser.error("--games must be an even number of at least 2")
    if args.name_a == args.name_b:
        parser.error("the two iterations need different names")

    args.quiet_plies_for = {}
    for item in args.quiet_for:
        name, _, plies = item.partition("=")
        if not name or not plies.isdigit():
            parser.error("--quiet-for expects name=plies")
        args.quiet_plies_for[name] = int(plies)
    book = load_opening_book(args.book) if args.book else {}
    args.book_for = {name: book for name in args.book_for}
    if args.book_for and not book:
        parser.error("--book-for needs a non-empty --book")
    if args.polyglot_for and args.polyglot is None:
        parser.error("--polyglot-for needs --polyglot")
    if set(args.polyglot_for) & set(args.book_for):
        parser.error("one iteration cannot play two books")
    reader = None
    if args.polyglot:
        readers = [chess.polyglot.open_reader(path) for path in args.polyglot]
        if any(len(item) == 0 for item in readers):
            parser.error("--polyglot book is empty")
        reader = PolyglotBooks(readers)
        for name in args.polyglot_for:
            args.book_for[name] = reader

    torch.set_num_threads(min(4, torch.get_num_threads()))
    device = torch.device("cpu")
    agents = {
        args.name_a: Agent(args.name_a, load_model(str(args.checkpoint_a), device), device),
        args.name_b: Agent(args.name_b, load_model(str(args.checkpoint_b), device), device),
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    pgn_path = args.out_dir / "games.pgn"
    csv_path = args.out_dir / "games.csv"
    summary_path = args.out_dir / "summary.json"
    scores = {
        name: {"games": 0, "wins": 0, "draws": 0, "losses": 0, "points": 0.0}
        for name in agents
    }
    points_for_a: list[float] = []
    game_no = 0
    openings = args.games // 2

    with pgn_path.open("w", encoding="utf-8") as pgn_file, csv_path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=[
            "game", "opening", "white", "black", "result", "termination",
            "white_material_advantage", "final_fen",
        ])
        writer.writeheader()
        if args.opening_book:
            def in_polyglot(board, reader=reader):
                if reader is None:
                    return True
                try:
                    reader.find(board)
                    return True
                except IndexError:
                    return False
            prepared = line_openings(
                args.opening_book, args.seed, openings, args.opening_plies,
                keep=in_polyglot if reader is not None else None)
        else:
            prepared = None
        for opening_index in range(openings):
            opening = (prepared[opening_index] if prepared is not None
                       else random_opening(args.seed + opening_index, args.opening_plies))
            for swap in (False, True):
                white_name, black_name = (
                    (args.name_a, args.name_b) if not swap else (args.name_b, args.name_a)
                )
                board, result, termination, advantage, _adjudicated, _stats, _claimable = play(
                    agents[white_name], agents[black_name], opening, args)
                game_no += 1
                white_points = 1.0 if result == "1-0" else (0.5 if result == "1/2-1/2" else 0.0)
                record(scores, white_name, white_points)
                record(scores, black_name, 1.0 - white_points)
                points_for_a.append(white_points if white_name == args.name_a else 1.0 - white_points)
                game = chess.pgn.Game.from_board(board)
                game.headers.update({
                    "Event": "ChessLab iteration match",
                    "White": white_name,
                    "Black": black_name,
                    "Result": result,
                    "OpeningIndex": str(opening_index),
                })
                print(game, file=pgn_file, end="\n\n")
                pgn_file.flush()
                writer.writerow({
                    "game": game_no,
                    "opening": opening_index,
                    "white": white_name,
                    "black": black_name,
                    "result": result,
                    "termination": termination,
                    "white_material_advantage": round(advantage, 1),
                    "final_fen": board.fen(),
                })
                csv_file.flush()
                print(
                    f"MATCH {game_no}/{args.games} white={white_name} black={black_name} result={result}",
                    flush=True,
                )

    low_a, high_a = score_interval(points_for_a)
    low_b, high_b = score_interval([1.0 - point for point in points_for_a])
    summary = {
        "games": args.games,
        "seed": args.seed,
        "depth": args.depth,
        "max_plies": args.max_plies,
        "opening_plies": args.opening_plies,
        "checkpoints": {
            args.name_a: str(args.checkpoint_a),
            args.name_b: str(args.checkpoint_b),
        },
        "players": scores,
        "score_percent": {
            args.name_a: round(100 * scores[args.name_a]["points"] / args.games, 1),
            args.name_b: round(100 * scores[args.name_b]["points"] / args.games, 1),
        },
        "margin_95_percent": {
            args.name_a: [round(low_a, 1), round(high_a, 1)],
            args.name_b: [round(low_b, 1), round(high_b, 1)],
        },
    }
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("DUEL_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
