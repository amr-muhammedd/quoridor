"""Generate the Quoridor project report as a PDF (6-10 pages)."""

from __future__ import annotations

import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    Image, PageBreak, ListFlowable, ListItem,
)

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "report", "figures")
OUT = os.path.join(HERE, "report", "Quoridor_Report.pdf")

styles = getSampleStyleSheet()
title_style = ParagraphStyle("Title2", parent=styles["Title"], fontSize=20, spaceAfter=12)
h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=14, spaceBefore=14, spaceAfter=6, textColor=colors.HexColor("#1f3864"))
h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=11.5, spaceBefore=8, spaceAfter=4, textColor=colors.HexColor("#2e5496"))
body = ParagraphStyle("Body", parent=styles["BodyText"], fontSize=10.5, leading=14, spaceAfter=6, alignment=4)
bullet = ParagraphStyle("Bullet", parent=body, leftIndent=14, bulletIndent=4, spaceAfter=3)
small = ParagraphStyle("Small", parent=body, fontSize=9, leading=11, spaceAfter=4)

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm,
                        topMargin=2*cm, bottomMargin=2*cm)
story = []

def P(text, style=body):
    story.append(Paragraph(text, style))

def H1(text):
    story.append(Paragraph(text, h1))

def H2(text):
    story.append(Paragraph(text, h2))

def IMG(name, width=17*cm, caption=None):
    path = os.path.join(FIG, name)
    if os.path.exists(path):
        img = Image(path, width=width, height=width * 0.55)
        story.append(img)
        if caption:
            story.append(Paragraph(caption, small))
        story.append(Spacer(1, 0.2*cm))

def TABLE(data, widths=None):
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3864")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t)
    story.append(Spacer(1, 0.3*cm))

# ---------- Title ----------
story.append(Paragraph("Quoridor Term Project Report", title_style))
story.append(Paragraph("CSE472s Fall 2026 — Computer Player using Classical Search", h2))
story.append(Spacer(1, 0.2*cm))
P("This report describes a complete two-player Quoridor implementation with a graphical interface "
  "and a computer opponent built on minimax search with alpha-beta pruning and iterative deepening.")

# ---------- 1. Design & Architecture ----------
H1("1. Design and Architecture")
P("The project is organised as a small Python package with a clear separation of concerns:")
TABLE([
    ["Module", "Responsibility"],
    ["board.py", "Immutable 9x9 board, pawn moves, wall placement, jumping, path rule (BFS)"],
    ["game.py", "Turn handling, move application, terminal detection, reset"],
    ["ai.py", "Easy/Medium/Hard agents, evaluation function, negamax + alpha-beta, iterative deepening"],
    ["gui.py", "Tkinter board, input, highlighting, messages, reset"],
    ["main.py", "Mode/level launcher (HvH or HvC)"],
    ["experiments.py", "Win rates, strength tests, pruning, iterative deepening, weight sensitivity"],
])
P("The board is an immutable dataclass so every search node shares structure safely and move "
  "generation can be cached by board snapshot. All legal moves (pawn + wall) are generated "
  "on demand; the GUI and AI use the same legality checks, so the computer never proposes a "
  "move a human could not make.")

# ---------- 2. Implementation Challenges & Solutions ----------
H1("2. Implementation Challenges and Solutions")
H2("Wall legality and the path rule")
P("A wall is legal only if it does not overlap/cross another wall and if both players can still "
  "reach their goal row. The path check uses BFS over the 81 cells. To keep wall generation fast, "
  "the code first builds reach-sets from each pawn and from the goal row; a candidate wall is "
  "rejected only when it severs an edge that lies on a start-goal path, and even then a full "
  "BFS is run after adding the wall to confirm legality.")
H2("Jumping")
P("When pawns are adjacent, the normal step onto the opponent is blocked. The code first tries "
  "the straight jump behind the opponent; if a wall or board edge blocks it, it generates the "
  "two diagonal step-around moves, checking each connecting edge for walls.")
