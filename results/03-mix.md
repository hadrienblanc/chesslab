# 03 · Mix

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
