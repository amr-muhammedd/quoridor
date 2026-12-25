"""Entry point: mode selection (HvH / HvC) and AI level picker, then launches GUI."""

from __future__ import annotations

import tkinter as tk
from functools import partial

from ai import EasyAgent, HardAgent, MediumAgent
from gui import run


def _build_agent(level: str):
    if level == "Easy":
        return EasyAgent(greedy=True)
    if level == "Medium":
        return MediumAgent(depth=3)
    if level == "Hard":
        return HardAgent(time_limit=2.0)
    raise ValueError(f"unknown level: {level}")


def _start_game(mode: str, level: str | None, root: tk.Tk, container: tk.Frame):
    for w in container.winfo_children():
        w.destroy()
    container.destroy()
    if mode == "HvH":
        p0_agent = p1_agent = None
    else:
        agent = _build_agent(level)
        p0_agent, p1_agent = None, agent  # human plays Blue; computer is Red
    run(
        p0_agent=p0_agent,
        p1_agent=p1_agent,
        mode=mode,
        level=level or "-",
        root=root,
    )


def _show_levels(root: tk.Tk, container: tk.Frame):
    for w in container.winfo_children():
        w.destroy()
    tk.Label(container, text="Human vs Computer", font=("Helvetica", 16, "bold")).pack(
        pady=(0, 12)
    )
    tk.Label(container, text="Choose computer strength:", bg=container["bg"]).pack(pady=(0, 8))
    for lvl in ("Easy", "Medium", "Hard"):
        tk.Button(
            container,
            text=f"{lvl} AI",
            width=24,
            command=partial(_start_game, "HvC", lvl, root, container),
        ).pack(pady=5)
    tk.Button(
        container,
        text="Back",
        width=24,
        command=partial(_build_menu, root, container),
    ).pack(pady=14)


def _build_menu(root: tk.Tk, container: tk.Frame):
    for w in container.winfo_children():
        w.destroy()
    tk.Label(container, text="Quoridor", font=("Helvetica", 20, "bold")).pack(pady=(0, 12))
    tk.Label(container, text="Choose a game mode", bg=container["bg"]).pack(pady=(0, 16))
    tk.Button(
        container,
        text="Human vs Human",
        width=26,
        command=partial(_start_game, "HvH", None, root, container),
    ).pack(pady=6)
    tk.Button(
        container,
        text="Human vs Computer",
        width=26,
        command=partial(_show_levels, root, container),
    ).pack(pady=6)
    tk.Button(container, text="Quit", width=26, command=root.destroy).pack(pady=6)


def main():
    root = tk.Tk()
    root.title("Quoridor - New Game")
    root.resizable(False, False)
    root.configure(bg="#f4f6f8")
    container = tk.Frame(root, padx=20, pady=20, bg="#f4f6f8")
    container.pack()
    _build_menu(root, container)
    root.mainloop()


if __name__ == "__main__":
    main()
