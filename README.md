# DEMO LINK

https://drive.google.com/file/d/1BDcCRN_x7T9snWP6ES74Kpe_fZns33Ky/view?usp=drive_link

# Quoridor Term Project

Complete two-player Quoridor with a Tkinter GUI and classical-search AI.

## Game
Quoridor is a 9x9 grid game. Two pawns start on opposite sides (Blue at row 0, Red at row 8). Players alternate: a pawn may step to an adjacent empty square, or jump over an adjacent opponent (straight, or diagonally around it when the straight jump is blocked). Each turn a player may also spend one of their 10 walls (Horizontal/Vertical) unless both pawns can still reach their goal rows. The first player to reach the opponent's goal row wins.

## Run
```
cd quoridor
python main.py
```
- Human vs Human: both players on the same keyboard.
- Human vs Computer: choose Easy/Medium/Hard. You play Blue; the computer plays Red.

## Installation
- Python 3.9+ with Tkinter (standard library).
- Charts/report require Pillow: `pip install Pillow`.

## Controls
- Move mode: click your pawn, then click a green dot to move.
- Wall mode: choose Horizontal/Vertical, then click a green-outlined starting square. The wall extends right (H) or down (V).
- Illegal moves/walls are rejected; the path rule is enforced with BFS.
- Game > New Game / Reset Board restarts.
- Toolbar Quit (and the Quit button) closes the game window.

## Screenshots
GUI screenshots are in IMG/:
- IMG/1.png
- IMG/2.png
- IMG/3.png

## Outputs
- `results/` — experiment data (CSV/JSON).
- `report/figures/` — charts (win rates, strength, pruning, iterative deepening).
- `report/Quoridor_Report.pdf` — full PDF report.

## Files
- `board.py` — immutable board, move generation, jumping, wall conflicts, BFS path rule.
- `game.py` — turn/terminal/wall-count state.
- `ai.py` — Easy/Medium/Hard agents, evaluation function, negamax alpha-beta, iterative deepening.
- `gui.py` — Tkinter interface.
- `main.py` — mode/level launcher.
- `experiments.py` — win rates, strength targets, pruning, iterative deepening, weight sensitivity.
- `make_charts.py` — report charts.
- `REPORT.md` — full experiment report.

## Experiments
```
python experiments.py winrates --games 50 --workers 4
python experiments.py strength --games 50 --workers 4
python experiments.py pruning --positions 20 --depth 3
python experiments.py id --id-games 10 --workers 4
python experiments.py weights --weight-positions 200 --depth 3 --max-examples 5
```
Results are written to `results/`; charts to `report/figures/`.
