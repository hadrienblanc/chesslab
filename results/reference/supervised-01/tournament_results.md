# ChessLab mini-tournament

Complete minimax search to depth 2; 4 games per pair; 2 randomized openings, each played with colors swapped.
Claimable threefold and 50-move draws are not claimed automatically; automatic rule outcomes are recorded.
A ply-cap game counts as a draw. Material adjudication (threshold 3.0 points) is reported separately and never changes the official score.
Scores are descriptive. The intervals are conservative 95% Hoeffding bounds over paired openings; no Elo is claimed.

| Agent | Score | Approx. 95% interval | W-D-L | Games | Nodes / game | Time / game |
|---|---:|---:|---:|---:|---:|---:|
| Transformer | 62.5% | 0.0–100.0% | 2-6-0 | 8 | 30320 | 66.615 s |
| Material minimax | 43.8% | 0.0–100.0% | 0-7-1 | 8 | 31356 | 26.464 s |
| CNN | 43.8% | 0.0–100.0% | 0-7-1 | 8 | 25286 | 49.242 s |

## Head to head

| First | Second | First score | Approx. 95% interval |
|---|---|---:|---:|
| Material minimax | CNN | 50.0% | 0.0–100.0% |
| Material minimax | Transformer | 37.5% | 0.0–100.0% |
| CNN | Transformer | 37.5% | 0.0–100.0% |

Training scores and tournament scores do not measure general chess strength.
