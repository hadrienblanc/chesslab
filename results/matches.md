# Who beats whom

Each newer try played 24 games against the version already in place. Same openings, colors swapped, a 2-ply search. A try stays only above 12 points. At 12-12, it stays only when its mean material is at least 0.

The line still in place is 01, then 03, then 05, then 06, then 07, then 08. Iterations 02 and 04 lost and left.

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
| 07 | Won | Won | Won | Won | Won | Won | · | Draw |
| 08 | Won | Won | Won | Won | Won | Won | Draw | · |

Points for the row, out of 24:

| | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 01 | · | 16.0 | 9.5 | 8.5 | 9.0 | 9.0 | 7.5 | 6.0 |
| 02 | 8.0 | · | 9.0 | 6.5 | 6.5 | 6.5 | 6.5 | 5.5 |
| 03 | 14.5 | 15.0 | · | 15.0 | 10.5 | 10.5 | 8.5 | 3.0 |
| 04 | 15.5 | 17.5 | 9.0 | · | 12.0 | 12.0 | 7.0 | 7.0 |
| 05 | 15.0 | 17.5 | 13.5 | 12.0 | · | 12.0 | 6.5 | 5.5 |
| 06 | 15.0 | 17.5 | 13.5 | 12.0 | 12.0 | · | 6.5 | 6.0 |
| 07 | 16.5 | 17.5 | 15.5 | 17.0 | 17.5 | 17.5 | · | 12.0 |
| 08 | 18.0 | 18.5 | 21.0 | 17.0 | 18.5 | 18.0 | 12.0 | · |

07 beats every earlier version. The book step does not: 06 drew 05, and the two versions scored the same points against everyone else. 04 left after losing to 03, and still draws 05 and 06.

The 08 matches start from the 12 named lines the Donna books know, while the 01-07 block used the earlier starts.

| Against | Points | Mean material, pawns | Result |
|---|---:|---:|---|
| 01 | 18.0 / 24 | 26.27 | Won |
| 02 | 18.5 / 24 | 30.26 | Won |
| 03 | 21.0 / 24 | 18.23 | Won |
| 04 | 17.0 / 24 | 21.42 | Won |
| 05 | 18.5 / 24 | 18.09 | Won |
| 06 | 18.0 / 24 | 18.1 | Won |
| 07 | 12.0 / 24 | 0.95 | Draw |

08 wins six of the seven. It draws 07.

For the matches among 01 through 07, the 95% score margin still crosses an even score. 08 against 03 does not: that margin stays above an even score. The other 08 matches still cross it.
