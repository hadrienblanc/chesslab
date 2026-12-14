from __future__ import annotations

import argparse
import csv
import random
import time
from collections import defaultdict
from pathlib import Path

import chess
import torch

from models import evaluate, load_model


class Agent:
    def __init__(self, name, model=None, device=None):
        self.name, self.model, self.device = name, model, device
        self.cache = {}

    def value_white(self, board: chess.Board) -> float:
        if self.name == "material":
            vals = {chess.PAWN: 1.0, chess.KNIGHT: 3.2, chess.BISHOP: 3.3,
                    chess.ROOK: 5.0, chess.QUEEN: 9.0}
            score = sum(vals.get(piece.piece_type, 0.0) * (1 if piece.color else -1)
                        for piece in board.piece_map().values())
            return max(-1.0, min(1.0, score / 39.0))
        key = board.fen()
        if key not in self.cache:
            side_value = evaluate(self.model, [board], self.device)[0]
            self.cache[key] = side_value if board.turn == chess.WHITE else -side_value
        return self.cache[key]


def terminal_value(board: chess.Board) -> float | None:
    if not board.is_game_over(claim_draw=True):
        return None
    result = board.result(claim_draw=True)
    return 1.0 if result == "1-0" else (-1.0 if result == "0-1" else 0.0)


def material_difference(board: chess.Board) -> float:
    values = {chess.PAWN: 1.0, chess.KNIGHT: 3.2, chess.BISHOP: 3.3,
              chess.ROOK: 5.0, chess.QUEEN: 9.0}
    return sum(values.get(piece.piece_type, 0.0) * (1 if piece.color else -1)
               for piece in board.piece_map().values())


def alpha_beta(board, agent, depth, alpha, beta, counter):
    counter[0] += 1
    terminal = terminal_value(board)
    if terminal is not None:
        return terminal
    if depth <= 0 or counter[0] >= counter[1]:
        return agent.value_white(board)
    moves = list(board.legal_moves)
    # Identical move ordering for every evaluator, with captures searched first.
    moves.sort(key=lambda m: (not board.is_capture(m), m.uci()))
    if board.turn == chess.WHITE:
        value = -2.0
        for move in moves:
            board.push(move)
            value = max(value, alpha_beta(board, agent, depth - 1, alpha, beta, counter))
            board.pop()
            alpha = max(alpha, value)
            if alpha >= beta or counter[0] >= counter[1]:
                break
        return value
    value = 2.0
    for move in moves:
        board.push(move)
        value = min(value, alpha_beta(board, agent, depth - 1, alpha, beta, counter))
        board.pop()
        beta = min(beta, value)
        if alpha >= beta or counter[0] >= counter[1]:
            break
    return value


def choose_move(board, agent, rng, node_budget, depth):
    moves = list(board.legal_moves)
    rng.shuffle(moves)
    best_move = moves[0]
    best_value = -2.0 if board.turn == chess.WHITE else 2.0
    searched = 0
    started = time.perf_counter()
    for move in moves:
        # Every legal root move gets the same bounded continuation search.
        counter = [0, node_budget]
        board.push(move)
        value = alpha_beta(board, agent, depth - 1, -2.0, 2.0, counter)
        board.pop()
        searched += counter[0]
        if ((board.turn == chess.WHITE and value > best_value) or
                (board.turn == chess.BLACK and value < best_value)):
            best_value, best_move = value, move
    return best_move, searched, time.perf_counter() - started


def play(white, black, seed, args):
    board = chess.Board()
    rng = random.Random(seed)
    nodes, think_time = 0, 0.0
    for _ in range(args.max_plies):
        if board.is_game_over(claim_draw=True):
            break
        agent = white if board.turn == chess.WHITE else black
        move, used, elapsed = choose_move(board, agent, rng, args.node_budget, args.depth)
        nodes += used; think_time += elapsed
        board.push(move)
    result = board.result(claim_draw=True)
    termination = "rules"
    if result == "*":
        # A forced short-game cutoff would otherwise turn every match into a
        # draw. This marked material adjudication is not a chess-rule result.
        advantage = material_difference(board)
        result = "1-0" if advantage > 0 else ("0-1" if advantage < 0 else "1/2-1/2")
        termination = "material_at_ply_cap"
    else:
        advantage = material_difference(board)
    return result, nodes, think_time, advantage, termination


