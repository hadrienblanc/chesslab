#!/bin/sh
# Train on the position library, then play training matches against weak Stockfish.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$SCRIPT_DIR"

ENGINE=$SCRIPT_DIR/tools/stockfish/stockfish-linux-x86-64-universal
RAW=$SCRIPT_DIR/data/library/raw
POSITIONS=$SCRIPT_DIR/data/library/positions.jsonl
LABELED=$SCRIPT_DIR/data/library/labeled.jsonl
RUN=$SCRIPT_DIR/runs/library-01

if [ ! -x "$ENGINE" ]; then
  echo "Stockfish is missing: $ENGINE" >&2
  exit 1
fi

if [ ! -f "$POSITIONS" ]; then
  uv run --locked python python/library_build.py \
    --pgn "$RAW/lichess_elite_2025-11.pgn" \
    --raw-dir "$RAW" \
    --out "$POSITIONS" \
    --per-phase 2000 \
    --max-games 100000
fi

if [ ! -f "$LABELED" ]; then
  uv run --locked python python/label_positions.py \
    --engine "$ENGINE" \
    --src "$POSITIONS" \
    --out "$LABELED" \
    --depth 10 \
    --threads 4
fi

mkdir -p "$RUN"
if [ ! -f "$RUN/TRAINING_COMPLETE" ]; then
  uv run --locked python python/train.py \
    --positions "$LABELED" \
    --epochs 16 \
    --batch-size 128 \
    --learning-rate 0.001 \
    --transformer-width 128 \
    --transformer-trials 1 \
    --duration-seconds 14400 \
    --run-dir "$RUN" \
    --seed 20261214
fi

uv run --locked python python/training_matches.py \
  --engine "$ENGINE" \
  --checkpoint "$RUN/transformer_latest.pt" \
  --out-dir "$SCRIPT_DIR/data/library/matches" \
  --games 24 \
  --max-plies 60 \
  --depth 2 \
  --label-depth 10 \
  --seed 20261214

echo "LIBRARY_PIPELINE_COMPLETE"
