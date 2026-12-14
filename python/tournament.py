from __future__ import annotations

import argparse
import csv
import math
import random
import time
from collections import OrderedDict, defaultdict
from pathlib import Path

import chess
import torch

from models import evaluate, load_model, material_value_for_turn

CACHE_LIMIT = 25_000
CAP_ADJUDICATION_THRESHOLD = 3.0


class Agent:
    def __init__(self, name, model=None, device=None):
        self.name, self.model, self.device = name, model, device
        self.cache: OrderedDict[str, float] = OrderedDict()

    def clear_cache(self):
        self.cache.clear()

    def value_white_many(self, boards: list[chess.Board]) -> list[float]:
        values: dict[str, float] = {}
        pending: dict[str, chess.Board] = {}
        for board in boards:
            key = board.fen()
            if key in self.cache:
                self.cache.move_to_end(key)
                values[key] = self.cache[key]
            elif self.name == "Material minimax":
                side_value = material_value_for_turn(board)
                value = side_value if board.turn == chess.WHITE else -side_value
                self.cache[key] = value
                values[key] = value
            else:
                pending.setdefault(key, board)

        if pending:
            keys = list(pending)
            predictions = evaluate(self.model, list(pending.values()), self.device)
            for key, board, side_value in zip(keys, pending.values(), predictions):
                value = side_value if board.turn == chess.WHITE else -side_value
                self.cache[key] = value
                values[key] = value

        while len(self.cache) > CACHE_LIMIT:
            self.cache.popitem(last=False)
        return [values[board.fen()] for board in boards]

    def value_white(self, board: chess.Board) -> float:
        return self.value_white_many([board])[0]


def terminal_value(board: chess.Board) -> float | None:
    outcome = board.outcome(claim_draw=False)
    if outcome is None:
        return None
    result = outcome.result()
    return 1.0 if result == "1-0" else (-1.0 if result == "0-1" else 0.0)


def material_difference(board: chess.Board) -> float:
    values = {chess.PAWN: 1.0, chess.KNIGHT: 3.2, chess.BISHOP: 3.3,
              chess.ROOK: 5.0, chess.QUEEN: 9.0}
    return sum(values.get(piece.piece_type, 0.0) * (1 if piece.color else -1)
               for piece in board.piece_map().values())


def choose_move(board: chess.Board, agent: Agent, depth: int):
    """Exhaustive 1- or 2-ply minimax with batched leaf inference."""
    root_moves = sorted(board.legal_moves, key=lambda move: move.uci())
    if not root_moves:
        raise ValueError("choose_move called for a terminal position")
    started = time.perf_counter()
    branches: list[list[int]] = []
    root_children: list[chess.Board] = []
    leaves: list[chess.Board] = []

    for move in root_moves:
        child = board.copy(stack=False)
        child.push(move)
        root_children.append(child)
        if depth == 1 or terminal_value(child) is not None:
            branches.append([len(leaves)])
            leaves.append(child)
            continue
        response_moves = sorted(child.legal_moves, key=lambda response: response.uci())
        if not response_moves:
            branches.append([len(leaves)])
            leaves.append(child)
            continue
        indexes = []
        for response in response_moves:
            leaf = child.copy(stack=False)
            leaf.push(response)
            indexes.append(len(leaves))
            leaves.append(leaf)
        branches.append(indexes)

    ordinary = [leaf for leaf in leaves if terminal_value(leaf) is None]
    ordinary_values = iter(agent.value_white_many(ordinary))
    leaf_values = []
    for leaf in leaves:
        terminal = terminal_value(leaf)
        leaf_values.append(terminal if terminal is not None else next(ordinary_values))

    # The opponent chooses the worst leaf for the player at the root.
    candidate_values = []
    for indexes in branches:
        scores = [leaf_values[index] for index in indexes]
        candidate_values.append(min(scores) if board.turn == chess.WHITE else max(scores))
    best_index = (max(range(len(root_moves)), key=lambda i: candidate_values[i])
                  if board.turn == chess.WHITE else
                  min(range(len(root_moves)), key=lambda i: candidate_values[i]))
    nodes = 1 + len(root_children) + len(leaves)
    return root_moves[best_index], nodes, time.perf_counter() - started


