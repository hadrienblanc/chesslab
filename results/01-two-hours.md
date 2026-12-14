# 01 · Two hours

## What we did

- 100 random legal games, then 2 h 05 of training on CPU.
- 69 Transformer settings. One setting for the convolutional net.
- 12 games afterwards, with the same short search for everyone.

## Results

The Transformer copies piece scores more closely. In games it leads. Twelve games are not enough to name a winner.

![Test error: Transformer 0.273, CNN 0.665. Lower is better.](../assets/mae-test.svg)

| | Wins | Draws | Losses | Score |
|---|---:|---:|---:|---:|
| Transformer | 2 | 6 | 0 | 62.5% |
| Piece values | 0 | 7 | 1 | 43.8% |
| CNN | 0 | 7 | 1 | 43.8% |

Both checkmates are the Transformer's. The other games hit the move cap. Each score's margin runs from 0% to 100%.

## Tech notes

**Models.** The CNN has 74,057 internal numbers. The chosen Transformer has 48,305: width 48, 2 layers, 4 ways of looking at the squares at once, inner layer 128, learning step 0.001. Eight passes. Validation picks the model. The test set is read only after that.

**What a Transformer is.** It is the kind of network inside a large language model. A language model reads text tokens and predicts the next word. Here each square is a token, and the network outputs one number: the piece score.

Raw tables: [reference/supervised-01](reference/supervised-01).