H2("Search performance")
P("Medium depth 3 initially took ~8 s. The main cost was wall-move generation at every node. "
  "The solution was to generate pawn moves first (cheap, and often enough to cause a cutoff), "
  "then generate wall moves only when needed, ordered by a tactical heuristic. Board and move "
  "caches plus precomputed adjacency keep the per-node cost low. Hard uses iterative deepening "
  "with a 2 s limit and a pre-check before each depth so it always returns before the deadline.")
H2("Time enforcement")
P("The Hard AI checks the deadline inside every search node and breaks out of iterative "
  "deepening as soon as a depth completes over the limit. The released code stops before 2.0 s.")

# ---------- 3. AI levels ----------
H1("3. AI Levels")
H2("Easy")
P("Greedy shortest-path play: among pawn moves it chooses one that minimises the player's own "
  "BFS distance to the goal (random tie-break). If no pawn move improves the distance it falls "
  "back to a random legal move. This is a useful baseline for strength experiments.")
H2("Medium")
P("Negamax with alpha-beta pruning at a fixed depth of at least 3 (default depth 3), using the "
  "hand-designed evaluation function. Move ordering by pawn-progress and wall proximity improves "
  "cutoffs.")
H2("Hard")
P("Negamax with alpha-beta, iterative deepening, move ordering, and a 2 s per-move limit. It "
  "always returns a legal move inside the limit. Root moves are ordered by a one-ply tactical "
  "score (own path improvement for pawn moves; opponent path increase plus a bonus for blocking "
  "the opponent's immediate forward step for walls) so strong replies are searched first.")

# ---------- 4. Evaluation function ----------
H1("4. Evaluation Function and Weights")
P("Score for `player` (higher is better):")
TABLE([
    ["Term", "Weight", "Meaning"],
    ["opp_path - self_path", "10.0", "BFS distance difference; primary objective"],
    ["self_walls - opp_walls", "1.0", "Remaining walls = future control"],
    ["pawn mobility difference", "0.5", "Trap/escape flexibility"],
    ["8 - self_path", "0.25", "Forward-momentum tie-break"],
])
P("Unreachable paths are penalised with 40. Path dominates because reaching the goal wins the "
  "game; walls are secondary; mobility and progress are small adjustments.")
H2("Weight sensitivity")
P("Position (ply 6, P0 to move): p0=(0,4), p1=(8,4), walls_left=(7,7), "
  "h_walls={(3,2),(0,3),(7,1)}, v_walls={(5,7),(5,1),(4,2)}.")
TABLE([
    ["Mobility weight", "Depth-3 decision"],
    ["0.0", "('move', 0, 5, '')"],
    ["5.0", "('wall', 7, 4, 'V')"],
])
P("Raising the mobility weight from 0.0 to 5.0 changes the AI's decision from advancing the "
  "pawn to placing a wall, showing that the mobility feature affects play.")

# ---------- 5. Experiments ----------
H1("5. Experiments and Strength Results")
P("All matches used 50 games with sides alternating. Each AI played both colours "
  "(25 games as Blue, 25 as Red). Four parallel workers were used.")
H2("5.1 Win rates (50 games per matchup)")
TABLE([
    ["Matchup", "Games", "Side A wins", "Side B wins", "Draws", "Rate (B)"],
    ["Easy vs Medium", "50", "Easy 0", "Medium 50", "0", "100%"],
    ["Easy vs Hard", "50", "Easy 0", "Hard 50", "0", "100%"],
    ["Medium vs Hard", "50", "Medium 25", "Hard 25", "0", "50%"],
])
P("Medium beats Easy in every game. Hard also beats Easy in every game. Medium and Hard are "
  "evenly matched (25-25), which is expected since both use depth-3 alpha-beta with the same "
  "evaluation; Hard's iterative deepening and move ordering help time management but do not yet "
  "create a large strength gap.")
