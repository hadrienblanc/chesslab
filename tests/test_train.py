import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from train import make_dataset, transformer_configs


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


if __name__ == "__main__":
    unittest.main()
