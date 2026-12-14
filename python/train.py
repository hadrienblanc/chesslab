from __future__ import annotations

import argparse
import csv
import random
import time
from collections import deque
from pathlib import Path

import chess
import numpy as np
import torch
from torch import nn

from models import create_model, encode_boards, evaluate


def game(model: nn.Module, device: torch.device, rng: random.Random, max_plies: int):
    board = chess.Board()
    positions: list[chess.Board] = []
    for ply in range(max_plies):
        if board.is_game_over(claim_draw=True):
            break
        positions.append(board.copy(stack=False))
        moves = list(board.legal_moves)
        if not moves:
            break
        children = []
        for move in moves:
            child = board.copy(stack=False)
            child.push(move)
            children.append(child)
        if rng.random() < 0.22:
            chosen = rng.choice(moves)
        else:
            # Scores are from the next side-to-move perspective, so choose the
            # child with the lowest predicted value for the opponent.
            values = evaluate(model, children, device)
            adjusted = np.asarray(values, dtype=np.float64)
            probs = np.exp(-(adjusted - adjusted.min()) / 0.25)
            probs /= probs.sum()
            chosen = rng.choices(moves, weights=probs.tolist(), k=1)[0]
        board.push(chosen)
    outcome = board.result(claim_draw=True)
    if outcome == "1-0":
        white_result = 1.0
    elif outcome == "0-1":
        white_result = -1.0
    elif outcome == "*":
        # A prototype ply cap is not a real draw. Use a small material-shaped
        # target so capped games still teach the value model something.
        values = {chess.PAWN: 1.0, chess.KNIGHT: 3.2, chess.BISHOP: 3.3,
                  chess.ROOK: 5.0, chess.QUEEN: 9.0}
        material = sum(values.get(piece.piece_type, 0.0) * (1 if piece.color else -1)
                       for piece in board.piece_map().values())
        white_result = float(np.tanh(material / 4.0))
        outcome = "capped"
    else:
        white_result = 0.0
    labels = [white_result if pos.turn == chess.WHITE else -white_result for pos in positions]
    return positions, labels, outcome


def train_epoch(model, boards, labels, device, optimizer, batch_size: int):
    order = np.random.permutation(len(boards))
    model.train()
    losses = []
    for start in range(0, len(order), batch_size):
        indices = order[start:start + batch_size]
        batch_boards = [boards[int(i)] for i in indices]
        target = torch.tensor([labels[int(i)] for i in indices], dtype=torch.float32, device=device)
        planes, tokens, aux = encode_boards(batch_boards, device)
        prediction = model(planes, tokens, aux).squeeze(1)
        loss = nn.functional.smooth_l1_loss(prediction, target)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        losses.append(float(loss.detach().cpu()))
    return sum(losses) / max(1, len(losses))


def run_model(name: str, args, device: torch.device, out_dir: Path):
    seed = args.seed + (0 if name == "cnn" else 100_000)
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    rng = random.Random(seed)
    model = create_model(name).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=1e-4)
    replay: deque[tuple[chess.Board, float]] = deque(maxlen=args.replay_limit)
    rows = []
    started = time.time()
    for iteration in range(1, args.iterations + 1):
        wins = draws = losses = capped = 0
        for _ in range(args.games_per_iteration):
            boards, labels, result = game(model, device, rng, args.max_plies)
            replay.extend(zip(boards, labels))
            if result == "1-0": wins += 1
            elif result == "0-1": losses += 1
            elif result == "capped": capped += 1
            else: draws += 1
        replay_data = list(replay)
        boards = [item[0] for item in replay_data]
        labels = [item[1] for item in replay_data]
        epoch_losses = [train_epoch(model, boards, labels, device, optimizer, args.batch_size)
                        for _ in range(args.epochs)]
        mean_loss = sum(epoch_losses) / max(1, len(epoch_losses))
        row = {"model": name, "iteration": iteration, "games": args.games_per_iteration,
               "white_wins": wins, "black_wins": losses, "draws": draws,
               "capped_games": capped,
               "positions": len(replay), "train_loss": f"{mean_loss:.6f}",
               "elapsed_seconds": f"{time.time() - started:.1f}"}
        rows.append(row)
        print("TRAIN", row, flush=True)
        torch.save({"architecture": name, "state_dict": model.state_dict(),
                    "iteration": iteration, "seed": seed}, out_dir / f"{name}_latest.pt")
        with (out_dir / f"training_metrics_{name}.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader(); writer.writerows(rows)
    return rows


def main():
    parser = argparse.ArgumentParser(description="Train a small chess value model from self-play.")
    parser.add_argument("--iterations", type=int, default=5)
    parser.add_argument("--games-per-iteration", type=int, default=4)
    parser.add_argument("--max-plies", type=int, default=48)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--replay-limit", type=int, default=12000)
    parser.add_argument("--learning-rate", type=float, default=0.0007)
    parser.add_argument("--seed", type=int, default=20261213)
    parser.add_argument("--run-dir", type=Path, default=None)
    args = parser.parse_args()
    torch.set_num_threads(min(4, torch.get_num_threads()))
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    out_dir = args.run_dir or Path("runs") / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"Starting from random weights; device={device}; output={out_dir}", flush=True)
    for name in ("cnn", "transformer"):
        run_model(name, args, device, out_dir)
    (out_dir / "TRAINING_COMPLETE").write_text("Both self-play training runs completed.\n")
    print(f"TRAINING_COMPLETE {out_dir}", flush=True)


if __name__ == "__main__":
    main()
