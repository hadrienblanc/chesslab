from __future__ import annotations

import argparse
import csv
import json
import math
import random
import subprocess
import time
from collections import OrderedDict, defaultdict
from pathlib import Path

import chess
import torch

from models import PIECE_VALUES, evaluate, load_model, material_value_for_turn

CACHE_LIMIT = 25_000
CAP_ADJUDICATION_THRESHOLD = 3.0


def git_state():
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True,
            check=True, timeout=2,
        ).stdout.strip()
        dirty = bool(subprocess.run(
            ["git", "status", "--porcelain"], capture_output=True, text=True,
            check=True, timeout=2,
        ).stdout.strip())
        return commit, dirty
    except (OSError, subprocess.SubprocessError):
        return None, None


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
            elif self.model is None:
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


def has_mate_in_one(board: chess.Board) -> bool:
    for move in board.legal_moves:
        board.push(move)
        mate = board.is_checkmate()
        board.pop()
        if mate:
            return True
    return False


def official_outcome(board: chess.Board) -> chess.Outcome | None:
    """How the rules end this position.

    Checkmate, stalemate, and insufficient material end the game at once.
    Since 2014 the arbiter also stops a game at 75 moves without a capture
    or a pawn move, and when the same position has appeared five times.
    A player may claim a draw earlier: at 50 such moves, or on a threefold
    repetition. Both sides take that claim. A mate in one is played instead.
    """
    outcome = board.outcome(claim_draw=False)
    if outcome is not None:
        return outcome
    if not (board.is_fifty_moves() or board.is_repetition(3)):
        return None
    if has_mate_in_one(board):
        return None
    if board.is_fifty_moves():
        return chess.Outcome(chess.Termination.FIFTY_MOVES, None)
    return chess.Outcome(chess.Termination.THREEFOLD_REPETITION, None)


def terminal_value(board: chess.Board) -> float | None:
    outcome = board.outcome(claim_draw=False)
    if outcome is None and (board.is_fifty_moves() or board.is_repetition(3)):
        if has_mate_in_one(board):
            return 1.0 if board.turn == chess.WHITE else -1.0
        return 0.0
    if outcome is None:
        return None
    result = outcome.result()
    return 1.0 if result == "1-0" else (-1.0 if result == "0-1" else 0.0)


def material_difference(board: chess.Board) -> float:
    return sum(PIECE_VALUES.get(piece.piece_type, 0.0) * (1 if piece.color else -1)
               for piece in board.piece_map().values())


