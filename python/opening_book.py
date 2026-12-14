"""Named opening lines. A position maps to one next move."""
from __future__ import annotations

from pathlib import Path

import chess
import chess.pgn
import io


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
