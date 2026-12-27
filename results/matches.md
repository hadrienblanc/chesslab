# Who beats whom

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
| 10 Check replies | 08 | 14.0 / 24 | -0.25 | Kept |
| 11 Larger lesson | 10 | 8.0 / 24 | -15.83 | Left |

Every pair among 01 through 07 has now played those 24 games. Iterations 06 and 07 use the weights from 05. 06 also plays the opening book for the first 16 plies. 07 plays that book and may add one capture when a capture is unfinished.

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

Points for the row, out of 24:

| | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 01 | · | 16.0 | 9.5 | 8.5 | 9.0 | 9.0 | 7.5 | 0.0 |
| 02 | 8.0 | · | 9.0 | 6.5 | 6.5 | 6.5 | 6.5 | 0.5 |
| 03 | 14.5 | 15.0 | · | 15.0 | 10.5 | 10.5 | 8.5 | 0.5 |
| 04 | 15.5 | 17.5 | 9.0 | · | 12.0 | 12.0 | 7.0 | 0.0 |
| 05 | 15.0 | 17.5 | 13.5 | 12.0 | · | 12.0 | 6.5 | 1.0 |
| 06 | 15.0 | 17.5 | 13.5 | 12.0 | 12.0 | · | 6.5 | 0.0 |
| 07 | 16.5 | 17.5 | 15.5 | 17.0 | 17.5 | 17.5 | · | 10.0 |
| 08 | 24.0 | 23.5 | 23.5 | 24.0 | 23.0 | 24.0 | 14.0 | · |

07 beats every earlier version. The book step does not: 06 drew 05, and the two versions scored the same points against everyone else. 04 left after losing to 03, and still draws 05 and 06.

The 08 matches start from the 12 named lines the Donna books know, while the 01-07 block used the earlier starts. This 08 replay uses the official rules, while the 01-07 block still used the old 80-ply stop.

| Against | Points | Mean material, pawns | Result |
|---|---:|---:|---|
| 01 | 24.0 / 24 | 29.21 | Won |
| 02 | 23.5 / 24 | 31.36 | Won |
| 03 | 23.5 / 24 | 21.97 | Won |
| 04 | 24.0 / 24 | 25.44 | Won |
| 05 | 23.0 / 24 | 21.17 | Won |
| 06 | 24.0 / 24 | 23.63 | Won |
| 07 | 14.0 / 24 | 3.35 | Won |

08 wins all seven.

For the matches among 01 through 07, the 95% score margin still crosses an even score. Against 07, that margin still crosses an even score. Against 01 through 06, it stays above.
