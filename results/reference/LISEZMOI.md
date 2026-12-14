# Raw reference

These files are the trace of each run. The short notes are iterations [02](../02-library.md) and [01](../01-two-hours.md).

## Library

Folder [02-library](02-library).

- `run_metadata.json`: sizes, the Stockfish-note lesson, final error.
- `training_metrics_cnn.csv`: convolutional net error at each pass.
- `training_metrics_transformer.csv`: width-128 Transformer, pass by pass.
- `stockfish_matches.csv`: the 24 games against Stockfish 19 at skill 3.
- `iteration_duel.csv`: the 24 games of iteration 01 against iteration 02.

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
