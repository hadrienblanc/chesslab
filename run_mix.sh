#!/bin/sh
# Iteration 03, one change: the piece count stays, the network learns the correction.
# The keep rule is fixed here, before the games are played.
# Keep the mix if it scores more than 12 points out of 24 against iteration 01.
# At 12-12, keep it only when its mean material is at least zero.
# A loss on points rejects it. The match against 02 is recorded and does not decide.
set -eu
cd "$(dirname "$0")"
RUN=runs/mix-03
mkdir -p "$RUN"

if [ ! -f "$RUN/TRAINING_COMPLETE" ]; then
  uv run --locked python python/train.py \
    --positions data/library/labeled.jsonl \
    --epochs 16 --batch-size 128 --learning-rate 0.001 \
    --transformer-width 128 --transformer-trials 1 \
    --residual --transformer-only \
    --seed 20261214 --run-dir "$RUN"
fi

play() {
  name_b=$1
  out=$2
  if [ -f "$out/summary.json" ]; then
    return 0
  fi
  mkdir -p "$out"
  uv run --locked python python/iteration_matches.py \
    --name-a 03 --checkpoint-a "$RUN/transformer_latest.pt" \
    --name-b "$name_b" --checkpoint-b "$3" \
    --games 24 --max-plies 80 --opening-plies 8 --depth 2 \
    --seed 20261214 --out-dir "$out"
}

play 01 runs/duel-03-01 runs/two-hour-tuning/transformer_latest.pt
play 02 runs/duel-03-02 runs/library-01/transformer_latest.pt

uv run --locked python - <<'PY'
import csv, json
from pathlib import Path

def score(path, name):
    points = 0.0
    material = []
    with Path(path).open() as handle:
        for row in csv.DictReader(handle):
            white = row["white"] == name
            result = row["result"]
            if result == "1/2-1/2":
                points += 0.5
            elif (result == "1-0" and white) or (result == "0-1" and not white):
                points += 1.0
            advantage = float(row["white_material_advantage"])
            material.append(advantage if white else -advantage)
    mean_material = sum(material) / len(material)
    return {"points": points, "games": len(material), "mean_material_pawns": round(mean_material, 2)}

versus_01 = score("runs/duel-03-01/games.csv", "03")
versus_02 = score("runs/duel-03-02/games.csv", "03")
kept = versus_01["points"] > 12 or (
    versus_01["points"] == 12 and versus_01["mean_material_pawns"] >= 0
)
decision = {
    "rule": "Keep only if the mix scores more than 12/24 against iteration 01. At 12-12, keep it only when its mean material is at least 0. The match against 02 does not decide.",
    "versus_01": versus_01,
    "versus_02": versus_02,
    "kept": kept,
}
Path("runs/mix-03/decision.json").write_text(json.dumps(decision, indent=2) + "\n")
print("MIX_03_DECISION", json.dumps(decision), flush=True)
PY
echo MIX_PIPELINE_COMPLETE
