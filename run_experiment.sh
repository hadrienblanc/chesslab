#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
  echo "Usage: ./run_experiment.sh RUN_DIRECTORY" >&2
  exit 2
fi

RUN_DIR=$1
mkdir -p "$RUN_DIR"
cd "$(dirname "$0")"

uv run python python/train.py \
  --iterations 3 \
  --games-per-iteration 3 \
  --max-plies 48 \
  --epochs 2 \
  --run-dir "$RUN_DIR"

uv run python python/tournament.py \
  --run-dir "$RUN_DIR" \
  --games-per-pair 2 \
  --max-plies 80 \
  --node-budget 8 \
  --depth 2
