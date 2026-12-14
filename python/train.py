from __future__ import annotations

import argparse
import csv
import copy
import itertools
import json
import platform
import random
import subprocess
import sys
import time
from pathlib import Path

import chess
import numpy as np
import torch
from torch import nn

from library_build import load_labeled_splits
from models import (
    CHECKPOINT_FORMAT,
    DEFAULT_TRANSFORMER_CONFIG,
    MATERIAL_SCALE,
    create_model,
    encode_boards,
    evaluate,
    material_pawns_for_turn,
    material_value_for_turn,
)


def random_playout(max_plies: int, rng: random.Random) -> list[chess.Board]:
    """Collect capture-biased legal random positions; no model plays either side."""
    board = chess.Board()
    positions = []
    for ply in range(max_plies):
        if board.is_game_over(claim_draw=False):
            break
        if ply >= 4:
            positions.append(board.copy(stack=False))
        moves = list(board.legal_moves)
        if not moves:
            break
        captures = [move for move in moves if board.is_capture(move)]
        move = rng.choice(captures) if captures and rng.random() < 0.35 else rng.choice(moves)
        board.push(move)
    return positions


def make_dataset(games: int, max_plies: int, seed: int):
    if games < 10:
        raise ValueError("--games must be at least 10 to create separate train/validation/test games")
    rng = random.Random(seed)
    game_ids = list(range(games))
    rng.shuffle(game_ids)
    test_count = max(1, round(games * 0.1))
    validation_count = max(1, round(games * 0.1))
    test_ids = set(game_ids[:test_count])
    validation_ids = set(game_ids[test_count:test_count + validation_count])
    splits = {name: ([], []) for name in ("train", "validation", "test")}
    seen_features: set[tuple[str, ...]] = set()

    for game_id in range(games):
        if game_id in test_ids:
            split = "test"
        elif game_id in validation_ids:
            split = "validation"
        else:
            split = "train"
        boards, labels = splits[split]
        for board in random_playout(max_plies, rng):
            # The models do not consume move counters, so deduplicate on their shared
            # position features (placement, turn, castling, en-passant) across splits.
            feature_key = tuple(board.fen().split()[:4])
            if feature_key in seen_features:
                continue
            seen_features.add(feature_key)
            boards.append(board)
            labels.append(material_value_for_turn(board))

    if not splits["train"][0] or not splits["validation"][0] or not splits["test"][0]:
        raise ValueError("Generated dataset is empty; increase --games or --max-plies")
    split_games = {
        "train": games - test_count - validation_count,
        "validation": validation_count,
        "test": test_count,
    }
    return splits, split_games


def train_epoch(model, boards, labels, device, optimizer, batch_size: int, order):
    model.train()
    total_loss = 0.0
    for start in range(0, len(order), batch_size):
        indices = order[start:start + batch_size]
        batch_boards = [boards[int(i)] for i in indices]
        target = torch.tensor([labels[int(i)] for i in indices], dtype=torch.float32, device=device)
        planes, tokens, aux = encode_boards(batch_boards, device)
        material = None
        if getattr(model, "residual", False):
            material = torch.tensor(
                [material_pawns_for_turn(board) / MATERIAL_SCALE for board in batch_boards],
                dtype=torch.float32, device=device)
        prediction = model(planes, tokens, aux, material).squeeze(1)
        loss = nn.functional.smooth_l1_loss(prediction, target)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        total_loss += float(loss.detach().cpu()) * len(indices)
    return total_loss / max(1, len(order))


def mean_absolute_error(model, boards, labels, device) -> float:
    predictions = evaluate(model, boards, device)
    return float(np.mean(np.abs(np.asarray(predictions) - np.asarray(labels))))


def transformer_configs(trials: int, seed: int):
    """Return a deterministic, size-conscious random search space."""
    candidates = []
    for width, heads, feedforward, layers, dropout, learning_rate in itertools.product(
        (32, 48, 64), (2, 4), (64, 128), (1, 2), (0.0, 0.1),
        (0.0003, 0.0007, 0.001),
    ):
        if width % heads == 0 and feedforward >= width:
            candidates.append((
                {"width": width, "heads": heads, "feedforward": feedforward,
                 "layers": layers, "dropout": dropout}, learning_rate,
            ))
    rng = random.Random(seed)
    rng.shuffle(candidates)
    defaults = (DEFAULT_TRANSFORMER_CONFIG.copy(), 0.0007)
    selected = [defaults] + [item for item in candidates if item != defaults][:max(0, trials - 1)]
    return selected


