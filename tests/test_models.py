import unittest
import sys
import tempfile
import pickle
from pathlib import Path

import chess
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from models import (
    MATERIAL_SCALE,
    create_model,
    encode_boards,
    load_model,
    material_pawns_for_turn,
    material_value_for_turn,
)


class UntrustedPayload:
    pass


class ModelInputTests(unittest.TestCase):
    def test_transformer_features_include_side_to_move(self):
        white_to_move = chess.Board()
        black_to_move = white_to_move.copy(stack=False)
        black_to_move.turn = chess.BLACK
        planes, tokens, aux = encode_boards([white_to_move, black_to_move], torch.device("cpu"))

        self.assertTrue(torch.equal(tokens[0], tokens[1]))
        self.assertEqual(aux[0, 5].item(), 1.0)
        self.assertEqual(aux[1, 5].item(), 0.0)
        self.assertTrue(torch.all(planes[0, 12] == 1.0))
        self.assertTrue(torch.all(planes[1, 12] == 0.0))

    def test_material_target_changes_perspective_with_turn(self):
        white_to_move = chess.Board()
        white_to_move.remove_piece_at(chess.D8)
        black_to_move = white_to_move.copy(stack=False)
        black_to_move.turn = chess.BLACK

        white_value = material_value_for_turn(white_to_move)
        black_value = material_value_for_turn(black_to_move)
        self.assertGreater(white_value, 0.0)
        self.assertAlmostEqual(white_value, -black_value, places=6)

    def test_model_sizes_are_comparable_and_outputs_are_scalar(self):
        boards = [chess.Board(), chess.Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq - 0 1")]
        planes, tokens, aux = encode_boards(boards, torch.device("cpu"))
        counts = []
        for name in ("cnn", "transformer"):
            model = create_model(name)
            counts.append(sum(parameter.numel() for parameter in model.parameters()))
            output = model(planes, tokens, aux)
            self.assertEqual(tuple(output.shape), (2, 1))
        self.assertLess(max(counts) / min(counts), 1.15)

    def test_zero_correction_matches_the_piece_count(self):
        board = chess.Board()
        board.remove_piece_at(chess.D8)
        model = create_model("transformer", {
            "width": 32, "heads": 4, "feedforward": 128, "layers": 1,
            "dropout": 0.0, "residual": True,
        })
        planes, tokens, aux = encode_boards([board], torch.device("cpu"))
        material = torch.tensor([material_pawns_for_turn(board) / MATERIAL_SCALE])
        output = model(planes, tokens, aux, material)
        self.assertAlmostEqual(float(output), material_value_for_turn(board), places=5)
        with self.assertRaisesRegex(ValueError, "piece count"):
            model(planes, tokens, aux)

    def test_old_checkpoint_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "old.pt"
            torch.save({"architecture": "cnn", "state_dict": {}}, path)
            with self.assertRaisesRegex(ValueError, "Unsupported checkpoint format"):
                load_model(str(path), torch.device("cpu"))

    def test_weights_only_loader_rejects_arbitrary_python_objects(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "untrusted.pt"
            torch.save({"payload": UntrustedPayload()}, path)
            with self.assertRaises(pickle.UnpicklingError):
                load_model(str(path), torch.device("cpu"))


if __name__ == "__main__":
    unittest.main()
