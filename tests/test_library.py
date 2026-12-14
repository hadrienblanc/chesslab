import math
import sys
import tempfile
import unittest
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from label_positions import cp_to_target
from library_build import collect_epd, collect_pgn, phase_name, read_epd_boards, split_for
from train import fixed_transformer


class LibraryTests(unittest.TestCase):
    def test_phase_follows_piece_count(self):
        self.assertEqual(phase_name(chess.Board()), "opening")
        endgame = chess.Board("8/8/8/4k3/8/3K4/8/8 w - - 0 1")
        self.assertEqual(phase_name(endgame), "endgame")
        middle = chess.Board("r4rk1/ppp2ppp/8/3p4/3P4/8/PPP2PPP/R4RK1 w - - 0 1")
        self.assertEqual(phase_name(middle), "middlegame")

    def test_stockfish_score_squashes_to_a_signed_unit_range(self):
        self.assertEqual(cp_to_target(0), 0.0)
        self.assertGreater(cp_to_target(100), 0.0)
        self.assertLess(cp_to_target(-100), 0.0)
        self.assertAlmostEqual(cp_to_target(400), math.tanh(1.0))
        self.assertEqual(cp_to_target(10_000), 1.0)
        self.assertEqual(cp_to_target(-10_000), -1.0)

    def test_epd_suite_line_parses_and_skips_garbage(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.epd"
            path.write_text(
                "2k5/2p5/1q1p4/pPpPp1p1/N1P1Pp1p/P4PbP/KQ4P1/8 w - -; am Nxb6 + ? ; c1 diff=10\n"
                "this is not a position\n",
                encoding="utf-8",
            )
            boards = read_epd_boards(path)
            self.assertEqual(len(boards), 1)
            rows = collect_epd(path, "endgame", "fortresses", set())
            self.assertEqual(rows[0]["phase"], "endgame")
            self.assertEqual(rows[0]["source"], "fortresses")

    def test_pgn_keeps_one_new_position_per_phase(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "games.pgn"
            path.write_text(
                '[Event "t"]\n[Result "1-0"]\n\n1. e4 e5 2. Nf3 Nc6 1-0\n\n'
                '[Event "t2"]\n[Result "0-1"]\n\n1. d4 d5 2. c4 e6 0-1\n',
                encoding="utf-8",
            )
            rows = collect_pgn(path, per_phase=10, max_games=10, seen=set())
            self.assertTrue(rows)
            self.assertTrue(all(row["phase"] == "opening" for row in rows))
            self.assertTrue(all(row["split"] in {"train", "validation", "test"} for row in rows))

    def test_split_is_stable(self):
        self.assertEqual(split_for("elite:3"), split_for("elite:3"))

    def test_wide_transformer_is_one_configuration(self):
        configs = fixed_transformer(128, 0.001)
        self.assertEqual(len(configs), 1)
        config, learning_rate = configs[0]
        self.assertEqual(config["width"], 128)
        self.assertEqual(config["feedforward"], 512)
        self.assertEqual(learning_rate, 0.001)


if __name__ == "__main__":
    unittest.main()
