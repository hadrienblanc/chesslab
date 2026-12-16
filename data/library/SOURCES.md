# Position library

Three public sources, one file of positions. The raw downloads stay out of git.

| Phase | What it is | Source |
|---|---|---|
| Opening, middle, end | Games by strong players, November 2025. White 2500+, Black 2300+, no bullet. | [Lichess Elite Database](https://database.nikonoel.fr/), file `lichess_elite_2025-11.zip`. The games come from the [Lichess database](https://database.lichess.org/), which is CC0. |
| Middlegame | 1,500 positions about plans: open files, outposts, the center, pawn pushes. | [Strategic Test Suite](https://github.com/fsmosca/STS-Rating), Dann Corbit and Swaminathan Natarajan. |
| Quiet positions | 134 positions where the useful move is not a capture. | `silent-but-deadly.epd`, Dann Corbit, via [Chess-EPDs](https://github.com/ChrisWhittington/Chess-EPDs) (collected there as public domain). |
| Endgame | 166 fortress positions. | `fortresses.epd`, same Chess-EPDs collection. |
| Mixed famous tests | 21 positions used for years to compare engines. | `kaufman.epd`, Larry Kaufman, same collection. |

A position from the games is an opening when 24 or more pieces remain, an endgame when 12 or fewer remain, and a middlegame in between. The suite files keep the phase they were built for.

The lesson on each position is Stockfish 19's score at depth 10, squashed with `tanh(centipawns / 400)` from the side to move. Stockfish 19 is the official build `sf_19` for Linux x86-64. It is GPL-3.0 and is not stored in git.

The Donna opening books are three Polyglot files from the [Donna opening books](https://github.com/michaeldv/donna_opening_books). `gm2001.bin` is games from 2001 to 2013 by players rated 2530 or more, made by Oliver Deville. `komodo.bin` is Salvo Spitaleri's Komodo book. `rodent.bin` is Pawel Koziol's Rodent book. They are free to use. They are not a solved opening. Every move they list for a position is playable.
