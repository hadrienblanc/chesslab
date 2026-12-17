import unittest
import sys
from pathlib import Path
from types import SimpleNamespace

import chess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from opening_book import line_openings
from tournament import (
    Agent, book_move, book_moves, choose_move, official_outcome, play, random_opening,
    score_interval, terminal_value,
)


class TournamentTests(unittest.TestCase):
    def test_threefold_repetition_is_a_draw(self):
        board = chess.Board()
        for uci in ("g1f3", "g8f6", "f3g1", "f6g8") * 2:
            board.push_uci(uci)
        self.assertTrue(board.is_repetition(3))
        self.assertEqual(terminal_value(board), 0.0)
        outcome = official_outcome(board)
        self.assertEqual(outcome.termination, chess.Termination.THREEFOLD_REPETITION)
        self.assertEqual(outcome.result(), "1/2-1/2")

    def test_checkmate_is_terminal(self):
        board = chess.Board("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1")
        self.assertEqual(terminal_value(board), 1.0)

    def test_book_move_is_used_only_while_the_line_matches(self):
        board = chess.Board()
        book = {" ".join(board.fen().split()[:4]): "e2e4"}
        self.assertEqual(book_move(board, book, 16).uci(), "e2e4")
        self.assertIsNone(book_move(board, {"8/8/8/8/8/8/8/8 w - -": "e2e4"}, 16))
        board.push_uci("e2e4")
        self.assertIsNone(book_move(board, book, 1))

    def test_polyglot_book_uses_the_highest_weight_move(self):
        board = chess.Board()
        move = chess.Move.from_uci("d2d4")

        class Book:
            def find(self, position):
                if position.fen() != board.fen():
                    raise IndexError
                return type("Entry", (), {"move": move})()

        self.assertEqual(book_move(board, Book(), 16), move)
        self.assertIsNone(book_move(board, Book(), 0))

    def test_every_listed_book_move_stays_available(self):
        board = chess.Board()
        moves = [chess.Move.from_uci(uci) for uci in ("e2e4", "d2d4", "c2c4")]

        class Book:
            def find_all(self, position):
                return [type("Entry", (), {"move": move})() for move in moves]

        self.assertEqual(set(book_moves(board, Book(), 16)), set(moves))
        chosen, _, _ = choose_move(board, Agent("pieces"), 1, only=moves[:1])
        self.assertEqual(chosen, moves[0])

    def test_line_openings_follow_named_lines(self):
        text = "eco\tname\tpgn\nC20\tOne\t1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6\nC20\tTwo\t1. d4 d5 2. c4 e6 3. Nc3 Nf6 4. Bg5 Be7\n"
        path = Path("/tmp/chesslab-openings-test.tsv")
        path.write_text(text, encoding="utf-8")
        first = line_openings([path], 7, 2, 6)
        second = line_openings([path], 7, 2, 6)
        self.assertEqual([board.fen() for board in first], [board.fen() for board in second])
        self.assertEqual(len(first[0].move_stack), 6)
        self.assertNotEqual(first[0].fen(), first[1].fen())

    def test_quiet_search_still_returns_a_legal_move(self):
        board = chess.Board()
        move, _nodes, _seconds = choose_move(board, Agent("pieces"), 1, quiet_plies=1)
        self.assertIn(move, board.legal_moves)

    def test_openings_are_seed_reproducible_and_legal(self):
        first = random_opening(2718, 8)
        second = random_opening(2718, 8)
        self.assertEqual(first.fen(), second.fen())
        self.assertTrue(first.is_valid())

    def test_score_interval_contains_observed_mean(self):
        points = [1.0, 0.5, 0.0, 1.0]
        low, high = score_interval(points)
        mean = 100.0 * sum(points) / len(points)
        self.assertLessEqual(low, mean)
        self.assertGreaterEqual(high, mean)

    def test_all_draws_do_not_produce_a_zero_width_interval(self):
        low, high = score_interval([0.5] * 8)
        self.assertLess(low, 50.0)
        self.assertGreater(high, 50.0)

    def test_a_stopped_game_is_not_scored_as_a_draw(self):
        opening = chess.Board()
        opening.remove_piece_at(chess.D8)
        _board, result, termination, advantage, _adjudicated, _, _claimable = play(
            Agent("Material minimax"), Agent("CNN"), opening,
            SimpleNamespace(max_plies=0, depth=1),
        )
        self.assertEqual(result, "*")
        self.assertEqual(termination, "unfinished")
        self.assertGreater(advantage, 3.0)

    def test_fifty_moves_without_a_capture_or_pawn_move_is_a_draw(self):
        board = chess.Board()
        board.halfmove_clock = 100
        outcome = official_outcome(board)
        self.assertEqual(outcome.termination, chess.Termination.FIFTY_MOVES)
        self.assertEqual(outcome.result(), "1/2-1/2")

    def test_mate_in_one_is_played_instead_of_the_fifty_move_claim(self):
        # White queen f7, kings h6 and h8. Qg7 is mate. The 50-move clock is already full.
        board = chess.Board("7k/5Q2/7K/8/8/8/8/8 w - - 100 80")
        self.assertIsNone(official_outcome(board))
        final, result, termination, *_ = play(
            Agent("Material minimax"), Agent("Material minimax"), board,
            SimpleNamespace(depth=1),
        )
        self.assertEqual(result, "1-0")
        self.assertEqual(termination, "checkmate")
        self.assertTrue(final.is_checkmate())

    def test_depth_one_node_count_does_not_double_count_leaves(self):
        move, nodes, _ = choose_move(chess.Board(), Agent("Material minimax"), 1)
        self.assertTrue(chess.Board().is_legal(move))
        self.assertEqual(nodes, 21)

    def test_per_player_stats_only_count_that_players_turns(self):
        white, black = Agent("White"), Agent("Black")
        _, _, _, _, _, stats, _ = play(
            white, black, chess.Board(), SimpleNamespace(max_plies=2, depth=1),
        )
        self.assertGreater(stats["White"]["nodes"], 0)
        self.assertGreater(stats["Black"]["nodes"], 0)
        self.assertGreaterEqual(stats["White"]["seconds"], 0.0)
        self.assertGreaterEqual(stats["Black"]["seconds"], 0.0)


if __name__ == "__main__":
    unittest.main()
