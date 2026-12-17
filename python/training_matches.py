"""Play the trained Transformer against a weak Stockfish and keep the games."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import chess
import chess.engine
import chess.pgn
import torch

from label_positions import cp_to_target
from library_build import phase_name, split_for
from models import load_model
from tournament import Agent, choose_move, official_outcome, random_opening


def play_match(agent: Agent, engine: chess.engine.SimpleEngine, opening: chess.Board,
               our_color: chess.Color, depth: int, max_plies: int) -> chess.Board:
    # max_plies is kept so older commands still run. It no longer ends a game.
    del max_plies
    board = opening.copy(stack=True)
    while official_outcome(board) is None:
        if board.turn == our_color:
            move, _nodes, _seconds = choose_move(board, agent, depth)
        else:
            played_move = engine.play(board, chess.engine.Limit(depth=depth))
            if played_move.move is None:
                break
            move = played_move.move
        board.push(move)
    return board


def export_game(board: chess.Board, headers: dict[str, str]) -> chess.pgn.Game:
    game = chess.pgn.Game.from_board(board)
    game.headers.update(headers)
    return game


def main():
    parser = argparse.ArgumentParser(description="Training matches against weak Stockfish.")
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--games", type=int, default=24)
    parser.add_argument("--max-plies", type=int, default=60)
    parser.add_argument("--opening-plies", type=int, default=8)
    parser.add_argument("--depth", type=int, default=2)
    parser.add_argument("--label-depth", type=int, default=10)
    parser.add_argument("--seed", type=int, default=20261214)
    args = parser.parse_args()
    device = torch.device("cpu")
    model = load_model(str(args.checkpoint), device)
    agent = Agent("Transformer", model, device)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    pgn_path = args.out_dir / "games.pgn"
    jsonl_path = args.out_dir / "positions.jsonl"
    engine = chess.engine.SimpleEngine.popen_uci(str(args.engine))
    try:
        engine.configure({"Threads": 2, "Hash": 128, "Skill Level": 3})
        with pgn_path.open("w", encoding="utf-8") as pgn_file, jsonl_path.open("w", encoding="utf-8") as rows:
            for game_index in range(args.games):
                our_color = chess.WHITE if game_index % 2 == 0 else chess.BLACK
                opening = random_opening(args.seed + game_index, args.opening_plies)
                engine.configure({"Skill Level": 3})
                board = play_match(agent, engine, opening, our_color, args.depth, args.max_plies)
                engine.configure({"Skill Level": 20})
                ended = official_outcome(board)
                outcome = ended.result() if ended is not None else "*"
                game = export_game(board, {
                    "Event": "ChessLab training match",
                    "White": "Transformer" if our_color == chess.WHITE else "Stockfish 19 skill 3",
                    "Black": "Stockfish 19 skill 3" if our_color == chess.WHITE else "Transformer",
                    "Result": outcome,
                })
                print(game, file=pgn_file, end="\n\n")
                pgn_file.flush()
                replay = chess.Board()
                game_id = f"training-match:{game_index}"
                for ply, move in enumerate(board.move_stack, 1):
                    replay.push(move)
                    if ply <= args.opening_plies:
                        continue
                    info = engine.analyse(replay, chess.engine.Limit(depth=args.label_depth))
                    centipawns = info["score"].pov(replay.turn).score(mate_score=10_000)
                    if centipawns is None:
                        continue
                    row = {
                        "fen": replay.fen(),
                        "phase": phase_name(replay),
                        "source": "training-match",
                        "game_id": game_id,
                        "split": split_for(game_id),
                        "label": round(cp_to_target(centipawns), 6),
                        "label_depth": args.label_depth,
                    }
                    rows.write(json.dumps(row, ensure_ascii=True) + "\n")
                rows.flush()
                print(f"MATCH {game_index + 1}/{args.games} result={outcome}", flush=True)
    finally:
        engine.quit()


if __name__ == "__main__":
    main()