def play(white: Agent, black: Agent, opening: chess.Board, args):
    board = opening.copy(stack=False)
    white.clear_cache()
    black.clear_cache()
    player_stats = {
        white.name: {"nodes": 0, "seconds": 0.0},
        black.name: {"nodes": 0, "seconds": 0.0},
    }
    for _ in range(args.max_plies):
        if board.is_game_over(claim_draw=False):
            break
        agent = white if board.turn == chess.WHITE else black
        move, nodes, seconds = choose_move(board, agent, args.depth)
        player_stats[agent.name]["nodes"] += nodes
        player_stats[agent.name]["seconds"] += seconds
        board.push(move)

    outcome = board.outcome(claim_draw=False)
    if outcome is None:
        result = "1/2-1/2"
        termination = "ply_cap_draw"
    else:
        result = outcome.result()
        termination = outcome.termination.name.lower()
    advantage = material_difference(board)
    if advantage >= CAP_ADJUDICATION_THRESHOLD:
        adjudicated = "1-0"
    elif advantage <= -CAP_ADJUDICATION_THRESHOLD:
        adjudicated = "0-1"
    else:
        adjudicated = "1/2-1/2"
    return board, result, termination, advantage, adjudicated, player_stats


def random_opening(seed: int, plies: int) -> chess.Board:
    rng = random.Random(seed)
    board = chess.Board()
    for _ in range(plies):
        if board.is_game_over(claim_draw=False):
            break
        board.push(rng.choice(list(board.legal_moves)))
    return board


def score_interval(points: list[float]) -> tuple[float, float]:
    if not points:
        return 0.0, 100.0
    mean = sum(points) / len(points)
    # Hoeffding remains non-degenerate when every observed game is a draw.
    margin = math.sqrt(math.log(2.0 / 0.05) / (2 * len(points)))
    return max(0.0, 100 * (mean - margin)), min(100.0, 100 * (mean + margin))


