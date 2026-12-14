"""Tiny value models for the from-scratch chess learning experiment."""
from __future__ import annotations

import torch
from torch import nn
import chess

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
    aux = torch.zeros((len(boards), 5), dtype=torch.float32)
    for batch_i, board in enumerate(boards):
        for square, piece in board.piece_map().items():
            row, col = 7 - chess.square_rank(square), chess.square_file(square)
            channel = PIECE_TO_ID[piece] - 1
            planes[batch_i, channel, row, col] = 1.0
            tokens[batch_i, square] = PIECE_TO_ID[piece]
        planes[batch_i, 12].fill_(float(board.turn == chess.WHITE))
        for j, right in enumerate((chess.BB_H1, chess.BB_A1, chess.BB_H8, chess.BB_A8)):
            has_right = bool(board.castling_rights & right)
            planes[batch_i, 13 + j].fill_(float(has_right))
            aux[batch_i, j] = float(has_right)
        if board.ep_square is not None:
            row, col = 7 - chess.square_rank(board.ep_square), chess.square_file(board.ep_square)
            planes[batch_i, 17, row, col] = 1.0
            aux[batch_i, 4] = float(board.ep_square) / 63.0
    return planes.to(device), tokens.to(device), aux.to(device)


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
        width = 32
        self.body = nn.Sequential(nn.Conv2d(18, width, 3, padding=1), nn.ReLU(),
                                  ResidualBlock(width), ResidualBlock(width))
        self.value = nn.Sequential(nn.Flatten(), nn.Linear(width * 64, 128), nn.ReLU(),
                                   nn.Linear(128, 1), nn.Tanh())

    def forward(self, planes, tokens=None, aux=None):
        return self.value(self.body(planes))


class SmallTransformer(nn.Module):
    def __init__(self):
        super().__init__()
        width = 64
        self.piece_embedding = nn.Embedding(13, width)
        self.square_embedding = nn.Embedding(64, width)
        self.aux_projection = nn.Linear(5, width)
        layer = nn.TransformerEncoderLayer(d_model=width, nhead=4, dim_feedforward=128,
                                           dropout=0.0, batch_first=True, norm_first=True,
                                           activation="gelu")
        self.encoder = nn.TransformerEncoder(layer, num_layers=2, enable_nested_tensor=False)
        self.value = nn.Sequential(nn.LayerNorm(width), nn.Linear(width, 1), nn.Tanh())
        self.register_buffer("squares", torch.arange(64), persistent=False)

    def forward(self, planes=None, tokens=None, aux=None):
        x = self.piece_embedding(tokens) + self.square_embedding(self.squares)[None, :, :]
        x = x + self.aux_projection(aux)[:, None, :]
        x = self.encoder(x)
        return self.value(x.mean(dim=1))


def create_model(name: str) -> nn.Module:
    if name == "cnn":
        return SmallCNN()
    if name == "transformer":
        return SmallTransformer()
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
        prediction = model(planes, tokens, aux).squeeze(1)
        values.extend(prediction.cpu().tolist())
    return values


def load_model(path: str, device: torch.device):
    checkpoint = torch.load(path, map_location=device, weights_only=False)
    model = create_model(checkpoint["architecture"]).to(device)
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    return model
