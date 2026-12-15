# Who beats whom

Each newer try played 24 games against the version already in place. Same openings, colors swapped, a 2-ply search. A try stays only above 12 points. At 12-12, it stays only when its mean material is at least 0.

The line still in place is 01, then 03, then 05, then 06, then 07. Iterations 02 and 04 lost and left.

| Newer | Against | Points | Mean material, pawns | Result |
|---|---|---:|---:|---|
| 02 Library | 01 | 8.0 / 24 | -22.17 | Left |
| 03 Mix | 01 | 14.5 / 24 | 10.47 | Kept |
| 03 Mix | 02 | 15.0 / 24 | 26.11 | Noted only |
| 04 Played positions | 03 | 9.0 / 24 | -8.96 | Left |
| 05 Flipped board | 03 | 13.5 / 24 | 2.72 | Kept |
| 06 Opening book | 05 | 12.0 / 24 | 0.0 | Kept |
| 07 Capture extension | 06 | 17.5 / 24 | 16.5 | Kept |

A cell is the row's result against the column. Won means more than 12 points. Lost means fewer. Draw is 12-12. A dot means the match was not played.

| | 01 | 02 | 03 | 04 | 05 | 06 | 07 |
|---|---|---|---|---|---|---|---|
| 01 | · | Won | Lost | · | · | · | · |
| 02 | Lost | · | Lost | · | · | · | · |
| 03 | Won | Won | · | Won | Lost | · | · |
| 04 | · | · | Lost | · | · | · | · |
| 05 | · | · | Won | · | · | Draw | · |
| 06 | · | · | · | · | Draw | · | Lost |
| 07 | · | · | · | · | · | Won | · |

07 played 06 only. The matches against 01, 03, and 05 were not played. Along the kept line, each version won or drew against the one just before it.

For every match above, the 95% score margin still crosses an even score. The points step forward. They do not yet fix the size of each step.
