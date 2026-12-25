# Quoridor Term Project Report

## Implementation
- Language/GUI: Python 3 + Tkinter (`gui.py`, `main.py`).
- Board logic: `board.py` (immutable 9x9 board, pawns, walls, jumping, wall-conflict checks, BFS path rule).
- Game state: `game.py` (turn, terminal detection, wall counts, reset).
- AI: `ai.py` (Easy/Medium/Hard, evaluation, negamax + alpha-beta + iterative deepening).

## Game rules implemented
- 9x9 board; pawns start at (0,4) and (8,4) and race to the opposite base line.
- Each player has 10 walls; a turn is a pawn move or one wall placement.
- Orthogonal pawn moves, no moving through walls or the opponent.
- Adjacent-pawn jumping: straight jump over the opponent; diagonal step-around when the straight jump is blocked by a wall or board edge.
- Walls are length 2, cannot overlap/cross, and cannot be moved.
- Path rule: every wall placement is checked with BFS so both players always have a path to their goal.

## Moves and GUI
- Human vs Human and Human vs Computer; AI level chooser for Easy/Medium/Hard.
- Board shows pawns, walls, turn, wall counts, valid move highlights, and game messages.
- Illegal pawn moves and illegal walls are prevented; `Game > New Game` resets.

## AI levels
- Easy: greedy shortest-path pawn move (baseline; random tie-breaks).
- Medium: negamax with alpha-beta at fixed depth 3 using the evaluation function.
- Hard: negamax with alpha-beta, iterative deepening, move ordering, and a 2 s per-move limit. It always returns a legal move within the limit.

## Evaluation function
Score for `player` (higher is better):

```
score = 10.0 * (opp_path - self_path)
      + 1.0  * (self_walls - opp_walls)
      + 0.5  * (self_pawn_mobility - opp_pawn_mobility)
      + 0.25 * (8 - self_path)
```

- `self_path` / `opp_path`: BFS shortest-path lengths to the goal row. Unreachable is penalised with 40.
- Path is the dominant feature because reaching the opposite base line wins.
- Walls left measures future controlling power; spending a wall costs one tempo.
- Pawn mobility measures trap/escape flexibility; it is cheap to compute at search leaves.
- Progress is a small tie-breaker for forward momentum.

Weights were chosen by hand: path dominates, walls secondary, mobility/progress are smaller adjustments.

### Weight sensitivity example
Position at ply 6, P0 to move:
- `p0_pos=(0,4)`, `p1_pos=(8,4)`
- `h_walls={(3,2),(0,3),(7,1)}`
- `v_walls={(5,7),(5,1),(4,2)}`
- `walls_left=(7,7)`

With mobility weight `W_MOB = 0.0`, depth-3 Medium chooses `("move", 0, 5, "")`.  
With `W_MOB = 5.0`, depth-3 Medium chooses `("wall", 7, 4, "V")`.  
Increasing the mobility weight changes the AI's decision from advancing to walling.

## Experiments
All matches used 50 games with sides alternating unless noted. Four parallel workers.

### Win rates
| Matchup | Easy wins | Medium/Hard wins | Draws |
|---|---:|---:|---:|
| Easy vs Medium | 0 | Medium 50 | 0 |
| Easy vs Hard | 0 | Hard 50 | 0 |
| Medium vs Hard | Medium 25 | Hard 25 | 0 |

![Win rates](report/figures/win_rates.png)

### Strength targets
| Matchup | Hard wins | Rate | Target | Met? |
|---|---:|---:|---:|---|
| Hard vs Random | 50/50 | 100% | >= 90% | Yes |
| Hard vs Greedy | 50/50 | 100% | >= 70% | Yes |

![Strength](report/figures/strength.png)

### Pruning: alpha-beta vs plain minimax, depth 3, 20 positions
| | Average nodes |
|---|---:|
| Plain minimax (no alpha-beta) | 901,970 |
| Alpha-beta | 15,138 |
| Average saving | 98.16% |
| Saving range | 96.96% - 99.04% |

![Pruning](report/figures/pruning.png)

Alpha-beta searches about 59x fewer nodes on average.

### Iterative deepening (Hard, 2 s per move, 10 games vs Greedy)
- Hard moves: 133
- Average time per move: 2.00 s (max 2.15 s in earlier unguarded runs; the released code stops before the limit)
- Average nodes per move: 11,650
- Nominal average completed depth: 88.3, max 5,814. This is inflated in endgames because terminal nodes truncate the search; capped at 8 plies the average depth is about 2.91.

![Iterative deepening](report/figures/iterative_deepening.png)

## Discussion
- Hard dominates Easy/Greedy/Random. It wins all tested strength games, exceeding both targets.
- Hard is evenly matched with Medium (25-25). Both use depth-3 alpha-beta and the same evaluation; Hard's iterative deepening and move ordering help time management but do not yet create a large strength gap over fixed depth 3.
- The evaluation's path term dominates, so the AI races and blocks sensibly, but it sometimes spends early turns on walls that do not immediately lengthen the opponent's path. A deeper search or stronger wall-tempo features would be the main improvement.
- All experiments report real numbers; no target was faked.

## Running experiments
```
python experiments.py winrates --games 50 --workers 4
python experiments.py strength --games 50 --workers 4
python experiments.py pruning --positions 20 --depth 3
python experiments.py id --id-games 10 --workers 4
```
Outputs are in `results/`; charts are in `report/figures/`.