def main():
    parser = argparse.ArgumentParser(description="Color-balanced tournament for the ChessLab evaluators.")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--games-per-pair", type=int, default=10,
                        help="Even number; every randomized opening is played with colors swapped.")
    parser.add_argument("--max-plies", type=int, default=80)
    parser.add_argument("--opening-plies", type=int, default=8)
    parser.add_argument("--depth", type=int, choices=(1, 2), default=2,
                        help="Complete, exhaustive search depth in plies, shared by every agent.")
    parser.add_argument("--seed", type=int, default=410)
    args = parser.parse_args()
    if args.games_per_pair < 2 or args.games_per_pair % 2:
        parser.error("--games-per-pair must be an even number of at least 2")
    if args.max_plies < 1 or args.opening_plies < 0:
        parser.error("--max-plies must be positive and --opening-plies non-negative")
    if not args.run_dir.is_dir():
        parser.error(f"run directory does not exist: {args.run_dir}")

    torch.set_num_threads(min(4, torch.get_num_threads()))
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    agents = {
        "Material minimax": Agent("Material minimax"),
        "CNN": Agent("CNN", load_model(str(args.run_dir / "cnn_latest.pt"), device), device),
        "Transformer": Agent("Transformer", load_model(str(args.run_dir / "transformer_latest.pt"), device), device),
    }
    names = list(agents)
    scores = defaultdict(lambda: {"games": 0, "wins": 0, "draws": 0, "losses": 0,
                                  "points": 0.0, "nodes": 0, "seconds": 0.0})
    score_samples = defaultdict(list)
    game_rows = []
    game_no = 0
    opening_no = 0

    for i, first in enumerate(names):
        for pair_offset, second in enumerate(names[i + 1:]):
            pair_index = i * len(names) + pair_offset
            opening_cache = {}
            paired_scores = defaultdict(list)
            for n in range(args.games_per_pair):
                opening_index = n // 2
                if opening_index not in opening_cache:
                    opening_cache[opening_index] = random_opening(
                        args.seed + 10_000 * pair_index + opening_index, args.opening_plies)
                opening = opening_cache[opening_index]
                white_name, black_name = (first, second) if n % 2 == 0 else (second, first)
                board, result, termination, advantage, adjudicated, stats = play(
                    agents[white_name], agents[black_name], opening, args)
                game_no += 1
                white_score = 1.0 if result == "1-0" else (0.5 if result == "1/2-1/2" else 0.0)
                for name, score in ((white_name, white_score), (black_name, 1.0 - white_score)):
                    row = scores[name]
                    row["games"] += 1
                    row["points"] += score
                    row["nodes"] += stats[name]["nodes"]
                    row["seconds"] += stats[name]["seconds"]
                    paired_scores[name].append(score)
                    if score == 1.0:
                        row["wins"] += 1
                    elif score == 0.5:
                        row["draws"] += 1
                    else:
                        row["losses"] += 1
                game_row = {
                    "game": game_no,
                    "opening": opening_no,
                    "opening_fen": opening.fen(),
                    "white": white_name,
                    "black": black_name,
                    "result": result,
                    "termination": termination,
                    "white_material_advantage": round(advantage, 1),
                    "material_adjudicated_result": adjudicated if termination == "ply_cap_draw" else "",
                    "white_nodes": stats[white_name]["nodes"],
                    "black_nodes": stats[black_name]["nodes"],
                    "white_seconds": f"{stats[white_name]['seconds']:.3f}",
                    "black_seconds": f"{stats[black_name]['seconds']:.3f}",
                    "final_fen": board.fen(),
                }
                game_rows.append(game_row)
                print("GAME", game_row, flush=True)
                if n % 2 == 1:
                    for name in (first, second):
                        score_samples[name].append(sum(paired_scores[name]) / len(paired_scores[name]))
                    paired_scores.clear()
                    opening_no += 1

    summary = []
    for name in names:
        row = scores[name]
        ci_low, ci_high = score_interval(score_samples[name])
        summary.append({
            "agent": name,
            **row,
            "score_pct": round(100 * row["points"] / max(1, row["games"]), 1),
            "score_ci95_low_pct_approx": round(ci_low, 1),
            "score_ci95_high_pct_approx": round(ci_high, 1),
            "avg_nodes_per_game": round(row["nodes"] / max(1, row["games"])),
            "avg_think_seconds_per_game": round(row["seconds"] / max(1, row["games"]), 3),
        })
    summary.sort(key=lambda row: row["points"] / max(1, row["games"]), reverse=True)

    with (args.run_dir / "tournament_games.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(game_rows[0]))
        writer.writeheader()
        writer.writerows(game_rows)
    with (args.run_dir / "tournament_results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    lines = [
        "# ChessLab mini-tournament", "",
        f"Complete minimax search to depth {args.depth}; {args.games_per_pair} games per pair; "
        f"{args.games_per_pair // 2} randomized openings, each played with colors swapped.",
        "Claimable threefold and 50-move draws are not claimed automatically; automatic rule outcomes are recorded.",
        f"A ply-cap game counts as a draw. Material adjudication (threshold {CAP_ADJUDICATION_THRESHOLD:.1f} points) is reported separately and never changes the official score.",
        "Scores are descriptive. The intervals are conservative 95% Hoeffding bounds over paired openings; no Elo is claimed.", "",
        "| Rang | Agent | Score | IC 95% approx. | V-N-D | Parties | Nœuds / partie | Temps / partie |",
        "|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for rank, row in enumerate(summary, 1):
        lines.append(
            f"| {rank} | {row['agent']} | {row['score_pct']}% | "
            f"{row['score_ci95_low_pct_approx']}–{row['score_ci95_high_pct_approx']}% | "
            f"{row['wins']}-{row['draws']}-{row['losses']} | {row['games']} | "
            f"{row['avg_nodes_per_game']} | {row['avg_think_seconds_per_game']} s |"
        )
    lines += ["", "Les scores d’entraînement et de tournoi ne mesurent pas une force générale aux échecs."]
    (args.run_dir / "tournament_results.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)


if __name__ == "__main__":
    main()
