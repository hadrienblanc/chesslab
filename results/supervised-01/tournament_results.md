# ChessLab mini-tournament

Complete minimax search to depth 2; 4 games per pair; 2 randomized openings, each played with colors swapped.
Claimable threefold and 50-move draws are not claimed automatically; automatic rule outcomes are recorded.
A ply-cap game counts as a draw. Material adjudication (threshold 3.0 points) is reported separately and never changes the official score.
Scores are descriptive. The intervals are conservative 95% Hoeffding bounds over paired openings; no Elo is claimed.

| Agent | Score descriptif | IC 95% approx. | V-N-D | Parties | Nœuds / partie | Temps / partie |
|---|---:|---:|---:|---:|---:|---:|
| Transformer | 62.5% | 0.0–100.0% | 2-6-0 | 8 | 30320 | 66.615 s |
| Material minimax | 43.8% | 0.0–100.0% | 0-7-1 | 8 | 31356 | 26.464 s |
| CNN | 43.8% | 0.0–100.0% | 0-7-1 | 8 | 25286 | 49.242 s |

## Face-à-face

| Première équipe | Deuxième équipe | Score première | IC 95% approx. |
|---|---|---:|---:|
| Material minimax | CNN | 50.0% | 0.0–100.0% |
| Material minimax | Transformer | 37.5% | 0.0–100.0% |
| CNN | Transformer | 37.5% | 0.0–100.0% |

Les scores d’entraînement et de tournoi ne mesurent pas une force générale aux échecs.