def main():
    parser = argparse.ArgumentParser(description="Color-mirrored round-robin tournament for the learned models.")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--games-per-pair", type=int, default=4,
                        help="Even number recommended so each player gets both colors equally.")
    parser.add_argument("--max-plies", type=int, default=80)
    parser.add_argument("--node-budget", type=int, default=12,
                        help="Leaf-search nodes per legal root move, shared by every agent.")
    parser.add_argument("--depth", type=int, default=2)
    parser.add_argument("--seed", type=int, default=410)
    args = parser.parse_args()
    torch.set_num_threads(min(4, torch.get_num_threads()))
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    agents = {
        "Material minimax": Agent("material"),
        "CNN": Agent("cnn", load_model(str(args.run_dir / "cnn_latest.pt"), device), device),
        "Transformer": Agent("transformer", load_model(str(args.run_dir / "transformer_latest.pt"), device), device),
    }
    names = list(agents)
    scores = defaultdict(lambda: {"games": 0, "wins": 0, "draws": 0, "losses": 0,
                                  "points": 0.0, "nodes": 0, "seconds": 0.0})
    game_rows = []
    game_no = 0
    for i, first in enumerate(names):
        for second in names[i + 1:]:
            for n in range(args.games_per_pair):
                white_name, black_name = (first, second) if n % 2 == 0 else (second, first)
                result, nodes, seconds, material_advantage, termination = play(
                    agents[white_name], agents[black_name], args.seed + game_no, args)
                game_no += 1
                white_score = 1.0 if result == "1-0" else (0.5 if result == "1/2-1/2" else 0.0)
                for name, score in ((white_name, white_score), (black_name, 1.0 - white_score)):
                    row = scores[name]; row["games"] += 1; row["points"] += score
                    row["nodes"] += nodes; row["seconds"] += seconds
                    if score == 1: row["wins"] += 1
                    elif score == 0.5: row["draws"] += 1
                    else: row["losses"] += 1
                game_rows.append({"game": game_no, "white": white_name, "black": black_name,
                                  "result": result, "termination": termination,
                                  "white_material_advantage": round(material_advantage, 1),
                                  "nodes": nodes, "seconds": f"{seconds:.3f}"})
                print("GAME", game_rows[-1], flush=True)
    summary = []
    for name in names:
        row = scores[name]
        summary.append({"agent": name, **row,
                        "score_pct": round(100 * row["points"] / max(1, row["games"]), 1),
                        "avg_nodes_per_game": round(row["nodes"] / max(1, row["games"])),
                        "avg_think_seconds_per_game": round(row["seconds"] / max(1, row["games"]), 3)})
    summary.sort(key=lambda row: row["points"] / max(1, row["games"]), reverse=True)
    with (args.run_dir / "tournament_games.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(game_rows[0])); writer.writeheader(); writer.writerows(game_rows)
    with (args.run_dir / "tournament_results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0])); writer.writeheader(); writer.writerows(summary)
    lines = ["# Mini-tournoi d'échecs", "",
             f"Minimax alpha-bêta profondeur {args.depth}; budget de {args.node_budget} nœuds de continuation par coup légal; couleurs alternées.",
             "Les modèles sont évalués sur CPU/GPU selon disponibilité; le temps de calcul est reporté séparément.", "",
             "Une partie qui atteint la limite de demi-coups est départagée par le matériel restant. Ces résultats sont signalés dans le CSV comme `material_at_ply_cap`; ce n'est pas une victoire selon les règles normales.", "",
             "| Rang | Agent | Score | V-N-D | Parties | Temps moyen / partie |",
             "|---:|---|---:|---:|---:|---:|"]
    for rank, row in enumerate(summary, 1):
        lines.append(f"| {rank} | {row['agent']} | {row['score_pct']}% | {row['wins']}-{row['draws']}-{row['losses']} | {row['games']} | {row['avg_think_seconds_per_game']} s |")
    lines += ["", "Petit échantillon exploratoire : refaire le tournoi avec une autre graine avant de conclure.",
              "Le score classe les joueurs dans ce protocole; le temps est donné pour rendre visible le coût de chaque évaluateur."]
    (args.run_dir / "tournament_results.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)


if __name__ == "__main__":
    main()
