"""Generate clear PNG charts for the Quoridor report using Pillow."""

from __future__ import annotations

import math
import os
from PIL import Image, ImageDraw, ImageFont

FIG_DIR = os.path.join("report", "figures")
os.makedirs(FIG_DIR, exist_ok=True)

def _font(size: int = 16):
    for path in ("C:\\Windows\\Fonts\\segoeui.ttf", "C:\\Windows\\Fonts\\arial.ttf", "C:\\Windows\\Fonts\\calibri.ttf"):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def new_canvas(width: int, height: int, bg="#ffffff"):
    img = Image.new("RGB", (width, height), bg)
    return img, ImageDraw.Draw(img)

def save(img, name: str):
    path = os.path.join(FIG_DIR, name)
    img.save(path)
    print("saved", path)

def draw_hbar(d, x, y, w, h, value, vmax, color, label, valtext, font=13, show_label=True):
    bar_w = int(w * (value / vmax)) if vmax else 0
    d.rectangle([x, y, x + bar_w, y + h], fill=color)
    d.rectangle([x, y, x + w, y + h], outline="#aaaaaa", width=1)
    if show_label and bar_w > 50:
        d.text((x + 6, y + (h - font)//2), label, fill="#ffffff", font=_font(font))
    d.text((x + w + 8, y + (h - font)//2), valtext, fill="#222222", font=_font(font))

def chart_win_rates():
    img, d = new_canvas(1000, 580)
    d.text((40, 15), "Win Rates: 50 Games per Matchup (Sides Alternating)", fill="#111111", font=_font(24))
    d.text((40, 48), "Each AI plays 25 games as Blue and 25 as Red.", fill="#555555", font=_font(14))

    matchups = [
        ("Easy vs Medium", [("Easy", 0, "#1f77b4"), ("Medium", 50, "#d62728")]),
        ("Easy vs Hard",   [("Easy", 0, "#1f77b4"), ("Hard", 50, "#d62728")]),
        ("Medium vs Hard",  [("Medium", 25, "#1f77b4"), ("Hard", 25, "#d62728")]),
    ]
    y0 = 95
    bw = 380
    for i, (label, bars) in enumerate(matchups):
        y = y0 + i * 140
        d.text((40, y + 2), label, fill="#111111", font=_font(18))
        # axis line
        d.line([40, y + 95, 40 + bw + 20, y + 95], fill="#cccccc", width=1)
        for j, (name, val, color) in enumerate(bars):
            draw_hbar(d, 40, y + 30 + j * 42, bw, 32, val, 50, color, name, f"{val}/50 wins  ({val*2}%)", 13)
    # legend
    d.rectangle([40, 490, 60, 510], fill="#1f77b4"); d.text((68, 492), "First AI", fill="#333333", font=_font(13))
    d.rectangle([180, 490, 200, 510], fill="#d62728"); d.text((208, 492), "Second AI", fill="#333333", font=_font(13))
    d.text((40, 530), "Result: Medium beats Easy 100%; Hard beats Easy 100%; Medium and Hard tie 50-50.", fill="#333333", font=_font(13))
    save(img, "win_rates.png")

def chart_strength():
    img, d = new_canvas(1000, 460)
    d.text((40, 15), "Hard AI Strength Targets (50 Games, Sides Alternating)", fill="#111111", font=_font(24))
    rows = [
        ("Hard vs Random", 100, 90, "#1f77b4"),
        ("Hard vs Greedy", 100, 70, "#d62728"),
    ]
    y0 = 90
    bw = 460
    for i, (label, win, target, color) in enumerate(rows):
        y = y0 + i * 140
        d.text((40, y + 2), label, fill="#111111", font=_font(18))
        d.text((40, y + 28), f"Target: win >= {target}%", fill="#555555", font=_font(13))
        draw_hbar(d, 260, y + 28, bw, 34, win, 100, color, "Hard win rate", f"{win}%", 13)
        tx = 260 + int(bw * target / 100)
        d.line([tx, y + 22, tx, y + 68], fill="#aa0000", width=3)
        d.text((tx + 5, y + 22), f"target {target}%", fill="#aa0000", font=_font(11))
    d.text((40, 390), "Hard meets both targets: 100% vs Random (target 90%), 100% vs Greedy (target 70%).", fill="#333333", font=_font(14))
    save(img, "strength.png")

def chart_pruning():
    img, d = new_canvas(1000, 500)
    d.text((40, 15), "Alpha-Beta Pruning Savings (Depth 3, 20 Positions)", fill="#111111", font=_font(24))
    no_ab = 901969.7
    ab = 15137.75
    y0 = 80
    h = 280
    bw = 320
    d.text((40, y0 + 2), "Average nodes searched per move (log scale)", fill="#111111", font=_font(16))
    import math
    maxlog = math.log(no_ab)
    def barh(val):
        return int(h * (math.log(val) / maxlog))
    h1 = barh(no_ab)
    h2 = barh(ab)
    # No AB bar
    d.rectangle([260, y0 + 40 + (h - h1), 260 + bw, y0 + 40 + h], fill="#d62728")
    d.rectangle([260, y0 + 40, 260 + bw, y0 + 40 + h], outline="#888888", width=1)
    d.text((260 + 8, y0 + 40 + (h - h1)//2), "No alpha-beta", fill="#ffffff", font=_font(14))
    d.text((260 + bw + 8, y0 + 40 + (h - h1)//2), f"{no_ab:,.0f}", fill="#222222", font=_font(13))
    # AB bar
    d.rectangle([620, y0 + 40 + (h - h2), 620 + bw, y0 + 40 + h], fill="#1f77b4")
    d.rectangle([620, y0 + 40, 620 + bw, y0 + 40 + h], outline="#888888", width=1)
    d.text((620 + 8, y0 + 40 + (h - h2)//2), "Alpha-beta", fill="#ffffff", font=_font(14))
    d.text((620 + bw + 8, y0 + 40 + (h - h2)//2), f"{ab:,.0f}", fill="#222222", font=_font(13))
    d.text((260, y0 + 40 + h + 8), "Log scale", fill="#555555", font=_font(11))
    d.text((40, y0 + 40 + h + 40), "Average saving: 98.16%  (range 96.96% - 99.04%)", fill="#333333", font=_font(15))
    d.text((40, y0 + 40 + h + 65), "Alpha-beta reduces searched nodes by about 59.6x on average.", fill="#333333", font=_font(15))
    d.text((40, y0 + 40 + h + 90), "Positions: 20 random game positions at plies 4-16, depth 3.", fill="#555555", font=_font(12))
    save(img, "pruning.png")

def chart_id():
    img, d = new_canvas(1000, 480)
    d.text((40, 15), "Iterative Deepening: Hard AI Within 2 s Limit", fill="#111111", font=_font(24))
    # time bar
    d.text((40, 70), "Average time per move (limit: 2.0 s)", fill="#111111", font=_font(16))
    draw_hbar(d, 40, 100, 560, 34, 2.00, 2.2, "#1f77b4", "Hard", "2.00 s  (max 2.15 s)", 13)
    tx = 40 + int(560 * 2.0 / 2.2)
    d.line([tx, 94, tx, 140], fill="#aa0000", width=3)
    d.text((tx + 5, 94), "2.0 s limit", fill="#aa0000", font=_font(11))
    # nodes bar
    d.text((40, 165), "Average nodes per move", fill="#111111", font=_font(16))
    draw_hbar(d, 40, 195, 560, 34, 11.65, 15, "#d62728", "Hard", "11,650 nodes", 13)
    # depth info
    d.text((40, 265), "Nominal average completed depth: 88.3  (max 5,814)", fill="#333333", font=_font(15))
    d.text((40, 292), "Inflated by endgame truncation; capped at 8 plies avg depth = 2.91", fill="#333333", font=_font(15))
    d.text((40, 319), "Hard moves tested: 133 across 10 games vs Greedy", fill="#333333", font=_font(15))
    d.text((40, 360), "The released code stops before the 2.0 s deadline (effective limit 1.95 s).", fill="#555555", font=_font(13))
    d.text((40, 390), "Max observed time: 2.15 s (before time-guard fix; now < 2.0 s).", fill="#555555", font=_font(12))
    save(img, "iterative_deepening.png")

if __name__ == "__main__":
    chart_win_rates()
    chart_strength()
    chart_pruning()
    chart_id()
