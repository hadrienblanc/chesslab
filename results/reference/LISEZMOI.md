# Raw reference

These files are the trace of the run. The short note is iteration [01](../01-two-hours.md).

## Two-hour training

Folder [supervised-01](supervised-01).

- `run_metadata.json`: seeds, sizes, duration, final error.
- `training_metrics_cnn.csv`: convolutional net error at each pass.
- `training_metrics_transformer.csv`: chosen Transformer, pass by pass.
- `transformer_sweep.csv`: the 69 settings tried, with validation error.
- `tournament_results.csv`: score, wins, draws, losses.
- `tournament_matchups.csv`: each head-to-head score.
- `tournament_games.csv`: the 12 games, one row each.
- `tournament_metadata.json`: openings, depth, move cap.
- `tournament_results.md`: the same tournament, already in a table.

## Older demo

Folder [legacy-selfplay-01](legacy-selfplay-01). An older protocol, kept for history. Do not compare it with the numbers in iteration 01.
