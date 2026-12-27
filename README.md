# ChessLab

<p align="center">
  <img src="assets/readme.jpg" alt="A gorilla looking at a chess knight" width="520">
</p>

Three ways to score a chess position. Notes are short iterations: [who beats whom](results/matches.md), [11](results/11-data.md), [10](results/10-check.md), [09](results/09-size.md), [08 against Stockfish](results/08-elo.md), [08](results/08-donna.md), [07](results/07-quiet.md), [06](results/06-book.md), [05](results/05-flip.md), [04](results/04-played.md), [03](results/03-mix.md), [02](results/02-library.md), [01](results/01-two-hours.md), then 03.

## Who beats whom

Each newer try played 24 games against the version already in place. Same openings, colors swapped, a 2-ply search. A try stays only above 12 points. At 12-12, it stays only when its mean material is at least 0.

The line still in place is 01, then 03, then 05, then 06, then 07, then 08, then 10. Iterations 02, 04, 09, and 11 lost and left.

| Newer | Against | Points | Mean material, pawns | Result |
|---|---|---:|---:|---|
| 02 Library | 01 | 8.0 / 24 | -22.17 | Left |
| 03 Mix | 01 | 14.5 / 24 | 10.47 | Kept |
| 03 Mix | 02 | 15.0 / 24 | 26.11 | Noted only |
| 04 Played positions | 03 | 9.0 / 24 | -8.96 | Left |
| 05 Flipped board | 03 | 13.5 / 24 | 2.72 | Kept |
| 06 Opening book | 05 | 12.0 / 24 | 0.0 | Kept |
| 07 Capture extension | 06 | 17.5 / 24 | 16.5 | Kept |
| 08 Donna book | 07 | 12.0 / 24 | 0.95 | Kept |
| 09 Wider net | 08 | 1.5 / 24 | -23.78 | Left |
| 10 Check replies | 08 | 14.0 / 24 | -0.25 | Kept |
| 11 Larger lesson | 10 | 8.0 / 24 | -15.83 | Left |

A cell is the row's result against the column. Won means more than 12 points. Lost means fewer. Draw is 12-12.

| | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 |
|---|---|---|---|---|---|---|---|---|
| 01 | · | Won | Lost | Lost | Lost | Lost | Lost | Lost |
| 02 | Lost | · | Lost | Lost | Lost | Lost | Lost | Lost |
| 03 | Won | Won | · | Won | Lost | Lost | Lost | Lost |
| 04 | Won | Won | Lost | · | Draw | Draw | Lost | Lost |
| 05 | Won | Won | Won | Draw | · | Draw | Lost | Lost |
| 06 | Won | Won | Won | Draw | Draw | · | Lost | Lost |
| 07 | Won | Won | Won | Won | Won | Won | · | Lost |
| 08 | Won | Won | Won | Won | Won | Won | Won | · |

08 beats every earlier version. This 08 replay uses the official rules, while the 01-07 block still used the old 80-ply stop.

For the kept-line matches, the 95% score margin still crosses an even score. Against 07, that margin still crosses an even score. Against 01 through 06, it stays above.

Detail: [results/matches.md](results/matches.md).

## 11 · Larger lesson

## What we did

The network and the search stay as 10. The only change is the lesson: about a hundred times more positions, 1,221,889 instead of 12,370. Grandmaster games come first, women grandmasters included, then other strong games when those games cannot fill a group. The lesson has openings, middlegames, endings, and captures.

## Result

This change is rejected.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against 10 | 8.0 / 24 | -15.83 |

A move the network chose took 4.96 seconds for 11 and 4.541 seconds for 10. That average counts only those moves. A single book move is immediate.

Twenty-two games ended in checkmate. Two ended by the fifty-move rule.

Keep a change only if it scores more than 12 points out of 24 against the current champion. At 12-12, keep it only when its mean material is at least 0.

## 10 · Check replies

## What we did

The weights are the same as 08. The only change is that a line which stops in check reads every legal reply. 08 does not. Both sides still use the three Donna books, one extra capture, and a 2-ply search.

## Result

This change is kept.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against 08 | 14.0 / 24 | -0.25 |

A move the network chose took 4.944 seconds for 10 and 4.627 seconds for 08. That average counts only those moves. A single book move is immediate.

Sixteen games ended in checkmate. Seven ended by the fifty-move rule. One ended by insufficient material.

Keep a change only if it scores more than 12 points out of 24 against the current champion. At 12-12, keep it only when its mean material is at least 0.

## 09 · Wider net

## What we did

The network is wider: width 384, four layers, 7,131,265 numbers. The lesson is Stockfish at depth 10. The 80,000 positions come from the Lichess Elite months that fit under that cap, June 2020 through July 2025, plus the position after a capture, plus the study suites. The training split was mirrored. Same Donna books, one extra capture, and a 2-ply search.

## Result

This change is rejected.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against 08 | 1.5 / 24 | -23.78 |

A move the network chose took 19.362 seconds for 09 and 4.077 seconds for 08. That average counts only those moves. A single book move is immediate.

Twenty-three games ended in checkmate. One ended by the fifty-move rule.

Keep a change only if it scores more than 12 points out of 24 against the current champion. At 12-12, keep it only when its mean material is at least 0.

## 03 · Mix

## What we did

One change. The piece count stays in the code. The network learns only the correction toward Stockfish's note. Same library, width 128, same 2-ply search.

## Result

The mix is kept.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against 01 | 14.5 / 24 | 10.47 |
| Against 02 | 15.0 / 24 | 26.11 |

Keep a change only if it scores more than 12 points out of 24 against the current champion. At 12-12, keep it only when its mean material is at least 0.

Raw tables: [reference/03-mix](reference/03-mix).

