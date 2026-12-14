# ChessLab

<p align="center">
  <img src="assets/readme.jpg" alt="A gorilla looking at a chess knight" width="520">
</p>

ChessLab trains two small neural networks to score a chess position, then compares them with a classic piece-value count.

The networks do not play while they learn. They only practice copying a simple material score.

## The three evaluators

| Evaluator | What it is |
|---|---|
| Material minimax | Fixed piece values, plus a short search |
| CNN | A small convolutional network |
| Transformer | A small Transformer encoder |

They see the same positions. In games, they share the same short search, so the comparison is about the score, not about a smarter search.

## Training

- Positions come from random legal games, with a bias toward captures.
- The target is `tanh(material / 4)`, from the side to move.
- Games are split into train, validation, and test. The test set is scored once, after the model is chosen.
- The Transformer tries several widths, depths, and learning rates. Validation error picks the winner.
- The CNN is trained once, so it gets less tuning. A better Transformer score is not proof that the architecture itself is stronger.

## The Transformer and language models

A large language model is a Transformer trained to continue text. It reads a sequence of tokens and predicts the next one.

ChessLab uses that same network family, at a much smaller scale, for a different job:

- Each square is a token: which piece is there, where it sits, and whose turn it is.
- Attention lets every square look at the others, the same mechanism a language model uses between words.
- The output is one number, the material score. It is not the next word, and it is not the next move.

This model does not read or write text. It is far too small to play like a chess engine.

## Run

Python 3.12 or 3.13, and [uv](https://docs.astral.sh/uv/). The install is CPU PyTorch. A GPU is optional.

```bash
uv sync --locked
./run_experiment.sh runs/my-run
```

A two-hour Transformer sweep trains only. Run the tournament afterwards.

```bash
uv run --locked python python/train.py --duration-seconds 7200 --transformer-trials 144 --run-dir runs/two-hour-tuning
```

The demo plays few games, so it cannot name a winner. The optional UCI engine in `rust/` is separate, and the Python experiment does not need it.

```bash
cargo build --release --manifest-path rust/Cargo.toml
uv run --locked python -m unittest discover -s tests -v
```

## What a run saves

- `run_metadata.json`: seeds, versions, and scores
- `training_metrics_*.csv`: error by epoch
- `transformer_sweep.csv`: each tried configuration
- `tournament_results.md`: the games
- [results/article.md](results/article.md): a short reading of this run, in French
- [results/reference](results/reference): the raw tables, for checking a number

Checkpoints stay out of Git.

## License

MIT. See [LICENSE](LICENSE).
