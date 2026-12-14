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

## Tech notes

**Library.** 6,000 positions from Lichess elite games (November 2025), 1,497 from the Strategic Test Suite, 134 quiet positions, 166 fortresses, and 18 Kaufman tests. By phase: 2,130 openings, 3,519 middlegames, 2,166 endgames. Split: 6,185 train, 814 validation, 816 test.

**Models.** The CNN has 74,057 internal numbers. The Transformer has 407,681: width 128, 2 layers, 4 ways of looking at the squares at once, inner layer 512, learning step 0.001. Validation picks the model. The test set is read only after that.

**Matches.** Colors alternate. Both sides search 2 plies. The Transformer scored 5.5 points out of 24.

Each finished iteration plays 24 games against each earlier one, colors swapped on the same openings. Iteration 01 against iteration 02 is that separate match.

Raw tables: [reference/02-library](reference/02-library). Sources: [data/library/SOURCES.md](../data/library/SOURCES.md).
