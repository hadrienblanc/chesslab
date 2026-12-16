"""Named opening lines. A position maps to one next move."""
from __future__ import annotations

import io
import random
from pathlib import Path

import chess
import chess.pgn


def load_opening_book(paths) -> dict[str, str]:
    """Map the first four FEN fields to the next move in the longest named line."""
    if isinstance(paths, (str, Path)):
        paths = [Path(paths)]
    else:
        paths = [Path(path) for path in paths]
    chosen: dict[str, tuple[int, str]] = {}
    for path in paths:
        text = path.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if not line.strip() or line.startswith("eco\t") or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            pgn = parts[2].strip()
            game = chess.pgn.read_game(io.StringIO(pgn))
            if game is None:
                continue
            moves = list(game.mainline_moves())
            board = game.board()
            for index, move in enumerate(moves):
                key = " ".join(board.fen().split()[:4])
                remaining = len(moves) - index
                current = chosen.get(key)
                if current is None or remaining > current[0]:
                    chosen[key] = (remaining, move.uci())
                board.push(move)
    return {key: uci for key, (_remaining, uci) in chosen.items()}


def _iter_lines(paths):
    if isinstance(paths, (str, Path)):
        paths = [Path(paths)]
    for path in paths:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if not line.strip() or line.startswith("eco\t") or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            game = chess.pgn.read_game(io.StringIO(parts[2].strip()))
            if game is None:
                continue
            yield list(game.mainline_moves())


def line_openings(paths, seed: int, count: int, plies: int, keep=None) -> list[chess.Board]:
    """First plies of named lines, in an order fixed by the seed.

    Random legal moves leave an opening book at once. These positions are
    still inside a named line, so a book can play the next moves.
    """
    boards = []
    seen = set()
    for moves in _iter_lines(paths):
        # One move must remain, so the named book still has something to play.
        if len(moves) <= plies:
            continue
        board = chess.Board()
        for move in moves[:plies]:
            board.push(move)
        key = board.fen()
        if key in seen:
            continue
        if keep is not None and not keep(board):
            continue
        seen.add(key)
        boards.append(board)
    order = list(range(len(boards)))
    random.Random(seed).shuffle(order)
    chosen = [boards[index] for index in order[:count]]
    if len(chosen) < count:
        raise ValueError(f"need {count} openings of {plies} plies, found {len(chosen)}")
    return chosen


class PolyglotBooks:
    """Several Polyglot books, read as one. Every listed move is a candidate."""

    def __init__(self, readers):
        self.readers = list(readers)

    def __len__(self) -> int:
        return sum(len(reader) for reader in self.readers)

    def find_all(self, board: chess.Board):
        seen = set()
        for reader in self.readers:
            for entry in reader.find_all(board):
                if entry.move in seen:
                    continue
                seen.add(entry.move)
                yield entry

    def find(self, board: chess.Board):
        for entry in self.find_all(board):
            return entry
        raise IndexError
