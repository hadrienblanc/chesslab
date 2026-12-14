#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
  echo "Usage: ./run_experiment.sh RUN_DIRECTORY" >&2
  exit 2
fi

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
RUN_DIR=$1
case "$RUN_DIR" in
  /*) ;;
  *) RUN_DIR="$PWD/$RUN_DIR" ;;
esac
mkdir -p "$RUN_DIR"
cd "$SCRIPT_DIR"

uv run --locked python python/train.py \
  --games 100 \
  --max-plies 64 \
  --epochs 8 \
  --transformer-trials 8 \
  --run-dir "$RUN_DIR"

uv run --locked python python/tournament.py \
  --run-dir "$RUN_DIR" \
  --games-per-pair 4 \
  --max-plies 80 \
  --opening-plies 8 \
  --depth 2
