# 05 · Flipped board

## What we did

One change. Each training position was mirrored, colors swapped, and added beside the original. The note stays the same because it is already from the side to move. Validation and test positions were not mirrored into the training set.

## Result

This change is kept.

| | Points | Mean material, pawns |
|---|---:|---:|
| Against 03 | 13.5 / 24 | 2.72 |

Keep a change only if it scores more than 12 points out of 24 against the current champion. At 12-12, keep it only when its mean material is at least 0.
