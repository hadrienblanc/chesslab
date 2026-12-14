# 02 · Library

## What we did

- 7,815 positions from public games and study suites: openings, middlegames, and endgames.
- The lesson is Stockfish's note, scaled between -1 and 1. Iteration 01 learned piece scores. The two errors measure different lessons.
- One Transformer, width 128, and the same convolutional net. Sixteen passes, about 12 minutes on CPU.
- 24 games afterwards against Stockfish 19 at skill 3, depth 2. The games are kept.

## Results

The Transformer copies Stockfish's note a little more closely than the CNN. In the games, Stockfish leads. Twenty-four games still leave the margin touching an even score.

![Test error on Stockfish notes: Transformer 0.311, CNN 0.320. Lower is better.](../assets/mae-stockfish.svg)

| | Wins | Draws | Losses | Score |
|---|---:|---:|---:|---:|
| Transformer | 0 | 11 | 13 | 22.9% |
| Stockfish 19, skill 3 | 13 | 11 | 0 | 77.1% |

The best Transformer pass was number 9. After that the training loss kept falling and the validation error rose: the net was reciting the training positions. The Transformer's score margin runs from 0% to 50.6%.

## Against iteration 01

Same search, 2 plies. 24 games, 12 openings, colors swapped. The move cap is 80 plies after an 8-ply opening.

Iteration 01 leads. It learned piece scores. This iteration learned Stockfish's note. The margin still crosses an even score.

| | Wins | Draws | Losses | Score |
|---|---:|---:|---:|---:|
| 01 | 8 | 16 | 0 | 66.7% |
| 02 | 0 | 16 | 8 | 33.3% |

All 8 wins are checkmates by 01. All 16 draws hit the move cap. In 15 of those 16, 01 was ahead by at least six pawns. In the other, 02 was ahead by 1.6 pawns. The score margin for 01 runs from 38.9% to 94.4%.

## Tech notes

**Library.** 6,000 positions from Lichess elite games (November 2025), 1,497 from the Strategic Test Suite, 134 quiet positions, 166 fortresses, and 18 Kaufman tests. By phase: 2,130 openings, 3,519 middlegames, 2,166 endgames. Split: 6,185 train, 814 validation, 816 test.

**Models.** The CNN has 74,057 internal numbers. The Transformer has 407,681: width 128, 2 layers, 4 ways of looking at the squares at once, inner layer 512, learning step 0.001. Validation picks the model. The test set is read only after that.

**Matches.** Colors alternate. Both sides search 2 plies. The Transformer scored 5.5 points out of 24 against Stockfish. Against iteration 01 it scored 8 points out of 24.

Raw tables: [reference/02-library](reference/02-library). Sources: [data/library/SOURCES.md](../data/library/SOURCES.md).