## 04 · Played positions

## What we did

One change, on top of the kept mix. Forty-eight games against Stockfish 19 at skill 3. Stockfish at full strength noted the positions that were reached. Those notes joined the training set. The validation and test positions stayed as they were.

## Result

This change is rejected.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against 03 | 9.0 / 24 | -8.96 |

Keep a change only if it scores more than 12 points out of 24 against the current champion. At 12-12, keep it only when its mean material is at least 0.

## 05 · Flipped board

## What we did

One change. Each training position was mirrored, colors swapped, and added beside the original. The note stays the same because it is already from the side to move. Validation and test positions were not mirrored into the training set.

## Result

This change is kept.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against 03 | 13.5 / 24 | 2.72 |

Keep a change only if it scores more than 12 points out of 24 against the current champion. At 12-12, keep it only when its mean material is at least 0.

## 06 · Opening book

## What we did

One change, at play time only. The same weights as the champion. For the first 16 plies, a named opening line supplies the move when the position is in the Lichess opening list. The champion plays without that book.

## Result

This change is kept.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against 05 | 12.0 / 24 | 0.0 |

Keep a change only if it scores more than 12 points out of 24 against the current champion. At 12-12, keep it only when its mean material is at least 0.

## 07 · Capture extension

## What we did

One change, at play time only. The same weights. After the 2-ply search, if the last move was a capture, the side to move may play one more capture or stand pat. The champion does not get this extension.

## Result

This change is kept.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against 06 | 17.5 / 24 | 16.5 |

Keep a change only if it scores more than 12 points out of 24 against the current champion. At 12-12, keep it only when its mean material is at least 0.

## 08 · Donna book

## What we did

One change, at play time only. The same weights. Three Donna books are used together: master games from 2001 to 2013, the Komodo book, and the Rodent book. Every listed move is playable. One listed move is played as it is. When several are listed, the 2-ply search picks among them and does not prefer the most played one. Version 07 still plays the named lines.

## Result

This change is kept.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against 07 | 12.0 / 24 | 0.95 |

Keep a change only if it scores more than 12 points out of 24 against the current champion. At 12-12, keep it only when its mean material is at least 0.

## Against earlier versions

08 then played each earlier version. Same 24 games, colors swapped, 2-ply search. The starts are the 12 named lines the Donna books know. The games now end by the official rules. Won means more than 12 points. Draw is 12-12.

| Against | Points | Mean material, pawns | Result |
|---|---:|---:|---|
| 01 | 24.0 / 24 | 29.21 | Won |
| 02 | 23.5 / 24 | 31.36 | Won |
| 03 | 23.5 / 24 | 21.97 | Won |
| 04 | 24.0 / 24 | 25.44 | Won |
| 05 | 23.0 / 24 | 21.17 | Won |
| 06 | 24.0 / 24 | 23.63 | Won |
| 07 | 14.0 / 24 | 3.35 | Won |

08 wins all seven. Against 07, the 95% score margin still crosses an even score. Against 01 through 06, it stays above.

## 02 · Library

### What we did

- 7,815 positions from public games and study suites: openings, middlegames, and endgames.
- The lesson is Stockfish's note, scaled between -1 and 1. Iteration 01 learned piece scores. The two errors measure different lessons.
- One Transformer, width 128, and the same convolutional net. Sixteen passes, about 12 minutes on CPU.
- 24 games afterwards against Stockfish 19 at skill 3, depth 2. The games are kept.

### Results

The Transformer copies Stockfish's note a little more closely than the CNN. In the games, Stockfish leads. Twenty-four games still leave the margin touching an even score.

<p align="center">
  <img src="assets/mae-stockfish.svg" alt="Test error on Stockfish notes: Transformer 0.311, CNN 0.320. Lower is better." width="520">
</p>

| | Wins | Draws | Losses | Score |
|---|---:|---:|---:|---:|
| Transformer | 0 | 11 | 13 | 22.9% |
| Stockfish 19, skill 3 | 13 | 11 | 0 | 77.1% |

The best Transformer pass was number 9. After that the training loss kept falling and the validation error rose: the net was reciting the training positions. The Transformer's score margin runs from 0% to 50.6%.

### Against iteration 01

Same search, 2 plies. 24 games, 12 openings, colors swapped. The move cap is 80 plies after an 8-ply opening.

Iteration 01 leads. It learned piece scores. This iteration learned Stockfish's note. The margin still crosses an even score.

| | Wins | Draws | Losses | Score |
|---|---:|---:|---:|---:|
| 01 | 8 | 16 | 0 | 66.7% |
| 02 | 0 | 16 | 8 | 33.3% |

All 8 wins are checkmates by 01. All 16 draws hit the move cap. In 15 of those 16, 01 was ahead by at least six pawns. In the other, 02 was ahead by 1.6 pawns. The score margin for 01 runs from 38.9% to 94.4%.

### Tech notes

**Library.** 6,000 positions from Lichess elite games (November 2025), 1,497 from the Strategic Test Suite, 134 quiet positions, 166 fortresses, and 18 Kaufman tests. By phase: 2,130 openings, 3,519 middlegames, 2,166 endgames. Split: 6,185 train, 814 validation, 816 test.

**Models.** The CNN has 74,057 internal numbers. The Transformer has 407,681: width 128, 2 layers, 4 ways of looking at the squares at once, inner layer 512, learning step 0.001. Validation picks the model. The test set is read only after that.

**Matches.** Colors alternate. Both sides search 2 plies. The Transformer scored 5.5 points out of 24 against Stockfish. Against iteration 01 it scored 8 points out of 24.

Detail and raw files: [results/02-library.md](results/02-library.md), [results/reference](results/reference).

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