def choose_move(board: chess.Board, agent: Agent, depth: int, quiet_plies: int = 0, only=None):
    """Exhaustive 1- or 2-ply minimax with batched leaf inference.

    only limits the root to those moves. Book moves use it when several
    are listed: each of them is allowed, and the search picks among them.
    """
    root_moves = sorted(board.legal_moves, key=lambda move: move.uci())
    if only:
        allowed = set(only)
        root_moves = [move for move in root_moves if move in allowed]
    if not root_moves:
        raise ValueError("choose_move called for a terminal position")
    started = time.perf_counter()
    branches: list[list[int]] = []
    root_children: list[chess.Board] = []
    leaves: list[chess.Board] = []
    additional_nodes = 0

    for move in root_moves:
        child = board.copy(stack=True)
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
            leaf = child.copy(stack=True)
            leaf.push(response)
            indexes.append(len(leaves))
            leaves.append(leaf)
            additional_nodes += 1
        branches.append(indexes)

    capture_children: list[list[chess.Board]] = [[] for _ in leaves]
    if quiet_plies > 0:
        for index, leaf in enumerate(leaves):
            if terminal_value(leaf) is not None or not leaf.move_stack:
                continue
            if not leaf.is_capture(leaf.move_stack[-1]):
                continue
            for move in sorted(leaf.legal_moves, key=lambda item: item.uci()):
                if not leaf.is_capture(move):
                    continue
                child = leaf.copy(stack=True)
                child.push(move)
                capture_children[index].append(child)
    pending = [leaf for leaf in leaves if terminal_value(leaf) is None]
    for children in capture_children:
        pending.extend(child for child in children if terminal_value(child) is None)
    predicted = iter(agent.value_white_many(pending))

    def note(position: chess.Board) -> float:
        terminal = terminal_value(position)
        return terminal if terminal is not None else next(predicted)

    stands = [note(leaf) for leaf in leaves]
    capture_notes = [[note(child) for child in children] for children in capture_children]
    leaf_values = []
    for leaf, stand, captures in zip(leaves, stands, capture_notes):
        if not captures:
            leaf_values.append(stand)
        elif leaf.turn == chess.WHITE:
            leaf_values.append(max([stand, *captures]))
        else:
            leaf_values.append(min([stand, *captures]))

    # The opponent chooses the worst leaf for the player at the root.
    candidate_values = []
    for indexes in branches:
        scores = [leaf_values[index] for index in indexes]
        candidate_values.append(min(scores) if board.turn == chess.WHITE else max(scores))
    best_index = (max(range(len(root_moves)), key=lambda i: candidate_values[i])
                  if board.turn == chess.WHITE else
                  min(range(len(root_moves)), key=lambda i: candidate_values[i]))
    nodes = 1 + len(root_children) + additional_nodes
    return root_moves[best_index], nodes, time.perf_counter() - started


def book_moves(board: chess.Board, book, max_plies: int) -> list:
    """Moves the book allows here. Every listed move counts, not only the favorite.

    A dict is one named line. A Polyglot book, or several read together,
    contributes each of its moves for this position.
    """
    if not book or len(board.move_stack) >= max_plies:
        return []
    if hasattr(book, "find_all"):
        moves = []
        seen = set()
        for entry in book.find_all(board):
            move = entry.move
            if move in seen or move not in board.legal_moves:
                continue
            seen.add(move)
            moves.append(move)
        return moves
    if hasattr(book, "find"):
        try:
            move = book.find(board).move
        except IndexError:
            return []
        return [move] if move in board.legal_moves else []
    uci = book.get(" ".join(board.fen().split()[:4]))
    if not uci:
        return []
    try:
        move = chess.Move.from_uci(uci)
    except ValueError:
        return []
    return [move] if move in board.legal_moves else []


def book_move(board: chess.Board, book, max_plies: int):
    """Return one book move, or nothing when the line is unknown."""
    moves = book_moves(board, book, max_plies)
    return moves[0] if moves else None


