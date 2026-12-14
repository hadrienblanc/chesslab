# ChessLab

<p align="center">
  <img src="assets/readme.jpg" alt="A gorilla looking at a chess knight" width="520">
</p>

Three ways to score a chess position. Notes are short iterations: [01](results/01-two-hours.md), then 02, 03.

## 01 · Two hours

### What we did

- 100 random legal games, then 2 h 05 of training on CPU.
- 69 Transformer settings. One setting for the convolutional net.
- 12 games afterwards, with the same short search for everyone.

### Results

The Transformer copies piece scores more closely. In games it leads. Twelve games are not enough to name a winner.

<p align="center">
  <img src="assets/mae-test.svg" alt="Test error: Transformer 0.273, CNN 0.665. Lower is better." width="520">
</p>

| | Wins | Draws | Losses | Score |
|---|---:|---:|---:|---:|
| Transformer | 2 | 6 | 0 | 62.5% |
| Piece values | 0 | 7 | 1 | 43.8% |
| CNN | 0 | 7 | 1 | 43.8% |

Both checkmates are the Transformer's. The other games hit the move cap. Each score's margin runs from 0% to 100%.

### Tech notes

**Models.** The CNN has 74,057 internal numbers. The chosen Transformer has 48,305: width 48, 2 layers, 4 ways of looking at the squares at once, inner layer 128, learning step 0.001. Eight passes. Validation picks the model. The test set is read only after that.

**What a Transformer is.** It is the kind of network inside a large language model. A language model reads text tokens and predicts the next word. Here each square is a token, and the network outputs one number: the piece score.

Detail and raw files: [results/01-two-hours.md](results/01-two-hours.md), [results/reference](results/reference).

## Run

Python 3.12 or 3.13, and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --locked
./run_experiment.sh runs/my-run
```

## License

MIT. See [LICENSE](LICENSE).
