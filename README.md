# ChessLab

A small experiment comparing three chess position evaluators:

1. **Material minimax**: alpha-beta search with a hand-written piece-value score.
2. **CNN**: a compact convolutional value network initialized randomly and trained from self-play.
3. **Transformer**: a small Transformer value network, also initialized randomly and trained from self-play.

The goal is to make the learning loop visible and reproducible, not to compete with modern chess engines.

## How it works

- `rust/` contains a standalone UCI-compatible Rust reference engine using the `chess` crate. It applies legal moves and searches with material minimax.
- `python/train.py` generates self-play games with random initial model weights, records positions, and trains each value model on game outcomes. Games stopped at the demo ply limit receive a small material-based training target.
- `python/tournament.py` compares material minimax, CNN, and Transformer with one shared alpha-beta harness and matched search-node budgets. Colors alternate. Games reaching the ply limit are explicitly adjudicated on remaining material and marked in the game CSV.
- The experiment uses `python-chess` as the shared rules implementation for model self-play and the tournament. The Rust engine is a separate reference executable.

## Requirements

- Rust and Cargo
- Python 3.12 or newer
- [`uv`](https://docs.astral.sh/uv/)
- A native linker supported by Rust (for example GCC or Clang)

`uv sync` installs CPU-only PyTorch; a GPU is optional.

## Run

```bash
uv sync
cargo build --release --manifest-path rust/Cargo.toml
./run_experiment.sh runs/my-run
```

The experiment trains both models and then runs a small round-robin tournament. Open `runs/my-run/tournament_results.md` for the ranking and `runs/my-run/tournament_games.csv` for every game. Training curves are saved as `training_metrics_cnn.csv` and `training_metrics_transformer.csv`.

The checked-in example results are in [`results/prototype-01/`](results/prototype-01/). In that deliberately small run, material minimax scored 100%, while CNN and Transformer each scored 25%. Each model saw only nine self-play games, and two tournament games were decided by the material-at-cap rule, so this is a pipeline demonstration rather than evidence that one architecture is generally better.

## License

No license has been selected yet.
