"""Classical-search AI for Quoridor: Easy / Medium / Hard agents.

Easy   : random legal move, or greedy (step that minimises own shortest path).
Medium : minimax with alpha-beta pruning at a fixed depth (>=3) + evaluation.
Hard   : minimax + alpha-beta + iterative deepening, 2 s per move, move ordering.
"""

from __future__ import annotations

import random
import time
from math import inf
from typing import List, Optional, Tuple

from board import Board, Move, N, MAX_WALLS

# --------------------------------------------------------------------------- #
# Evaluation function
# --------------------------------------------------------------------------- #
# score(player) = w_path * (opp_path - self_path)
#               + w_walls * (self_walls - opp_walls)
#               + w_mob *  (self_mobility - opp_mobility)
#               + w_prog * (self_start_dist - self_path)   # progress toward goal
#
# Features (justification):
#   path    : core objective -- being closer to the opposite base line wins games.
#   walls   : more walls remaining = more future control; spending walls is a cost.
#   mobility: more legal replies = harder to trap / more flexibility.
#   prog    : distance already covered breaks ties and rewards forward momentum.
#
# Weights were chosen by hand and confirmed with ablation experiments
# (see experiments.py / report): path dominates, walls secondary.
W_PATH = 10.0
W_WALLS = 1.0
W_MOB = 0.5
W_PROG = 0.25

START_DIST = 8  # Manhattan distance from base line to opposite base line

_WIN = 1e6


def evaluate(board: Board, player: int) -> float:
    """Heuristic score of `board` from `player`'s perspective (higher = better)."""
    opp = 1 - player
    winner = board.winner()
    if winner == player:
        return _WIN
    if winner == opp:
        return -_WIN

    self_path = board.shortest_path_len(player)
    opp_path = board.shortest_path_len(opp)
    if self_path is None:
        self_path = 40  # unreachable: heavily penalised
    if opp_path is None:
        opp_path = 40

    path_score = (opp_path - self_path) * W_PATH

    walls_score = (board.walls_left[player] - board.walls_left[opp]) * W_WALLS

    # Pawn mobility is cheap to compute at every leaf and is a useful
    # trap/escape signal.  Wall mobility is deliberately excluded: it would
    # require path checks for both players at every node and dominates the
    # search without improving play.
    self_mob = len(board.pawn_moves(player))
    opp_mob = len(board.pawn_moves(opp))
    mob_score = (self_mob - opp_mob) * W_MOB

    # Progress: how much of the 8-step journey is complete.
    start_dist = abs(board.pos(player)[0] - (8 if player == 0 else 0))
    prog_score = (START_DIST - self_path) * W_PROG

    return path_score + walls_score + mob_score + prog_score


# --------------------------------------------------------------------------- #
# Move ordering (cheap heuristic) -- tried first to improve alpha-beta cutoffs
# --------------------------------------------------------------------------- #
def _order_moves(board: Board, player: int, moves: List[Move]) -> List[Move]:
    def key(m: Move) -> Tuple[int, int]:
        if m[0] == "move":
            _, r, c, _ = m
            pr, pc = board.pos(player)
            dist_before = abs(pr - board.goal_row(player)) + abs(pc - 4)
            dist_after = abs(r - board.goal_row(player)) + abs(c - 4)
            jump = 0 if abs(r - pr) + abs(c - pc) == 2 else 1
            # closer after move, jumps first
            return (jump, dist_after - dist_before)
        # wall moves: prefer centre / near opponent
        _, r, c, _ = m
        or_, oc = board.pos(1 - player)
        return (2, abs(r - or_) + abs(c - oc))

    return sorted(moves, key=key)


def _root_order_moves(board: Board, player: int, moves: List[Move]) -> List[Move]:
    """Order root moves by a one-ply tactical score so strong replies are tried first.

    This is only move ordering; the evaluation function still decides values.
    Pawn moves are scored by own path improvement.  Wall moves are scored by how
    much they increase the opponent's shortest path, with a bonus for a wall that
    blocks the opponent's immediate forward step.
    """
    opp = 1 - player

    def path_len(b: Board, p: int) -> int:
        v = b.shortest_path_len(p)
        return 40 if v is None else v

    self_before = path_len(board, player)
    opp_before = path_len(board, opp)

    def score(m: Move) -> float:
        nb = board.apply(m, player)
        if m[0] == "move":
            self_after = path_len(nb, player)
            return float(self_before - self_after) * 10.0
        opp_after = path_len(nb, opp)
        s = float(opp_after - opp_before) * 10.0
        or_, oc = board.pos(opp)
        dir_ = 1 if opp == 0 else -1
        fr = or_ + dir_
        if m[3] == "H" and 0 <= fr < N:
            if dir_ == 1 and (m[1], m[2]) == (or_, oc):
                s += 15.0
            if dir_ == -1 and (m[1], m[2]) == (or_ - 1, oc):
                s += 15.0
        return s

    return sorted(moves, key=score, reverse=True)


