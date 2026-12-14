# Chess mini-tournament

Alpha-beta minimax at depth 2; a budget of 8 continuation nodes per legal move; colors swapped.
Models are evaluated on CPU or GPU depending on what is available; compute time is reported separately.

A game that hits the move cap is broken by remaining material. Those results are marked `material_at_ply_cap` in the CSV. That is not a win under normal chess rules.

| Rank | Agent | Score | W-D-L | Games | Mean time / game |
|---:|---|---:|---:|---:|---:|
| 1 | Material minimax | 100.0% | 4-0-0 | 4 | 36.617 s |
| 2 | CNN | 25.0% | 0-2-2 | 4 | 45.852 s |
| 3 | Transformer | 25.0% | 0-2-2 | 4 | 56.302 s |

Small exploratory sample: rerun with another seed before drawing a conclusion.
The score ranks players inside this protocol. Time is shown so the cost of each evaluator stays visible.
