"""Tkinter graphical interface for Quoridor."""

from __future__ import annotations

import tkinter as tk
from typing import Optional

from board import Board, Move, N
from game import GameState

CELL = 62
MARGIN = 42
INFO_H = 112
WALL_WIDTH = 7

P0_COLOR = "#1f77b4"
P1_COLOR = "#d62728"
VALID_COLOR = "#2ca02c"
HILIGHT = "#ffd166"
PREVIEW_COLOR = "#777777"
BG = "#f4f6f8"
GRID = "#9aa4ad"


class QuoridorGUI:
    def __init__(
        self,
        master: tk.Tk,
        p0_agent,
        p1_agent,
        mode: str,
        level: str,
    ):
        self.master = master
        self.p0_agent = p0_agent
        self.p1_agent = p1_agent
        self.mode = mode
        self.level = level
        self.game = GameState()
        self.selected: Optional[tuple[int, int]] = None
        self.valid_targets: set[tuple[int, int]] = set()
        self.wall_mode = False
        self.wall_orient = "H"
        self.hover: Optional[tuple[int, int]] = None
        self.last_ai_text = ""

        master.title("Quoridor")
        master.resizable(False, False)
        master.configure(bg=BG)

        self._build_menu()
        self._build_info()
        self._build_board()
        self._draw_all()
        self._update_info()
        self._set_status(self._instructions())
        self._maybe_ai_move()

    # ------------------------------------------------------------------ UI
    def _build_menu(self):
        mbar = tk.Menu(self.master)
        game_menu = tk.Menu(mbar, tearoff=0)
        game_menu.add_command(label="New Game", command=self.reset_game)
        game_menu.add_command(label="Reset Board", command=self.reset_game)
        mbar.add_cascade(label="Game", menu=game_menu)
        mbar.add_command(label="Quit", command=self.master.destroy)
        self.master.config(menu=mbar)

    def _build_info(self):
        self.info = tk.Label(
            self.master, text="", font=("Helvetica", 16, "bold"), bg=BG, fg="#222"
        )
        self.info.pack(fill=tk.X, padx=8, pady=(8, 0))
        self.details = tk.Label(
            self.master, text="", font=("Helvetica", 11), bg=BG, fg="#333"
        )
        self.details.pack(fill=tk.X, padx=8)
        self.status = tk.Label(
            self.master, text="", font=("Helvetica", 10), bg=BG, fg="#444", wraplength=620
        )
        self.status.pack(fill=tk.X, padx=8, pady=(2, 6))

    def _build_board(self):
        size = MARGIN * 2 + N * CELL
        self.canvas = tk.Canvas(
            self.master,
            width=size,
            height=size,
            bg=BG,
            highlightthickness=0,
        )
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)

        controls = tk.Frame(self.master, bg=BG)
        controls.pack(fill=tk.X, padx=8, pady=6)
        self.move_btn = tk.Button(
            controls,
            text="Move Mode",
            command=self._enable_move_mode,
            bg="#d9e8f5",
            width=16,
        )
        self.move_btn.pack(side=tk.LEFT, padx=3)
        self.wall_btn = tk.Button(
            controls,
            text="Wall Mode",
            command=self._toggle_wall_mode,
            bg="#e2e2e2",
            width=16,
        )
        self.wall_btn.pack(side=tk.LEFT, padx=3)
        self.h_btn = tk.Button(
            controls,
            text="Wall: Horizontal",
            command=lambda: self._set_wall_orient("H"),
            width=20,
        )
        self.h_btn.pack(side=tk.LEFT, padx=3)
        self.v_btn = tk.Button(
            controls,
            text="Wall: Vertical",
            command=lambda: self._set_wall_orient("V"),
            width=20,
        )
        self.v_btn.pack(side=tk.LEFT, padx=3)
        tk.Button(controls, text="Clear", command=self._clear_selection, width=10).pack(
            side=tk.LEFT, padx=3
        )
        tk.Button(controls, text="Quit", command=self.master.destroy, width=10).pack(
            side=tk.LEFT, padx=3
        )
        self.hint = tk.Label(
            controls,
            text=f"{self.mode} / {self.level}",
            bg=BG,
            fg="#555",
        )
        self.hint.pack(side=tk.RIGHT, padx=6)

    # ---------------------------------------------------------------- drawing
    def _cell_px(self, r: int, c: int):
        x0 = MARGIN + c * CELL
        y0 = MARGIN + r * CELL
        return x0, y0, x0 + CELL, y0 + CELL

    def _draw_all(self):
        self.canvas.delete("all")
        b = self.game.board

        for i in range(N + 1):
            x = MARGIN + i * CELL
            y = MARGIN + i * CELL
            self.canvas.create_line(x, MARGIN, x, MARGIN + N * CELL, fill=GRID)
            self.canvas.create_line(MARGIN, y, MARGIN + N * CELL, y, fill=GRID)

        for (r, c) in b.h_walls:
            self._draw_wall(r, c, "H")
        for (r, c) in b.v_walls:
            self._draw_wall(r, c, "V")

        if self.wall_mode:
            self._draw_wall_anchors(b)

        for (r, c) in self.valid_targets:
            x0, y0, x1, y1 = self._cell_px(r, c)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            self.canvas.create_oval(
                cx - 10,
                cy - 10,
                cx + 10,
                cy + 10,
                fill=VALID_COLOR,
                outline="",
                tags="valid",
            )

        if self.selected is not None:
            r, c = self.selected
            x0, y0, x1, y1 = self._cell_px(r, c)
            self.canvas.create_rectangle(
                x0 + 4,
                y0 + 4,
                x1 - 4,
                y1 - 4,
                outline=HILIGHT,
                width=4,
                tags="selected",
            )

        if self.wall_mode and self.hover is not None:
            self._draw_wall_preview(b)

        self._draw_pawn(*b.p0_pos, P0_COLOR, "p0")
        self._draw_pawn(*b.p1_pos, P1_COLOR, "p1")

    def _draw_pawn(self, r: int, c: int, color: str, tag: str):
        x0, y0, x1, y1 = self._cell_px(r, c)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rad = CELL * 0.34
        self.canvas.create_oval(
            cx - rad,
            cy - rad,
            cx + rad,
            cy + rad,
            fill=color,
            outline="#222222",
            width=2,
            tags=tag,
        )

    def _draw_wall(self, r: int, c: int, orient: str):
        if orient == "H":
            x0 = MARGIN + c * CELL
            x1 = MARGIN + (c + 2) * CELL
            y0 = y1 = MARGIN + (r + 1) * CELL
        else:
            x = MARGIN + (c + 1) * CELL
            y0 = MARGIN + r * CELL
            y1 = MARGIN + (r + 2) * CELL
            x0 = x1 = x
        self.canvas.create_line(
            x0,
            y0,
            x1,
            y1,
            fill="#2b2b2b",
            width=WALL_WIDTH,
            capstyle=tk.ROUND,
            tags="wall",
        )

    def _draw_wall_anchors(self, b: Board):
        player = self.game.turn
        legal = {
            (r, c)
            for (r, c, orient) in b.wall_moves(player)
            if orient == self.wall_orient
        }
        for (r, c) in sorted(legal):
            x0, y0, x1, y1 = self._cell_px(r, c)
            self.canvas.create_rectangle(
                x0 + 3,
                y0 + 3,
                x1 - 3,
                y1 - 3,
                outline=VALID_COLOR,
                width=2,
                dash=(3, 3),
                tags="wall_anchor",
            )

    def _draw_wall_preview(self, b: Board):
        if self.hover is None:
            return
        r, c = self.hover
        if self.wall_orient == "H" and r > N - 2:
            return
        if self.wall_orient == "V" and c > N - 2:
            return
        if b._wall_conflict(r, c, self.wall_orient):
            return
        trial = self._trial_board_with_wall(b, self.game.turn, r, c, self.wall_orient)
        if trial is None:
            return
        if self.wall_orient == "H":
            x0 = MARGIN + c * CELL
            x1 = MARGIN + (c + 2) * CELL
            y0 = y1 = MARGIN + (r + 1) * CELL
        else:
            x = MARGIN + (c + 1) * CELL
            y0 = MARGIN + r * CELL
            y1 = MARGIN + (r + 2) * CELL
            x0 = x1 = x
        self.canvas.create_line(
            x0,
            y0,
            x1,
            y1,
            fill=PREVIEW_COLOR,
            width=WALL_WIDTH,
            dash=(6, 4),
            capstyle=tk.ROUND,
            tags="preview",
        )

    def _trial_board_with_wall(
        self, b: Board, player: int, r: int, c: int, orient: str
    ) -> Optional[Board]:
        if orient == "H":
            nh = set(b.h_walls) | {(r, c)}
            nv = b.v_walls
        else:
            nh = b.h_walls
            nv = set(b.v_walls) | {(r, c)}
        trial = Board(
            b.p0_pos, b.p1_pos, frozenset(nh), frozenset(nv), b.walls_left
        )
        if not trial._paths_exist(trial):
            return None
        return trial

    def _update_info(self):
        b = self.game.board
        winner = b.winner()
        if winner is not None:
            name = "Blue" if winner == 0 else "Red"
            self.info.config(text=f"{name} wins!", fg="#111111")
            self.details.config(
                text=f"Blue walls: {b.walls_left[0]}   Red walls: {b.walls_left[1]}"
            )
            return
        name = "Blue" if self.game.turn == 0 else "Red"
        color = P0_COLOR if self.game.turn == 0 else P1_COLOR
        self.info.config(text=f"{name}'s turn", fg=color)
        self.details.config(
            text=f"Blue walls: {b.walls_left[0]}   Red walls: {b.walls_left[1]}   "
            f"Mode: {self.mode} / {self.level}"
        )

    def _set_status(self, text: str):
        self.status.config(text=text)

    def _instructions(self) -> str:
        if self.game.is_terminal():
            return "Game over. Use Game > New Game to play again."
        if self.wall_mode:
            return (
                f"Wall mode: choose {self.wall_orient.lower()} orientation, then click a "
                "green-outlined starting square. The wall extends right (H) or down (V)."
            )
        return "Click your pawn to select it, then click a green dot to move."

    def _set_wall_orient(self, orient: str):
        self.wall_orient = orient
        self.h_btn.config(bg="#b9d9f0" if orient == "H" else "#e2e2e2")
        self.v_btn.config(bg="#b9d9f0" if orient == "V" else "#e2e2e2")
        self._draw_all()
        self._set_status(self._instructions())

    # ---------------------------------------------------------------- events
    def _on_motion(self, event):
        cell = self._cell_at(event.x, event.y)
        if cell != self.hover:
            self.hover = cell
            self._draw_all()

    def _on_leave(self, _event):
        if self.hover is not None:
            self.hover = None
            self._draw_all()

    def _cell_at(self, x: int, y: int) -> Optional[tuple[int, int]]:
        if not (MARGIN <= x < MARGIN + N * CELL and MARGIN <= y < MARGIN + N * CELL):
            return None
        c = (x - MARGIN) // CELL
        r = (y - MARGIN) // CELL
        if 0 <= r < N and 0 <= c < N:
            return r, c
        return None

    def _on_click(self, event):
        if self.game.is_terminal():
            self._set_status("Game over. Use Game > New Game to play again.")
            return
        if self._current_agent() is not None:
            self._set_status("Computer is thinking...")
            return
        cell = self._cell_at(event.x, event.y)
        if cell is None:
            return
        if self.wall_mode:
            self._handle_wall_click(*cell)
        else:
            self._handle_move_click(*cell)

    def _current_agent(self):
        return self.p0_agent if self.game.turn == 0 else self.p1_agent

    def _handle_move_click(self, row: int, col: int):
        b = self.game.board
        player = self.game.turn
        if self.selected is None:
            if (row, col) == b.pos(player):
                self.selected = (row, col)
                self.valid_targets = set(b.pawn_moves(player))
                self._draw_all()
                self._set_status("Pawn selected. Click a green dot to move, or click elsewhere to cancel.")
            else:
                self._set_status("Select your own pawn first.")
            return

        if (row, col) == b.pos(player):
            self._draw_all()
            return
        if (row, col) in self.valid_targets:
            self._apply(("move", row, col, ""))
            return

        self.selected = None
        self.valid_targets = set()
        self._draw_all()
        self._set_status("Illegal move. Click your pawn, then a valid green dot.")

    def _toggle_wall_mode(self):
        self.wall_mode = not self.wall_mode
        self.selected = None
        self.valid_targets = set()
        self.move_btn.config(bg="#d9e8f5" if not self.wall_mode else "#e2e2e2")
        self.wall_btn.config(bg="#e2e2e2" if not self.wall_mode else "#b9d9f0")
        self._draw_all()
        self._set_status(self._instructions())

    def _enable_move_mode(self):
        if self.wall_mode:
            self.wall_mode = False
            self.move_btn.config(bg="#d9e8f5")
            self.wall_btn.config(bg="#e2e2e2")
        self.selected = None
        self.valid_targets = set()
        self._draw_all()
        self._set_status(self._instructions())

    def _clear_selection(self):
        self.selected = None
        self.valid_targets = set()
        self._draw_all()

    # ---------------------------------------------------------------- walls
    def _handle_wall_click(self, row: int, col: int):
        b = self.game.board
        player = self.game.turn
        if b.walls_left[player] <= 0:
            self._set_status("No walls left for this player.")
            return
        if self.wall_orient == "H" and row > N - 2:
            self._set_status("A horizontal wall needs two rows of space.")
            return
        if self.wall_orient == "V" and col > N - 2:
            self._set_status("A vertical wall needs two columns of space.")
            return
        if b._wall_conflict(row, col, self.wall_orient):
            self._set_status("Illegal wall: it overlaps or crosses an existing wall.")
            return
        legal = (row, col, self.wall_orient) in set(b.wall_moves(player))
        if not legal:
            self._set_status("Illegal wall: it would completely block a player's path.")
            return
        self._apply(("wall", row, col, self.wall_orient))

    # ---------------------------------------------------------------- apply
    def _apply(self, move: Move):
        player = self.game.turn
        self.game.apply(move)
        self.selected = None
        self.valid_targets = set()
        self.wall_mode = False
        self.move_btn.config(bg="#d9e8f5")
        self.wall_btn.config(bg="#e2e2e2")
        self._draw_all()
        self._update_info()
        if self.game.is_terminal():
            winner = self.game.winner()
            name = "Blue" if winner == 0 else "Red"
            self._set_status(f"{name} wins! Use Game > New Game to play again.")
            return
        self._set_status(self._instructions())
        self.master.after(80, self._maybe_ai_move)

    def _maybe_ai_move(self):
        if self.game.is_terminal():
            self._update_info()
            return
        agent = self._current_agent()
        if agent is None:
            return
        self._set_status("Computer is thinking...")
        self.master.update_idletasks()
        move = None
        try:
            move = agent.select(self.game)
        except Exception as exc:  # pragma: no cover - defensive UI fallback
            self._set_status(f"AI error: {exc}")
            return
        if move is None:
            moves = self.game.board.all_legal_moves(self.game.turn)
            move = moves[0] if moves else None
        if move is not None:
            if hasattr(agent, "depth_reached"):
                self.last_ai_text = (
                    f"last AI move: depth {agent.depth_reached}, "
                    f"{agent.nodes} nodes"
                )
            self._apply(move)

    # ---------------------------------------------------------------- reset
    def reset_game(self):
        self.game.reset()
        self.selected = None
        self.valid_targets = set()
        self.wall_mode = False
        self.hover = None
        self.last_ai_text = ""
        self.move_btn.config(bg="#d9e8f5")
        self.wall_btn.config(bg="#e2e2e2")
        self._draw_all()
        self._update_info()
        self._set_status(self._instructions())
        self._maybe_ai_move()


def run(
    p0_agent=None,
    p1_agent=None,
    mode: str = "Human vs Computer",
    level: str = "-",
    root=None,
):
    if root is None:
        root = tk.Tk()
    QuoridorGUI(root, p0_agent, p1_agent, mode, level)
    root.mainloop()