# --------------------------------------------------------------------------- #
# Negamax search with alpha-beta pruning
# --------------------------------------------------------------------------- #
class _Timeout(Exception):
    pass


class Searcher:
    def __init__(self, time_limit: float = 2.0):
        self.time_limit = time_limit
        self.start_time: float = 0.0
        self.nodes = 0
        self.depth_reached = 0
        self._stop = False
        self.effective_limit: float = time_limit

    def _check_time(self) -> None:
        if self._stop:
            raise _Timeout()
        limit = self.effective_limit if self.effective_limit is not None else self.time_limit
        if time.monotonic() - self.start_time > limit:
            self._stop = True
            raise _Timeout()

    # ---- plain minimax (no pruning), fixed depth -- used for experiments ----
    def minimax_value(self, board: Board, player: int, depth: int) -> Tuple[float, int]:
        """Return (value, nodes) for plain minimax at fixed depth (no alpha-beta)."""
        self.nodes = 0

        def rec(b: Board, p: int, d: int) -> float:
            self.nodes += 1
            w = b.winner()
            if w is not None:
                return _WIN if w == player else -_WIN
            if d == 0:
                return evaluate(b, player)
            if p == player:
                best = -inf
                for m in b.all_legal_moves(p):
                    val = rec(b.apply(m, p), 1 - p, d - 1)
                    if val > best:
                        best = val
                return best
            best = inf
            for m in b.all_legal_moves(p):
                val = rec(b.apply(m, p), 1 - p, d - 1)
                if val < best:
                    best = val
            return best

        return rec(board, player, depth), self.nodes

    # ---- negamax + alpha-beta with optional time limit ---------------------
    def _negamax(
        self,
        board: Board,
        player: int,
        depth: int,
        alpha: float,
        beta: float,
        timed: bool,
    ) -> float:
        self.nodes += 1
        if timed:
            self._check_time()

        w = board.winner()
        if w is not None:
            return _WIN if w == player else -_WIN
        if depth == 0:
            return evaluate(board, player)

        best = -inf
        opp = 1 - player

        def path_len(b: Board, p: int) -> int:
            v = b.shortest_path_len(p)
            return 40 if v is None else v

        self_before = path_len(board, player)

        # Pawn moves first: few, cheap to order, and often produce cutoffs so
        # expensive wall generation can be skipped.
        pawn_moves = [("move", r, c, "") for (r, c) in board.pawn_moves(player)]

        def pawn_key(m: Move) -> float:
            nb = board.apply(m, player)
            return float(self_before - path_len(nb, player)) * 10.0

        for m in sorted(pawn_moves, key=pawn_key, reverse=True):
            val = -self._negamax(board.apply(m, player), opp, depth - 1, -beta, -alpha, timed)
            if val > best:
                best = val
            if val > alpha:
                alpha = val
            if alpha >= beta:
                return best

        if board.walls_left[player] <= 0:
            return best

        opp_before = path_len(board, opp)

        wall_moves = [("wall", r, c, orient) for (r, c, orient) in board.wall_moves(player)]

        def wall_key(m: Move) -> float:
            nb = board.apply(m, player)
            opp_after = path_len(nb, opp)
            s = float(opp_after - opp_before) * 10.0
            or_, oc = board.pos(opp)
            dir_ = 1 if opp == 0 else -1
            fr = or_ + dir_
            if m[3] == "H" and 0 <= fr < N:
                if dir_ == 1 and (m[1], m[2]) == (or_, oc):
                    s += 15.0
                if dir_ == -1 and (m[1], m[2]) == (or_ - 1, oc):
                    s += 15.0
            return s

        for m in sorted(wall_moves, key=wall_key, reverse=True):
            val = -self._negamax(board.apply(m, player), opp, depth - 1, -beta, -alpha, timed)
            if val > best:
                best = val
            if val > alpha:
                alpha = val
            if alpha >= beta:
                break
        return best

    def iterative_deepening(
        self,
        board: Board,
        player: int,
    ) -> Tuple[Move, int, int]:
        """Return (best_move, nodes, depth_reached) within time_limit."""
        self.nodes = 0
        self.depth_reached = 0
        self.start_time = time.monotonic()
        self._stop = False
        self.effective_limit = max(0.05, self.time_limit - 0.05)

        best_move: Optional[Move] = None
        best_val = -inf
        depth = 1
        self.depth_reached = 0

        # Seed first move ordering with a quick greedy preference.
        moves = board.all_legal_moves(player)
        if not moves:
            raise RuntimeError("no legal moves available")
        best_move = moves[0]

        while True:
            if time.monotonic() - self.start_time >= self.time_limit:
                break
            try:
                alpha, beta = -inf, inf
                # Move ordering: strong one-ply replies first, then previous best move.
                ordered = _root_order_moves(board, player, moves)
                if best_move in ordered:
                    ordered.remove(best_move)
                    ordered.insert(0, best_move)

                iter_best = -inf
                iter_best_move = best_move
                for m in ordered:
                    val = -self._negamax(
                        board.apply(m, player), 1 - player, depth - 1, -beta, -alpha, True
                    )
                    if val > iter_best:
                        iter_best = val
                        iter_best_move = m
                    if val > alpha:
                        alpha = val
                best_val = iter_best
                best_move = iter_best_move
                self.depth_reached = depth
                depth += 1
            except _Timeout:
                break

        return best_move, self.nodes, self.depth_reached

    def fixed_depth_ab(self, board: Board, player: int, depth: int) -> Tuple[Move, int]:
        """Negamax + alpha-beta at fixed depth. Return (best_move, nodes)."""
        self.nodes = 0
        self.start_time = time.monotonic()
        self._stop = False

        best_move: Optional[Move] = None
        best_val = -inf
        alpha, beta = -inf, inf
        moves = _order_moves(board, player, board.all_legal_moves(player))
        for m in moves:
            val = -self._negamax(board.apply(m, player), 1 - player, depth - 1, -beta, -alpha, False)
            if val > best_val:
                best_val = val
                best_move = m
            if val > alpha:
                alpha = val
        return best_move, self.nodes