def fit_model(name: str, config: dict | None, learning_rate: float, args,
              device: torch.device, train_data, validation_data, epoch_orders, trial: int = 1,
              deadline: float | None = None):
    # Candidates share positions, labels, and batch order, with distinct deterministic init seeds.
    effective_seed = args.seed + trial * 1_000_003
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(effective_seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(effective_seed)

    model = create_model(name, config).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=1e-4)
    train_boards, train_labels = train_data
    validation_boards, validation_labels = validation_data
    parameter_count = sum(parameter.numel() for parameter in model.parameters())
    rows = []
    started = time.time()
    best_validation_mae = float("inf")
    best_epoch = 0
    best_state = None

    for epoch, order in enumerate(epoch_orders, 1):
        if deadline is not None and time.monotonic() >= deadline:
            break
        train_loss = train_epoch(model, train_boards, train_labels, device, optimizer,
                                 args.batch_size, order)
        validation_mae = mean_absolute_error(model, validation_boards, validation_labels, device)
        is_best = validation_mae < best_validation_mae
        if is_best:
            best_validation_mae = validation_mae
            best_epoch = epoch
            best_state = copy.deepcopy(model.state_dict())
        row = {
            "model": name,
            "epoch": epoch,
            "train_positions": len(train_boards),
            "validation_positions": len(validation_boards),
            "train_loss": f"{train_loss:.6f}",
            "validation_mae": f"{validation_mae:.6f}",
            "is_best_validation_checkpoint": is_best,
            "elapsed_seconds": f"{time.time() - started:.1f}",
        }
        rows.append(row)
        print("TRAIN", row, flush=True)

    if best_state is None:
        raise RuntimeError(f"No validation checkpoint was produced for {name}")
    model.load_state_dict(best_state)
    return {
        "model": name, "config": config, "learning_rate": learning_rate,
        "effective_seed": effective_seed,
        "parameter_count": parameter_count, "best_epoch": best_epoch,
        "validation_mae": best_validation_mae, "state_dict": best_state,
        "rows": rows,
    }


def fixed_transformer(width: int, learning_rate: float, residual: bool = False):
    if width % 4 != 0 or width < 4:
        raise ValueError("transformer width must be a positive multiple of 4")
    config = {
        "width": width,
        "heads": 4,
        "feedforward": width * 4,
        "layers": 2,
        "dropout": 0.0,
        "residual": residual,
    }
    return [(config, learning_rate)]


