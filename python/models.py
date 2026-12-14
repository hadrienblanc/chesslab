"""Small value models and shared board features for ChessLab."""
from __future__ import annotations

import math

import torch
from torch import nn
import chess

CHECKPOINT_FORMAT = 2
DEFAULT_TRANSFORMER_CONFIG = {
    "width": 64,
    "heads": 4,
    "feedforward": 128,
    "layers": 2,
    "dropout": 0.0,
}
PIECE_VALUES = {
    chess.PAWN: 1.0,
    chess.KNIGHT: 3.2,
    chess.BISHOP: 3.3,
    chess.ROOK: 5.0,
    chess.QUEEN: 9.0,
}
MATERIAL_SCALE = 4.0

PIECES = [
    chess.Piece(chess.PAWN, chess.WHITE), chess.Piece(chess.KNIGHT, chess.WHITE),
    chess.Piece(chess.BISHOP, chess.WHITE), chess.Piece(chess.ROOK, chess.WHITE),
    chess.Piece(chess.QUEEN, chess.WHITE), chess.Piece(chess.KING, chess.WHITE),
    chess.Piece(chess.PAWN, chess.BLACK), chess.Piece(chess.KNIGHT, chess.BLACK),
    chess.Piece(chess.BISHOP, chess.BLACK), chess.Piece(chess.ROOK, chess.BLACK),
    chess.Piece(chess.QUEEN, chess.BLACK), chess.Piece(chess.KING, chess.BLACK),
]
PIECE_TO_ID = {piece: i + 1 for i, piece in enumerate(PIECES)}


def encode_boards(boards: list[chess.Board], device: torch.device):
    planes = torch.zeros((len(boards), 18, 8, 8), dtype=torch.float32)
    tokens = torch.zeros((len(boards), 64), dtype=torch.long)
    # Aux features: four castling rights, en-passant file, side to move.
    aux = torch.zeros((len(boards), 6), dtype=torch.float32)
    for batch_i, board in enumerate(boards):
        for square, piece in board.piece_map().items():
            row, col = 7 - chess.square_rank(square), chess.square_file(square)
            channel = PIECE_TO_ID[piece] - 1
            planes[batch_i, channel, row, col] = 1.0
            tokens[batch_i, square] = PIECE_TO_ID[piece]
        planes[batch_i, 12].fill_(float(board.turn == chess.WHITE))
        aux[batch_i, 5] = float(board.turn == chess.WHITE)
        for j, right in enumerate((chess.BB_H1, chess.BB_A1, chess.BB_H8, chess.BB_A8)):
            has_right = bool(board.castling_rights & right)
            planes[batch_i, 13 + j].fill_(float(has_right))
            aux[batch_i, j] = float(has_right)
        if board.ep_square is not None:
            row, col = 7 - chess.square_rank(board.ep_square), chess.square_file(board.ep_square)
            planes[batch_i, 17, row, col] = 1.0
            aux[batch_i, 4] = float(board.ep_square) / 63.0
    return planes.to(device), tokens.to(device), aux.to(device)


def material_score_white(board: chess.Board) -> float:
    return sum(PIECE_VALUES.get(piece.piece_type, 0.0) * (1.0 if piece.color else -1.0)
               for piece in board.piece_map().values())


def material_pawns_for_turn(board: chess.Board) -> float:
    """Piece count in pawns, from the side-to-move's view."""
    score = material_score_white(board)
    if board.turn == chess.BLACK:
        score = -score
    return score


def material_value_for_turn(board: chess.Board) -> float:
    """Smooth material target in [-1, 1], from the side-to-move's view."""
    return math.tanh(material_pawns_for_turn(board) / MATERIAL_SCALE)


class ResidualBlock(nn.Module):
    def __init__(self, width: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(width, width, 3, padding=1, bias=False),
            nn.BatchNorm2d(width), nn.ReLU(),
            nn.Conv2d(width, width, 3, padding=1, bias=False),
            nn.BatchNorm2d(width),
        )

    def forward(self, x):
        return torch.relu(x + self.net(x))


