"""Quoridor board logic: 9x9 grid, pawns, walls, move generation, BFS path rule."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import FrozenSet, List, Optional, Set, Tuple

N = 9  # board dimension (cells)
MAX_WALLS = 10  # walls per player

# A move is one of:
#   ("move", r, c)             -> relocate pawn to (r, c)
#   ("wall", r, c, orient)     -> place wall; orient in {"H", "V"}
Move = Tuple[str, int, int, str]

# Direction vectors (dr, dc): up, down, left, right
DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


def _cid(r: int, c: int) -> int:
    return r * N + c


# Precomputed adjacency: ADJ[cell_id] = list of (neighbor_id, wset, k1, k2)
# wset == 'h' -> edge blocked if k1 or k2 present in h_walls
# wset == 'v' -> edge blocked if k1 or k2 present in v_walls
# k1/k2 are (r,c) tuples; (-1,-1) means "not applicable" (never in a wall set).
ADJ: List[List[Tuple[int, str, Tuple[int, int], Tuple[int, int]]]] = [[] for _ in range(N * N)]
for _r in range(N):
    for _c in range(N):
        _id = _cid(_r, _c)
        for _dr, _dc in DIRS:
            _nr, _nc = _r + _dr, _c + _dc
            if not (0 <= _nr < N and 0 <= _nc < N):
                continue
            _nid = _cid(_nr, _nc)
            if _dr != 0:  # vertical edge: h_walls
                if _dr > 0:  # moving down: keys (_r, _c) and (_r, _c-1)
                    ADJ[_id].append((_nid, "h", (_r, _c), (_r, _c - 1)))
                else:  # moving up: keys (_r-1, _c) and (_r-1, _c-1)
                    ADJ[_id].append((_nid, "h", (_r - 1, _c), (_r - 1, _c - 1)))
            else:  # horizontal edge: v_walls
                if _dc > 0:  # moving right: keys (_r, _c) and (_r-1, _c)
                    ADJ[_id].append((_nid, "v", (_r, _c), (_r - 1, _c)))
                else:  # moving left: keys (_r, _c-1) and (_r-1, _c-1)
                    ADJ[_id].append((_nid, "v", (_r, _c - 1), (_r - 1, _c - 1)))

# Move-generation cache keyed by (board, player). Boards are immutable/hashable.
_MOVE_CACHE: dict = {}


def clear_move_cache() -> None:
    _MOVE_CACHE.clear()


def _reach_set(b: "Board", start_id: int, opp_id: int) -> set:
    """Set of cell ids reachable from start_id without passing opp_id."""
    visited = bytearray(N * N)
    visited[start_id] = 1
    dq = deque([start_id])
    while dq:
        cid_ = dq.popleft()
        for (nid, wset, k1, k2) in ADJ[cid_]:
            if visited[nid] or nid == opp_id:
                continue
            wallset = b.h_walls if wset == "h" else b.v_walls
            if k1 in wallset or k2 in wallset:
                continue
            visited[nid] = 1
            dq.append(nid)
    return {i for i, v in enumerate(visited) if v}


@dataclass(frozen=True)
class Board:
    """Immutable board snapshot.

    p0_pos, p1_pos : (row, col) pawn positions.
                    p0 starts at (0,4) and aims for row 8.
                    p1 starts at (8,4) and aims for row 0.
    h_walls, v_walls : frozenset of (r, c) wall placements, r,c in 0..7.
        H wall (r,c) blocks vertical moves between (r,c)-(r+1,c) and (r,c+1)-(r+1,c+1).
        V wall (r,c) blocks horizontal moves between (r,c)-(r,c+1) and (r+1,c)-(r+1,c+1).
    walls_left : (p0_left, p1_left)
    """

    p0_pos: Tuple[int, int]
    p1_pos: Tuple[int, int]
    h_walls: FrozenSet[Tuple[int, int]]
    v_walls: FrozenSet[Tuple[int, int]]
    walls_left: Tuple[int, int]

    # ------------------------------------------------------------------ helpers
    def opponent(self, player: int) -> int:
        return 1 - player

    def pos(self, player: int) -> Tuple[int, int]:
        return self.p0_pos if player == 0 else self.p1_pos

    def goal_row(self, player: int) -> int:
        return 8 if player == 0 else 0

    def walls_left_count(self, player: int) -> int:
        return self.walls_left[player]

    # ---- edge blocking ------------------------------------------------------
    def _v_edge_blocked(self, r: int, c: int) -> bool:
        """Vertical adjacency edge between (r,c) and (r+1,c) blocked?"""
        return (r, c) in self.h_walls or (r, c - 1) in self.h_walls

    def _h_edge_blocked(self, r: int, c: int) -> bool:
        """Horizontal adjacency edge between (r,c) and (r,c+1) blocked?"""
        return (r, c) in self.v_walls or (r - 1, c) in self.v_walls

    def _edge_blocked_fast(self, r1: int, c1: int, r2: int, c2: int) -> bool:
        cid1 = _cid(r1, c1)
        cid2 = _cid(r2, c2)
        for (nid, wset, k1, k2) in ADJ[cid1]:
            if nid == cid2:
                if wset == "h":
                    return k1 in self.h_walls or k2 in self.h_walls
                return k1 in self.v_walls or k2 in self.v_walls
        return False

    def in_bounds(self, r: int, c: int) -> bool:
        return 0 <= r < N and 0 <= c < N

    # ---- legal pawn moves ---------------------------------------------------
    def pawn_moves(self, player: int) -> List[Tuple[int, int]]:
        """List of (r,c) squares the pawn can move to (normal steps + jumps)."""
        key = (self, player, "pawn")
        cached = _MOVE_CACHE.get(key)
        if cached is not None:
            return cached
        r, c = self.pos(player)
        or_, oc = self.pos(self.opponent(player))
        moves: List[Tuple[int, int]] = []

        # Normal orthogonal steps.
        for dr, dc in DIRS:
            nr, nc = r + dr, c + dc
            if not self.in_bounds(nr, nc):
                continue
            if (nr, nc) == (or_, oc):
                continue  # cannot step onto opponent
            if self._edge_blocked(r, c, nr, nc):
                continue
            moves.append((nr, nc))

        # Jumping when adjacent to opponent.
        for dr, dc in DIRS:
            if (r + dr, c + dc) != (or_, oc):
                continue
            # Straight jump target behind opponent.
            jr, jc = r + 2 * dr, c + 2 * dc
            straight_ok = (
                self.in_bounds(jr, jc)
                and not self._edge_blocked(or_, oc, jr, jc)
            )
            if straight_ok:
                moves.append((jr, jc))
                continue
            # Straight blocked by wall or edge -> diagonal around opponent.
            for sdr, sdc in ((dc, dr), (-dc, -dr)):  # perp and -perp
                tr, tc = or_ + sdr, oc + sdc
                sr, sc = r + sdr, c + sdc
                if not self.in_bounds(tr, tc):
                    continue
                if (tr, tc) == (or_, oc) or (tr, tc) == self.pos(self.opponent(player)):
                    continue
                # blocked if wall between B and T
                if self._edge_blocked(or_, oc, tr, tc):
                    continue
                moves.append((tr, tc))

        _MOVE_CACHE[key] = moves
        return moves

    def _edge_blocked(self, r1: int, c1: int, r2: int, c2: int) -> bool:
        """True if a wall blocks orthogonal adjacency between (r1,c1) and (r2,c2)."""
        return self._edge_blocked_fast(r1, c1, r2, c2)

    # ---- legal wall placements ---------------------------------------------
    def _wall_conflict(self, r: int, c: int, orient: str) -> bool:
        """True if placing wall (r,c,orient) overlaps or crosses an existing wall."""
        if orient == "H":
            # overlaps adjacent horizontal walls on same line; crosses vertical at same index
            if (r, c) in self.h_walls or (r, c - 1) in self.h_walls or (r, c + 1) in self.h_walls:
                return True
            return (r, c) in self.v_walls
        else:  # "V"
            if (r, c) in self.v_walls or (r - 1, c) in self.v_walls or (r + 1, c) in self.v_walls:
                return True
            return (r, c) in self.h_walls

    def _reach_set_from(self, start_id: int, opp_id: int) -> set:
        visited = bytearray(N * N)
        visited[start_id] = 1
        dq = deque([start_id])
        while dq:
            cid_ = dq.popleft()
            for (nid, wset, k1, k2) in ADJ[cid_]:
                if visited[nid] or nid == opp_id:
                    continue
                ws = self.h_walls if wset == "h" else self.v_walls
                if k1 in ws or k2 in ws:
                    continue
                visited[nid] = 1
                dq.append(nid)
        return {i for i, v in enumerate(visited) if v}

    def _reach_set_multi(self, starts, opp_id: int) -> set:
        visited = bytearray(N * N)
        dq = deque()
        for s in starts:
            if not visited[s]:
                visited[s] = 1
                dq.append(s)
        while dq:
            cid_ = dq.popleft()
            for (nid, wset, k1, k2) in ADJ[cid_]:
                if visited[nid] or nid == opp_id:
                    continue
                ws = self.h_walls if wset == "h" else self.v_walls
                if k1 in ws or k2 in ws:
                    continue
                visited[nid] = 1
                dq.append(nid)
        return {i for i, v in enumerate(visited) if v}

    def _edge_on_path(self, R: set, G: set, e1: int, e2: int) -> bool:
        return (e1 in R and e2 in G) or (e2 in R and e1 in G)

    def _reaches_with_wall(self, player: int, orient: str, r: int, c: int) -> bool:
        if orient == "H":
            nh = set(self.h_walls) | {(r, c)}
            nv = self.v_walls
        else:
            nh = self.h_walls
            nv = set(self.v_walls) | {(r, c)}
        trial = Board(self.p0_pos, self.p1_pos, frozenset(nh), frozenset(nv), self.walls_left)
        return self._reaches(trial, player)

    def _wall_blocked_edges(self, orient: str, r: int, c: int):
        if orient == "H":
            return (((r, c), (r + 1, c)), ((r, c + 1), (r + 1, c + 1)))
        return (((r, c), (r, c + 1)), ((r + 1, c), (r + 1, c + 1)))

    def wall_moves(self, player: int) -> List[Tuple[int, int, str]]:
        """List of (r,c,orient) wall placements that are geometrically legal
        and respect the path rule (both players can still reach their goal)."""
        key = (self, player, "wall")
        cached = _MOVE_CACHE.get(key)
        if cached is not None:
            return cached
        if self.walls_left[player] <= 0:
            _MOVE_CACHE[key] = []
            return []
        placements: List[Tuple[int, int, str]] = []
        for orient in ("H", "V"):
            for r in range(N - 1):
                for c in range(N - 1):
                    if self._wall_conflict(r, c, orient):
                        continue
                    if not (
                        self._reaches_with_wall(0, orient, r, c)
                        and self._reaches_with_wall(1, orient, r, c)
                    ):
                        continue
                    placements.append((r, c, orient))
        _MOVE_CACHE[key] = placements
        return placements

    def _paths_exist(self, b: "Board") -> bool:
        """BFS: both players can reach their goal row."""
        return self._reaches(b, 0) and self._reaches(b, 1)

    def _reaches(self, b: "Board", player: int) -> bool:
        """Fast BFS: can `player` reach their goal row?"""
        start = _cid(*b.pos(player))
        goal_row = b.goal_row(player)
        opp = _cid(*b.pos(b.opponent(player)))
        visited = bytearray(N * N)
        visited[start] = 1
        dq = deque([start])
        while dq:
            cid_ = dq.popleft()
            if cid_ // N == goal_row:
                return True
            for (nid, wset, k1, k2) in ADJ[cid_]:
                if visited[nid] or nid == opp:
                    continue
                wallset = b.h_walls if wset == "h" else b.v_walls
                if k1 in wallset or k2 in wallset:
                    continue
                visited[nid] = 1
                dq.append(nid)
        return False

    def shortest_path_len(self, player: int) -> Optional[int]:
        """Fast BFS distance from pawn to goal row (None if unreachable)."""
        start = _cid(*self.pos(player))
        goal_row = self.goal_row(player)
        if start // N == goal_row:
            return 0
        opp = _cid(*self.pos(self.opponent(player)))
        dist = [-1] * (N * N)
        dist[start] = 0
        dq = deque([start])
        while dq:
            cid_ = dq.popleft()
            d = dist[cid_]
            for (nid, wset, k1, k2) in ADJ[cid_]:
                if dist[nid] != -1 or nid == opp:
                    continue
                wallset = self.h_walls if wset == "h" else self.v_walls
                if k1 in wallset or k2 in wallset:
                    continue
                dist[nid] = d + 1
                if nid // N == goal_row:
                    return d + 1
                dq.append(nid)
        return None

    # ---- applying a move ----------------------------------------------------
    def apply(self, move: Move, player: int) -> "Board":
        kind = move[0]
        if kind == "move":
            _, r, c, _ = move
            if player == 0:
                return Board((r, c), self.p1_pos, self.h_walls, self.v_walls, self.walls_left)
            return Board(self.p0_pos, (r, c), self.h_walls, self.v_walls, self.walls_left)
        if kind == "wall":
            _, r, c, orient = move
            if player == 0:
                wl = (self.walls_left[0] - 1, self.walls_left[1])
            else:
                wl = (self.walls_left[0], self.walls_left[1] - 1)
            if orient == "H":
                nh = set(self.h_walls) | {(r, c)}
                return Board(self.p0_pos, self.p1_pos, frozenset(nh), self.v_walls, wl)
            nv = set(self.v_walls) | {(r, c)}
            return Board(self.p0_pos, self.p1_pos, self.h_walls, frozenset(nv), wl)
        raise ValueError(f"unknown move kind: {kind}")

    def all_legal_moves(self, player: int) -> List[Move]:
        """All legal moves (pawn + wall) for the given player."""
        key = (self, player, "all")
        cached = _MOVE_CACHE.get(key)
        if cached is not None:
            return cached
        moves: List[Move] = [("move", r, c, "") for (r, c) in self.pawn_moves(player)]
        for (r, c, orient) in self.wall_moves(player):
            moves.append(("wall", r, c, orient))
        _MOVE_CACHE[key] = moves
        return moves

    def winner(self) -> Optional[int]:
        if self.p0_pos[0] == self.goal_row(0):
            return 0
        if self.p1_pos[0] == self.goal_row(1):
            return 1
        return None

    def clone(self) -> "Board":
        return Board(
            self.p0_pos,
            self.p1_pos,
            frozenset(self.h_walls),
            frozenset(self.v_walls),
            self.walls_left,
        )

    @classmethod
    def initial(cls) -> "Board":
        return Board(
            (0, 4),
            (8, 4),
            frozenset(),
            frozenset(),
            (MAX_WALLS, MAX_WALLS),
        )
