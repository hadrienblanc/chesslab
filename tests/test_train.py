import sys
import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from models import DEFAULT_TRANSFORMER_CONFIG, load_model
from train import make_dataset, run_model, transformer_configs


class TrainingDataTests(unittest.TestCase):
    def test_seed_recreates_game_level_splits_and_targets(self):
        first, first_games = make_dataset(games=10, max_plies=12, seed=91)
        second, second_games = make_dataset(games=10, max_plies=12, seed=91)
        self.assertEqual(first_games, second_games)
        for split in ("train", "validation", "test"):
            first_boards, first_labels = first[split]
            second_boards, second_labels = second[split]
            self.assertEqual([board.fen() for board in first_boards],
                             [board.fen() for board in second_boards])
            self.assertEqual(first_labels, second_labels)
            self.assertTrue(first_boards)
        feature_sets = {
            split: {tuple(board.fen().split()[:4]) for board in first[split][0]}
            for split in ("train", "validation", "test")
        }
        self.assertFalse(feature_sets["train"] & feature_sets["validation"])
        self.assertFalse(feature_sets["train"] & feature_sets["test"])
        self.assertFalse(feature_sets["validation"] & feature_sets["test"])

    def test_transformer_sweep_is_seeded_and_starts_with_default(self):
        first = transformer_configs(8, 77)
        second = transformer_configs(8, 77)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 8)
        self.assertEqual(first[0][0], {"width": 64, "heads": 4, "feedforward": 128,
                                       "layers": 2, "dropout": 0.0})
        for config, learning_rate in first:
            self.assertEqual(config["width"] % config["heads"], 0)
            self.assertGreaterEqual(config["feedforward"], config["width"])
            self.assertGreater(learning_rate, 0)

    def test_transformer_training_checkpoint_round_trips_config(self):
        splits, _ = make_dataset(games=10, max_plies=12, seed=92)
        train_boards = splits["train"][0]
        epoch_orders = [np.arange(len(train_boards))]
        args = SimpleNamespace(seed=93, learning_rate=0.0007, transformer_trials=1,
                               epochs=1, batch_size=8)
        previous_threads = torch.get_num_threads()
        torch.set_num_threads(1)
        try:
            with tempfile.TemporaryDirectory() as directory:
                result = run_model(
                    "transformer", args, torch.device("cpu"), Path(directory),
                    splits["train"], splits["validation"], splits["test"], epoch_orders,
                )
                model = load_model(str(Path(directory) / "transformer_latest.pt"),
                                   torch.device("cpu"))
                self.assertEqual(model.config, DEFAULT_TRANSFORMER_CONFIG)
                self.assertEqual(result["sweep_trials"], 1)
                self.assertGreaterEqual(result["test_mae"], 0.0)
        finally:
            torch.set_num_threads(previous_threads)

if __name__ == "__main__":
    unittest.main()
