"""GameState: turn handling, move application/undo, terminal detection."""

from __future__ import annotations

from typing import List, Optional, Tuple

from board import Board, Move


class GameState:
    def __init__(self, board: Optional[Board] = None, turn: int = 0):
        self.board = board if board is not None else Board.initial()
        self.turn = turn
        self._history: List[Tuple[Board, int]] = []

    @property
    def player(self) -> int:
        return self.turn

    def clone(self) -> "GameState":
        gs = GameState(self.board.clone(), self.turn)
        gs._history = list(self._history)
        return gs

    def legal_moves(self) -> List[Move]:
        return self.board.all_legal_moves(self.turn)

    def apply(self, move: Move) -> None:
        self._history.append((self.board, self.turn))
        self.board = self.board.apply(move, self.turn)
        self.turn = 1 - self.turn

    def undo(self) -> None:
        if not self._history:
            return
        self.board, self.turn = self._history.pop()

    def winner(self) -> Optional[int]:
        return self.board.winner()

    def is_terminal(self) -> bool:
        return self.winner() is not None

    def walls_left(self, player: int) -> int:
        return self.board.walls_left_count(player)

    def reset(self) -> None:
        self.board = Board.initial()
        self.turn = 0
        self._history.clear()

    def copy_for_search(self) -> "GameState":
        return self.clone()
