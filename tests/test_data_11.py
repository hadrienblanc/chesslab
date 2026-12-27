import io
import sys
import unittest
from pathlib import Path

import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from data_11 import QUOTA, accept, candidates, is_gm_text, iter_games


GAME = """[Event "T"]
[WhiteTitle "GM"]
[Black "Anon"]

1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Bxc6 dxc6 5. O-O Nf6 *

[Event "Other"]
[White "A"]
[Black "B"]

1. d4 d5 *

"""


class Data11Tests(unittest.TestCase):
    def test_grandmaster_title_is_recognized(self):
        self.assertTrue(is_gm_text('[BlackTitle "WGM"]\n'))
        self.assertFalse(is_gm_text('[WhiteTitle "IM"]\n'))

    def test_only_the_grandmaster_game_is_parsed(self):
        games = list(iter_games(io.StringIO(GAME), is_gm_text))
        self.assertEqual(len(games), 1)
        self.assertEqual(games[0].headers["WhiteTitle"], "GM")

    def test_a_game_offers_a_capture_and_a_later_phase(self):
        game = chess.pgn.read_game(io.StringIO(GAME))
        buckets = [name for name, _board in candidates(game)]
        self.assertIn("opening", buckets)
        self.assertIn("capture", buckets)

    def test_a_full_bucket_refuses_another_row(self):
        counts = {name: 0 for name in QUOTA}
        counts["opening"] = QUOTA["opening"]
        fen = "8/8/8/8/8/8/4k3/4K3 w - - 0 1"
        seen = set()
        self.assertFalse(accept("opening", fen, seen, counts))
        self.assertTrue(accept("middlegame", fen, seen, counts))
        self.assertFalse(accept("endgame", fen, seen, counts))


if __name__ == "__main__":
    unittest.main()