def run_model(name: str, args, device: torch.device, out_dir: Path,
              train_data, validation_data, test_data, epoch_orders,
              deadline: float | None = None):
    if name == "cnn":
        candidates = [(None, args.learning_rate)]
    elif getattr(args, "transformer_width", None):
        candidates = fixed_transformer(
            args.transformer_width, args.learning_rate, getattr(args, "residual", False))
    else:
        candidates = transformer_configs(args.transformer_trials, args.seed + 20_261)
    trial_rows = []
    best = None
    for trial, (config, learning_rate) in enumerate(candidates, 1):
        if deadline is not None and time.monotonic() >= deadline:
            break
        result = fit_model(name, config, learning_rate, args, device,
                           train_data, validation_data, epoch_orders, trial, deadline)
        if result["best_epoch"] == 0:
            break
        trial_rows.append({
            "trial": trial,
            "effective_seed": result["effective_seed"],
            "config": json.dumps(config, sort_keys=True) if config else "default",
            "learning_rate": learning_rate,
            "parameters": result["parameter_count"],
            "best_epoch": result["best_epoch"],
            "validation_mae": f'{result["validation_mae"]:.6f}',
        })
        print("SWEEP", {**trial_rows[-1], "model": name}, flush=True)
        if best is None or result["validation_mae"] < best["validation_mae"]:
            best = result
    assert best is not None
    test_boards, test_labels = test_data
    model = create_model(name, best["config"]).to(device)
    model.load_state_dict(best["state_dict"])
    test_mae = mean_absolute_error(model, test_boards, test_labels, device)
    torch.save({
        "format_version": CHECKPOINT_FORMAT,
        "architecture": name,
        "model_config": best["config"],
        "state_dict": best["state_dict"],
        "seed": args.seed,
        "effective_seed": best["effective_seed"],
        "epochs": args.epochs,
        "best_epoch": best["best_epoch"],
        "parameter_count": best["parameter_count"],
        "validation_mae": best["validation_mae"],
        "test_mae": test_mae,
        "sweep_trials": len(trial_rows),
    }, out_dir / f"{name}_latest.pt")
    if name == "transformer":
        with (out_dir / "transformer_sweep.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(trial_rows[0]))
            writer.writeheader()
            writer.writerows(trial_rows)
    with (out_dir / f"training_metrics_{name}.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(best["rows"][0]))
        writer.writeheader()
        writer.writerows(best["rows"])
    return {
        "model": name, "config": best["config"],
        "parameter_count": best["parameter_count"], "best_epoch": best["best_epoch"],
        "validation_mae": best["validation_mae"], "test_mae": test_mae,
        "sweep_trials": len(trial_rows),
    }


def git_revision() -> str | None:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True,
            check=True, timeout=2,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def git_worktree_dirty() -> bool | None:
    try:
        status = subprocess.run(
            ["git", "status", "--porcelain"], capture_output=True, text=True,
            check=True, timeout=2,
        ).stdout
        return bool(status.strip())
    except (OSError, subprocess.SubprocessError):
        return None


def main():
    parser = argparse.ArgumentParser(description="Train value models on shared random-playout material labels.")
    parser.add_argument("--games", type=int, default=100,
                        help="Number of seeded random legal playouts used to build the shared dataset.")
    parser.add_argument("--max-plies", type=int, default=64)
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--learning-rate", type=float, default=0.0007)
    parser.add_argument("--transformer-trials", type=int, default=8,
                        help="Number of Transformer configurations ranked on validation MAE only.")
    parser.add_argument("--transformer-width", type=int, default=None,
                        help="Train one Transformer of this width instead of the small sweep.")
    parser.add_argument("--positions", type=Path, default=None,
                        help="JSONL library with fen, split and Stockfish label. Skips random games.")
    parser.add_argument("--residual", action="store_true",
                        help="Add the network correction on top of the piece count.")
    parser.add_argument("--transformer-only", action="store_true",
                        help="Skip the convolutional net.")
    parser.add_argument("--duration-seconds", type=int, default=None,
                        help="Optional wall-clock training budget; Transformer trials stop at the deadline.")
    parser.add_argument("--seed", type=int, default=20261214)
    parser.add_argument("--run-dir", type=Path, default=None)
    args = parser.parse_args()
    if args.epochs < 1 or args.batch_size < 1 or args.transformer_trials < 1:
        parser.error("epochs, batch-size and transformer-trials must be positive")
    if args.positions is None and (args.games < 10 or args.max_plies < 8):
        parser.error("--games must be >= 10 and --max-plies >= 8")
    if args.transformer_width is not None and args.transformer_width % 4 != 0:
        parser.error("--transformer-width must be a multiple of 4")
    if args.residual and args.positions is None:
        parser.error("--residual learns a Stockfish correction and needs --positions")
    if args.residual and args.transformer_width is None:
        parser.error("--residual needs --transformer-width")
    if args.duration_seconds is not None and args.duration_seconds < 1:
        parser.error("--duration-seconds must be positive")
    if args.seed < 0 or args.learning_rate <= 0:
        parser.error("--seed must be non-negative and --learning-rate must be positive")

    torch.set_num_threads(min(4, torch.get_num_threads()))
    torch.use_deterministic_algorithms(True, warn_only=True)
    if hasattr(torch.backends, "cudnn"):
        torch.backends.cudnn.benchmark = False
        torch.backends.cudnn.deterministic = True

    started_monotonic = time.monotonic()
    deadline = started_monotonic + args.duration_seconds if args.duration_seconds else None
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    out_dir = (args.run_dir or Path("runs") / time.strftime("%Y%m%d-%H%M%S")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    library_summary = None
    if args.positions is None:
        splits, split_games = make_dataset(args.games, args.max_plies, args.seed)
        target = "tanh(material_pawns_from_side_to_move / 4.0)"
    else:
        splits, library_summary = load_labeled_splits(args.positions)
        split_games = None
        target = "tanh(stockfish_cp_from_side_to_move / 400)"
        if args.residual:
            target = "tanh(material_pawns_from_side_to_move / 4 + network_correction)"
    epoch_rng = np.random.default_rng(args.seed + 1)
    epoch_orders = [epoch_rng.permutation(len(splits["train"][0])) for _ in range(args.epochs)]

    metadata = {
        "seed": args.seed,
        "games": args.games,
        "max_plies": args.max_plies,
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "learning_rate": args.learning_rate,
        "transformer_trials": 1 if args.transformer_width else args.transformer_trials,
        "transformer_width": args.transformer_width,
        "positions": str(args.positions) if args.positions else None,
        "duration_seconds": args.duration_seconds,
        "device": str(device),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "torch": torch.__version__,
        "numpy": np.__version__,
        "python_chess": chess.__version__,
        "source_commit_at_run_start": git_revision(),
        "source_worktree_dirty_at_run_start": git_worktree_dirty(),
        "target": target,
        "lesson": "tanh(stockfish_cp_from_side_to_move / 400)" if args.positions else target,
        "residual": args.residual,
        "split_games": split_games,
        "split_positions": {name: len(items[0]) for name, items in splits.items()},
        "library": library_summary,
    }
    (out_dir / "run_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Starting supervised training from random weights; device={device}; output={out_dir}", flush=True)
    print("DATASET", metadata["split_positions"], flush=True)

    results = []
    names = ("transformer",) if args.transformer_only or args.residual else ("cnn", "transformer")
    for name in names:
        results.append(run_model(name, args, device, out_dir,
                                 splits["train"], splits["validation"], splits["test"], epoch_orders,
                                 deadline))
    metadata["models"] = results
    metadata["elapsed_training_seconds"] = round(time.monotonic() - started_monotonic, 1)
    (out_dir / "run_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    (out_dir / "TRAINING_COMPLETE").write_text("Both supervised model training runs completed.\n")
    print(f"TRAINING_COMPLETE {out_dir}", flush=True)


if __name__ == "__main__":
    main()