IMG("win_rates.png", caption="Figure 1: Win counts per matchup (50 games, sides alternating).")

H2("5.2 Strength targets (50 games, sides alternating)")
TABLE([
    ["Matchup", "Games", "Hard wins", "Hard win rate", "Target", "Met?"],
    ["Hard vs Random", "50", "50", "100%", ">= 90%", "Yes"],
    ["Hard vs Greedy", "50", "50", "100%", ">= 70%", "Yes"],
])
P("Hard wins all 100 strength-test games (both Random and Greedy), comfortably exceeding both "
  "targets. Hard plays both colours in each matchup (25 games as Blue, 25 as Red).")
IMG("strength.png", caption="Figure 2: Hard win rate vs. target thresholds.")

H2("5.3 Pruning: alpha-beta vs plain minimax (depth 3, 20 positions)")
TABLE([
    ["Metric", "Value"],
    ["Positions tested", "20 (random game positions, plies 4-16)"],
    ["Search depth", "3"],
    ["Avg nodes, no alpha-beta", "901,970"],
    ["Avg nodes, alpha-beta", "15,138"],
    ["Avg saving", "98.16%"],
    ["Saving range", "96.96% - 99.04%"],
    ["Node reduction factor", "59.6x"],
])
P("Each position was generated by random play to plies 4-16. Plain minimax explores the full "
  "tree (no cutoffs); alpha-beta uses the same depth with move ordering. Alpha-beta reduces "
  "the search by roughly 59x on average.")
IMG("pruning.png", caption="Figure 3: Average nodes searched per move with and without alpha-beta.")

H2("5.4 Iterative deepening (Hard, 2 s per move, 10 games vs Greedy)")
TABLE([
    ["Metric", "Value"],
    ["Games", "10 (vs Greedy)"],
    ["Hard moves", "133"],
    ["Avg time per move", "2.00 s (max 2.15 s)"],
    ["Avg nodes per move", "11,650"],
    ["Nominal avg completed depth", "88.3 (max 5,814)"],
    ["Capped at 8 plies avg depth", "2.91"],
])
P("The nominal depth is inflated in endgames because terminal nodes truncate the search. "
  "The useful opening/mid-game depth is about 2-3 within the 2 s limit. The released code "
  "stops before the deadline.")
IMG("iterative_deepening.png", caption="Figure 4: Hard AI time and node usage within the 2 s limit.")

# ---------- 6. Assumptions ----------
H1("6. Assumptions")
for t in [
    "Human always plays Blue; the computer plays Red in Human vs Computer mode.",
    "The board is always 9x9 with 10 walls per player.",
    "The path rule is enforced by BFS; no wall may completely block either player.",
    "No network play, undo, or move history is provided.",
    "The Hard AI time limit is 2.0 s per move; it returns slightly before the deadline.",
    "Experiment games use deterministic seeds per game and alternate sides for fairness.",
    "Pruning positions were generated by random play and are non-terminal.",
]:
    story.append(Paragraph(t, bullet, bulletText="\u2022"))

# ---------- 7. References ----------
H1("7. References")
for t in [
    "Quoridor rules: 9x9 board, 10 walls per player, first to opposite base line.",
    "Russell, S. and Norvig, P., Artificial Intelligence: A Modern Approach — minimax and alpha-beta pruning.",
    "Knuth, D. E. and Moore, R. W., An Analysis of Alpha-Beta Pruning, Artificial Intelligence, 1975.",
    "Iterative deepening and move ordering as described in standard game-tree search texts.",
    "Python 3, Tkinter, Pillow, ReportLab.",
]:
    story.append(Paragraph(t, bullet, bulletText="\u2022"))

story.append(Spacer(1, 0.5*cm))
P("End of report.", styles["Italic"])

doc.build(story)
print("Wrote", OUT)
