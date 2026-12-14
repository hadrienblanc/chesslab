# ChessLab

<p align="center">
  <img src="assets/readme.jpg" alt="A gorilla looking at a chess knight" width="520">
</p>

ChessLab is a small, reproducible experiment comparing three chess position evaluators:

1. **Material minimax**, a hand-written piece-value evaluator with a fixed-depth search.
2. **CNN**, a small convolutional neural network.
3. **Transformer**, a small Transformer encoder.

The neural models start from random weights and learn to predict a material-based target. This is a learning-pipeline demonstration, not a claim that either model understands chess or can compete with established engines.

## Training method

- `python/train.py` creates one seeded dataset from legal random move sequences, with some preference for captures to include material-changing positions. No model plays games against itself or another model.
- Each position receives the same reference target, `tanh(material_score / 4)`, from the side-to-move's perspective.
- Whole random playouts are assigned to train, validation, or test, and duplicate model input positions are removed across splits.
- CNN and Transformer use identical positions, targets, and batch orders. Model initialization has its own deterministic seed; every Transformer trial records its seed and parameter count.
- By default, the Transformer tries eight seeded combinations of width, attention heads, feed-forward size, layer count, dropout, and learning rate. The two-hour command below allows up to 144 candidates from this grid. It selects by validation MAE only; the held-out test split is evaluated once after selection. The actual number of completed trials is recorded in the sweep CSV and metadata.
- Validation MAE is reported each epoch; the best validation checkpoint is kept, then scored once on held-out test positions. The test set is not used to select checkpoints.
- For a timed run, pass `--duration-seconds` to `python/train.py`. The CNN baseline trains once; Transformer trials then continue through the seeded parameter grid until the wall-clock budget expires, finishing the current epoch before stopping. Only validation MAE selects the saved Transformer. This intentionally gives the Transformer a larger tuning budget than the fixed CNN baseline, so results compare these trained configurations and do not establish which architecture is inherently stronger.

The target deliberately uses the same material score as the baseline. This isolates whether each architecture can learn that function; it does not measure general chess skill. A later experiment could replace the labels with evaluations from a stronger teacher, such as Stockfish, while keeping the dataset and tournament protocol fixed.

## Tournament

- `python/tournament.py` uses one shared rules library and the same complete, exhaustive 1- or 2-ply minimax for each evaluator. At depth 2, all replies to every legal root move are evaluated in batches. There is no node cap that stops partway through a root move.
- Every pair plays color-swapped games from the same randomized openings; the opening set is shared across all matchups. The script runs four games per pair, two openings, with both colors for each opening. The tournament tool defaults to 10 games per pair.
- Automatically decided chess outcomes determine the official score. A game cut off by the ply limit is recorded as a draw; a separate material adjudication column is informational only.
- Nodes and thinking time are attributed to the player who used them. Settings and openings are saved in `tournament_metadata.json`; conservative 95% score bounds are computed over color-swapped opening pairs. The small demo is not enough to claim a generally stronger model, so Elo is not reported.
- Claimable threefold-repetition and 50-move draws are not claimed automatically; automatic rule outcomes are recorded.

The Rust program in `rust/` is a standalone depth-limited UCI reference engine. Its supported commands and rule limitations are documented in the source; the Python tournament uses its own shared search implementation.

## Requirements

- Python 3.12 or 3.13
- [`uv`](https://docs.astral.sh/uv/)

`uv sync --locked` installs CPU-only PyTorch; a GPU is optional. Same-version, same-device runs are seeded; exact bit-for-bit results across different devices or library builds are not guaranteed.

## Run

```bash
uv sync --locked
./run_experiment.sh runs/my-run
```

To spend about two hours training and tuning the Transformer, run:

```bash
uv run --locked python python/train.py --duration-seconds 7200 --transformer-trials 144 --run-dir runs/two-hour-tuning
```

This command runs training only. Run `python/tournament.py` afterwards to evaluate the saved CNN and selected Transformer against material minimax.

The Python experiment does not need Rust. To build the optional UCI reference engine separately, install Rust, Cargo, and a native linker first:

```bash
cargo build --release --manifest-path rust/Cargo.toml
```

The output directory contains:

- `run_metadata.json`: seeds, settings, versions, device, model sizes, and test MAE.
- `training_metrics_cnn.csv` and `training_metrics_transformer.csv`: train loss and validation MAE by epoch.
- `transformer_sweep.csv`: each tried configuration, parameter count, and validation score.
- `cnn_latest.pt` and `transformer_latest.pt`: model checkpoints (kept out of Git by `.gitignore`).
- `tournament_results.md`, `tournament_results.csv`, and `tournament_games.csv`: summary and per-game details.
- `tournament_matchups.csv` and `tournament_metadata.json`: head-to-head scores, confidence bounds, and the complete protocol settings.

`results/legacy-selfplay-01/` preserves the old self-play and node-cap demo for historical reference. `results/supervised-01/` contains the current supervised run's metrics and tournament reports; checkpoints remain outside Git. Use multiple seeds and substantially more games before claiming a winner.

## Checks

```bash
uv run --locked python -m unittest discover -s tests -v
cargo test --manifest-path rust/Cargo.toml
```

Rust tests and binaries need a native system linker. If that is unavailable, `rust-analyzer analysis-stats --disable-build-scripts --disable-proc-macros rust` can still type-check the source and test module without linking; it does not replace running the Rust tests.

## License

ChessLab is available under the MIT License. See [LICENSE](LICENSE).