def play(white: Agent, black: Agent, opening: chess.Board, args):
    board = opening.copy(stack=True)
    white.clear_cache()
    black.clear_cache()
    player_stats = {
        white.name: {"nodes": 0, "seconds": 0.0},
        black.name: {"nodes": 0, "seconds": 0.0},
    }
    limit = getattr(args, "max_plies", None)
    played = 0
    while True:
        outcome = official_outcome(board)
        if outcome is not None:
            break
        if limit is not None and played >= limit:
            outcome = None
            break
        agent = white if board.turn == chess.WHITE else black
        moves = book_moves(board, getattr(args, "book_for", {}).get(agent.name),
                           getattr(args, "book_plies", 16))
        if len(moves) == 1:
            move = moves[0]
        else:
            move, nodes, seconds = choose_move(
                board, agent, args.depth,
                quiet_plies=getattr(args, "quiet_plies_for", {}).get(agent.name, 0),
                only=moves or None)
            player_stats[agent.name]["nodes"] += nodes
            player_stats[agent.name]["seconds"] += seconds
        board.push(move)
        played += 1

    claimable_draw = board.can_claim_draw()
    if outcome is None:
        result = "*"
        termination = "unfinished"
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
    return board, result, termination, advantage, adjudicated, player_stats, claimable_draw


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
    parser.add_argument("--max-plies", type=int, default=None,
                        help="Optional stop for a test. A stopped game is unfinished, not a draw.")
    parser.add_argument("--opening-plies", type=int, default=8)
    parser.add_argument("--depth", type=int, choices=(1, 2), default=2,
                        help="Complete, exhaustive search depth in plies, shared by every agent.")
    parser.add_argument("--seed", type=int, default=410)
    parser.add_argument("--training-metadata", type=Path, default=None,
                        help="Optional run_metadata.json from the training run.")
    args = parser.parse_args()
    if args.games_per_pair < 2 or args.games_per_pair % 2:
        parser.error("--games-per-pair must be an even number of at least 2")
    if (args.max_plies is not None and args.max_plies < 1) or args.opening_plies < 0:
        parser.error("--max-plies must be positive when set, and --opening-plies non-negative")
    if not args.run_dir.is_dir():
        parser.error(f"run directory does not exist: {args.run_dir}")
    if args.training_metadata and not args.training_metadata.is_file():
        parser.error(f"training metadata file does not exist: {args.training_metadata}")

    torch.set_num_threads(min(4, torch.get_num_threads()))
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    agents = {
        "Material minimax": Agent("Material minimax"),
        "CNN": Agent("CNN", load_model(str(args.run_dir / "cnn_latest.pt"), device), device),
        "Transformer": Agent("Transformer", load_model(str(args.run_dir / "transformer_latest.pt"), device), device),
    }
    names = list(agents)
    openings = [random_opening(args.seed + opening_index, args.opening_plies)
                for opening_index in range(args.games_per_pair // 2)]
    source_commit, source_dirty = git_state()
    metadata = {
        "seed": args.seed,
        "games_per_pair": args.games_per_pair,
        "max_plies": args.max_plies,
        "opening_plies": args.opening_plies,
        "depth": args.depth,
        "device": str(device),
        "source_commit_at_run_start": source_commit,
        "source_worktree_dirty_at_run_start": source_dirty,
        "opening_positions": [opening.fen() for opening in openings],
        "training_metadata": args.training_metadata.name if args.training_metadata else None,
    }
    if args.training_metadata and args.training_metadata.is_file():
        metadata["training_run"] = json.loads(args.training_metadata.read_text())
    scores = defaultdict(lambda: {"games": 0, "wins": 0, "draws": 0, "losses": 0,
                                  "points": 0.0, "nodes": 0, "seconds": 0.0})
    player_opening_scores = defaultdict(lambda: defaultdict(list))
    matchup_samples = {}
    game_rows = []
    game_no = 0

    for i, first in enumerate(names):
        for pair_offset, second in enumerate(names[i + 1:]):
            paired_scores = defaultdict(list)
            pair_opening_scores = []
            for n in range(args.games_per_pair):
                opening_index = n // 2
                opening = openings[opening_index]
                white_name, black_name = (first, second) if n % 2 == 0 else (second, first)
                board, result, termination, advantage, adjudicated, stats, claimable_draw = play(
                    agents[white_name], agents[black_name], opening, args)
                game_no += 1
                if result not in ("1-0", "0-1", "1/2-1/2"):
                    raise RuntimeError(f"game {game_no} ended without an official result ({termination})")
                white_score = 1.0 if result == "1-0" else (0.5 if result == "1/2-1/2" else 0.0)
                first_score = white_score if white_name == first else 1.0 - white_score
                paired_scores[first].append(first_score)
                paired_scores[second].append(1.0 - first_score)
                for name, score in ((white_name, white_score), (black_name, 1.0 - white_score)):
                    row = scores[name]
                    row["games"] += 1
                    row["points"] += score
                    row["nodes"] += stats[name]["nodes"]
                    row["seconds"] += stats[name]["seconds"]
                    if score == 1.0:
                        row["wins"] += 1
                    elif score == 0.5:
                        row["draws"] += 1
                    else:
                        row["losses"] += 1
                game_row = {
                    "game": game_no,
                    "opening": opening_index,
                    "pair": f"{white_name} vs {black_name}",
                    "opening_fen": opening.fen(),
                    "white": white_name,
                    "black": black_name,
                    "result": result,
                    "termination": termination,
                    "claimable_draw_at_end": claimable_draw,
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
                    first_pair_score = sum(paired_scores[first]) / len(paired_scores[first])
                    second_pair_score = sum(paired_scores[second]) / len(paired_scores[second])
                    pair_opening_scores.append((first_pair_score, second_pair_score))
                    player_opening_scores[first][opening_index].append(first_pair_score)
                    player_opening_scores[second][opening_index].append(second_pair_score)
                    paired_scores.clear()
            matchup_samples[(first, second)] = pair_opening_scores

    matchup_rows = []
    for i, first in enumerate(names):
        for second in names[i + 1:]:
            samples = matchup_samples[(first, second)]
            ci_low, ci_high = score_interval([sample[0] for sample in samples])
            first_points = sum(sample[0] for sample in samples)
            second_points = sum(sample[1] for sample in samples)
            matchup_rows.append({
                "first_agent": first,
                "second_agent": second,
                "paired_openings": len(samples),
                "first_score_pct": round(100 * first_points / max(1, len(samples)), 1),
                "first_ci95_low_pct_approx": round(ci_low, 1),
                "first_ci95_high_pct_approx": round(ci_high, 1),
                "second_score_pct": round(100 * second_points / max(1, len(samples)), 1),
            })

    score_samples = {
        name: [sum(opponent_scores) / len(opponent_scores)
               for _, opponent_scores in sorted(player_opening_scores[name].items())]
        for name in names
    }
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
    with (args.run_dir / "tournament_matchups.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(matchup_rows[0]))
        writer.writeheader()
        writer.writerows(matchup_rows)
    lines = [
        "# ChessLab mini-tournament", "",
        f"Complete minimax search to depth {args.depth}; {args.games_per_pair} games per pair; "
        f"{args.games_per_pair // 2} randomized openings, each played with colors swapped.",
        "Games end by the official rules: checkmate, stalemate, insufficient material, "
        "a 50-move claim, a threefold claim, or the arbiter's 75-move and fivefold stops. "
        "A mate in one is played instead of a claim.",
        f"Material (threshold {CAP_ADJUDICATION_THRESHOLD:.1f} points) is reported and never changes the result.",
        "Scores are descriptive. The intervals are conservative 95% Hoeffding bounds over paired openings; no Elo is claimed.", "",
        "| Agent | Score descriptif | IC 95% approx. | V-N-D | Parties | Nœuds / partie | Temps / partie |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary:
        lines.append(
            f"| {row['agent']} | {row['score_pct']}% | "
            f"{row['score_ci95_low_pct_approx']}–{row['score_ci95_high_pct_approx']}% | "
            f"{row['wins']}-{row['draws']}-{row['losses']} | {row['games']} | "
            f"{row['avg_nodes_per_game']} | {row['avg_think_seconds_per_game']} s |"
        )
    lines += ["", "## Face-à-face", "", "| Première équipe | Deuxième équipe | Score première | IC 95% approx. |", "|---|---|---:|---:|"]
    for row in matchup_rows:
        lines.append(
            f"| {row['first_agent']} | {row['second_agent']} | {row['first_score_pct']}% | "
            f"{row['first_ci95_low_pct_approx']}–{row['first_ci95_high_pct_approx']}% |"
        )
    lines += ["", "Les scores d’entraînement et de tournoi ne mesurent pas une force générale aux échecs."]
    (args.run_dir / "tournament_results.md").write_text("\n".join(lines) + "\n")
    (args.run_dir / "tournament_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print("\n".join(lines), flush=True)


if __name__ == "__main__":
    main()