class SmallCNN(nn.Module):
    def __init__(self):
        super().__init__()
        # About the same parameter budget as SmallTransformer (~72k).
        width = 24
        self.body = nn.Sequential(nn.Conv2d(18, width, 3, padding=1), nn.ReLU(),
                                  ResidualBlock(width), ResidualBlock(width))
        self.value = nn.Sequential(nn.Flatten(), nn.Linear(width * 64, 32), nn.ReLU(),
                                   nn.Linear(32, 1), nn.Tanh())

    def forward(self, planes, tokens=None, aux=None):
        return self.value(self.body(planes))


class SmallTransformer(nn.Module):
    def __init__(self, config: dict | None = None):
        super().__init__()
        config = {**DEFAULT_TRANSFORMER_CONFIG, **(config or {})}
        width = int(config["width"])
        heads = int(config["heads"])
        feedforward = int(config["feedforward"])
        layers = int(config["layers"])
        dropout = float(config["dropout"])
        if heads < 1 or width < 8 or width % heads != 0:
            raise ValueError("Transformer width must be >= 8 and divisible by heads")
        if feedforward < width or layers < 1 or not 0.0 <= dropout < 1.0:
            raise ValueError("Invalid Transformer feedforward, layers, or dropout setting")
        self.config = config
        self.residual = bool(config.get("residual", False))
        self.piece_embedding = nn.Embedding(13, width)
        self.square_embedding = nn.Embedding(64, width)
        self.aux_projection = nn.Linear(6, width)
        layer = nn.TransformerEncoderLayer(d_model=width, nhead=heads,
                                           dim_feedforward=feedforward,
                                           dropout=dropout, batch_first=True, norm_first=True,
                                           activation="gelu")
        self.encoder = nn.TransformerEncoder(layer, num_layers=layers, enable_nested_tensor=False)
        if self.residual:
            # The last layer starts at zero, so the note begins as the piece count.
            self.value = nn.Sequential(nn.LayerNorm(width), nn.Linear(width, 1))
            nn.init.zeros_(self.value[-1].weight)
            nn.init.zeros_(self.value[-1].bias)
        else:
            self.value = nn.Sequential(nn.LayerNorm(width), nn.Linear(width, 1), nn.Tanh())
        self.register_buffer("squares", torch.arange(64), persistent=False)

    def forward(self, planes=None, tokens=None, aux=None, material=None):
        x = self.piece_embedding(tokens) + self.square_embedding(self.squares)[None, :, :]
        x = x + self.aux_projection(aux)[:, None, :]
        x = self.encoder(x)
        raw = self.value(x.mean(dim=1))
        if not self.residual:
            return raw
        if material is None:
            raise ValueError("a residual model needs the piece count for each position")
        return torch.tanh(material.reshape(-1, 1) + raw)


def create_model(name: str, config: dict | None = None) -> nn.Module:
    if name == "cnn":
        if config not in (None, {}):
            raise ValueError("CNN does not accept a model config")
        return SmallCNN()
    if name == "transformer":
        return SmallTransformer(config)
    raise ValueError(f"unknown model: {name}")


@torch.no_grad()
def evaluate(model: nn.Module, boards: list[chess.Board], device: torch.device,
             batch_size: int = 128) -> list[float]:
    if not boards:
        return []
    model.eval()
    values = []
    for start in range(0, len(boards), batch_size):
        batch = boards[start:start + batch_size]
        planes, tokens, aux = encode_boards(batch, device)
        material = None
        if getattr(model, "residual", False):
            material = torch.tensor(
                [material_pawns_for_turn(board) / MATERIAL_SCALE for board in batch],
                dtype=torch.float32, device=device)
        prediction = model(planes, tokens, aux, material).squeeze(1)
        values.extend(prediction.cpu().tolist())
    return values


def load_model(path: str, device: torch.device):
    checkpoint = torch.load(path, map_location=device, weights_only=True)
    if checkpoint.get("format_version") != CHECKPOINT_FORMAT:
        raise ValueError(
            f"Unsupported checkpoint format in {path}; retrain with the current ChessLab code."
        )
    model = create_model(checkpoint["architecture"], checkpoint.get("model_config")).to(device)
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    return model