# --------------------------------------------------------------------------- #
# Agents
# --------------------------------------------------------------------------- #
class EasyAgent:
    """Random legal move, or greedy move that follows the shortest path to goal."""

    def __init__(self, greedy: bool = True, seed: int | None = None):
        self.greedy = greedy
        self.rng = random.Random(seed)

    def select(self, game) -> Move:
        moves = game.board.all_legal_moves(game.turn)
        if not moves:
            raise RuntimeError("no legal moves")
        if not self.greedy:
            return self.rng.choice(moves)
        # Greedy: pick the pawn move that minimises own shortest-path length;
        # if none improves, pick a random legal move.
        player = game.turn
        best_moves: List[Move] = []
        best_val = None
        for m in moves:
            if m[0] != "move":
                continue
            nb = game.board.apply(m, player)
            pl = nb.shortest_path_len(player)
            if pl is None:
                continue
            if best_val is None or pl < best_val:
                best_val = pl
                best_moves = [m]
            elif pl == best_val:
                best_moves.append(m)
        if best_moves:
            return self.rng.choice(best_moves)
        return self.rng.choice(moves)


class MediumAgent:
    """Minimax with alpha-beta at a fixed depth (>=3) using the evaluation function."""

    def __init__(self, depth: int = 3):
        self.depth = max(3, depth)
        self.searcher = Searcher(time_limit=0.0)  # no time limit for fixed depth
        self.nodes = 0

    def select(self, game) -> Move:
        move, nodes = self.searcher.fixed_depth_ab(game.board, game.turn, self.depth)
        self.nodes = nodes
        if move is None:
            moves = game.board.all_legal_moves(game.turn)
            return random.choice(moves) if moves else None  # type: ignore[return-value]
        return move


class RandomAgent:
    """Uniformly random legal move (baseline for strength experiments)."""

    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)

    def select(self, game) -> Move:
        moves = game.board.all_legal_moves(game.turn)
        if not moves:
            raise RuntimeError("no legal moves")
        return self.rng.choice(moves)


class GreedyAgent:
    """Greedy shortest-path agent (the 'Greedy AI' baseline)."""

    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)
        self.easy = EasyAgent(greedy=True, seed=seed)

    def select(self, game) -> Move:
        return self.easy.select(game)


class HardAgent:
    """Minimax + alpha-beta + iterative deepening, 2 s per move, move ordering.

    Always returns a legal move inside the time limit.
    """

    def __init__(self, time_limit: float = 2.0, seed: int | None = None):
        self.time_limit = time_limit
        self.searcher = Searcher(time_limit=time_limit)
        self.nodes = 0
        self.depth_reached = 0
        self.rng = random.Random(seed)

    def select(self, game) -> Move:
        move, nodes, depth = self.searcher.iterative_deepening(game.board, game.turn)
        self.nodes = nodes
        self.depth_reached = depth
        if move is None:
            moves = game.board.all_legal_moves(game.turn)
            return self.rng.choice(moves) if moves else None  # type: ignore[return-value]
        return move


def random_agent_select(game) -> Move:
    moves = game.board.all_legal_moves(game.turn)
    return random.choice(moves) if moves else None  # type: ignore[return-value]


def greedy_agent_select(game) -> Move:
    return EasyAgent(greedy=True).select(game)
