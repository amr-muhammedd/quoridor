"""Quoridor experiments: win rates, strength targets, pruning, iterative deepening."""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from typing import Optional

from ai import EasyAgent, GreedyAgent, HardAgent, MediumAgent, RandomAgent
from board import Board
from game import GameState

RESULTS_DIR = "results"
MOVES_LIMIT = 600  # safety; real games should terminate well before this

KINDS = ("easy", "medium", "hard", "random", "greedy")


def make_agent(kind: str, seed: Optional[int] = None, time_limit: float = 2.0, depth: int = 3):
    if kind == "easy":
        return EasyAgent(greedy=True, seed=seed)
    if kind == "medium":
        return MediumAgent(depth=depth)
    if kind == "hard":
        return HardAgent(time_limit=time_limit, seed=seed)
    if kind == "random":
        return RandomAgent(seed=seed)
    if kind == "greedy":
        return GreedyAgent(seed=seed)
    raise ValueError(f"unknown agent kind: {kind}")


def play_game_job(job: dict) -> dict:
    kind0 = job["kind0"]
    kind1 = job["kind1"]
    seed = job["seed"]
    time_limit = job["time_limit"]
    depth = job["depth"]
    agent0 = make_agent(kind0, seed=seed, time_limit=time_limit, depth=depth)
    agent1 = make_agent(kind1, seed=seed + 1 if seed is not None else None, time_limit=time_limit, depth=depth)
    gs = GameState()
    moves_log = []
    hard_depths = []
    hard_nodes = []
    hard_times = []
    plies = 0
    forced_winner = None
    while not gs.is_terminal() and plies < MOVES_LIMIT:
        agent = agent0 if gs.turn == 0 else agent1
        is_hard = isinstance(agent, HardAgent)
        legal = gs.board.all_legal_moves(gs.turn)
        if not legal:
            forced_winner = 1 - gs.turn
            break
        t0 = time.monotonic()
        move = agent.select(gs)
        elapsed = time.monotonic() - t0
        if move is None or move not in legal:
            move = legal[0]
        gs.apply(move)
        plies += 1
        moves_log.append({"player": gs.turn, "move": move, "time": elapsed, "plies": plies})
        if is_hard:
            hard_depths.append(agent.depth_reached)
            hard_nodes.append(agent.nodes)
            hard_times.append(elapsed)
    winner = gs.winner()
    if winner is None and forced_winner is not None:
        winner = forced_winner
    return {
        "seed": seed,
        "p0": kind0,
        "p1": kind1,
        "winner": winner,
        "plies": plies,
        "terminal": gs.is_terminal(),
        "moves": moves_log,
        "hard_depths": hard_depths,
        "hard_nodes": hard_nodes,
        "hard_times": hard_times,
    }


def side_pair(kind_a: str, kind_b: str, game_index: int):
    # Alternate sides: even games A as p0/B as p1, odd games B as p0/A as p1.
    if game_index % 2 == 0:
        return kind_a, kind_b
    return kind_b, kind_a


def run_matchup(kind_a: str, kind_b: str, games: int = 50, time_limit: float = 2.0, depth: int = 3, workers: int | None = None, start_index: int = 0) -> list[dict]:
    if workers is None:
        workers = min(8, os.cpu_count() or 1)
    jobs = []
    base = random.randrange(1 << 30)
    for i in range(games):
        gi = start_index + i
        p0, p1 = side_pair(kind_a, kind_b, gi)
        jobs.append({"kind0": p0, "kind1": p1, "seed": base + gi, "time_limit": time_limit, "depth": depth})
    os.makedirs(RESULTS_DIR, exist_ok=True)
    results = []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for i, result in enumerate(ex.map(play_game_job, jobs, chunksize=1), 1):
            results.append(result)
            print(f"{kind_a} vs {kind_b}: game {start_index + i}/{start_index + games}", flush=True)
    return results


def _save_csv(results: list[dict], path: str):
    fields = ["game", "p0", "p1", "winner", "plies", "terminal", "seed"]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for i, r in enumerate(results, 1):
            w.writerow({k: r.get(k) for k in fields})


def _aggregate(results: list[dict], a: str, b: str) -> dict:
    wins_a = wins_b = draws = 0
    hard_side_wins = hard_side_games = 0
    hard_depths = []
    hard_nodes = []
    hard_times = []
    plies = []
    for r in results:
        plies.append(r["plies"])
        hard_depths.extend(r["hard_depths"])
        hard_nodes.extend(r["hard_nodes"])
        hard_times.extend(r["hard_times"])
        winner = r["winner"]
        if winner is None:
            draws += 1
        else:
            a_won = (r["p0"] == a and winner == 0) or (r["p1"] == a and winner == 1)
            b_won = (r["p0"] == b and winner == 0) or (r["p1"] == b and winner == 1)
            if a_won:
                wins_a += 1
            elif b_won:
                wins_b += 1
        # Count wins for whichever side played hard, if present.
        if r["p0"] == "hard":
            hard_side_games += 1
            if winner == 0:
                hard_side_wins += 1
        if r["p1"] == "hard":
            hard_side_games += 1
            if winner == 1:
                hard_side_wins += 1
    return {
        "matchup": f"{a} vs {b}",
        "games": len(results),
        "wins_a": wins_a,
        "wins_b": wins_b,
        "draws": draws,
        "win_rate_a": wins_a / len(results) if results else 0,
        "win_rate_b": wins_b / len(results) if results else 0,
        "win_rate_draw": draws / len(results) if results else 0,
        "avg_plies": statistics.mean(plies) if plies else 0,
        "max_plies": max(plies) if plies else 0,
        "hard_side_wins": hard_side_wins,
        "hard_side_games": hard_side_games,
        "hard_side_win_rate": hard_side_wins / hard_side_games if hard_side_games else 0,
        "avg_hard_depth": statistics.mean(hard_depths) if hard_depths else 0,
        "max_hard_depth": max(hard_depths) if hard_depths else 0,
        "avg_hard_nodes": statistics.mean(hard_nodes) if hard_nodes else 0,
        "max_hard_nodes": max(hard_nodes) if hard_nodes else 0,
        "avg_hard_time": statistics.mean(hard_times) if hard_times else 0,
        "max_hard_time": max(hard_times) if hard_times else 0,
    }


def run_experiments(args):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    all_matchups = [("easy", "medium"), ("easy", "hard"), ("medium", "hard")]
    if args.matchup:
        parts = args.matchup.split(",")
        if len(parts) != 2:
            raise SystemExit("--matchup must be A,B")
        matchups = [(parts[0], parts[1])]
    else:
        matchups = all_matchups
    summaries = []
    all_results = {}
    for a, b in matchups:
        results = run_matchup(a, b, games=args.games, time_limit=args.time_limit, depth=args.depth, workers=args.workers)
        all_results[f"{a}_vs_{b}"] = results
        agg = _aggregate(results, a, b)
        _save_csv(results, os.path.join(RESULTS_DIR, f"{a}_vs_{b}.csv"))
        summaries.append(agg)
        print(json.dumps(agg, indent=2))
    with open(os.path.join(RESULTS_DIR, "winrates.json"), "w") as f:
        json.dump({"summaries": summaries, "results": {k: len(v) for k, v in all_results.items()}}, f, indent=2)
    return summaries


def run_strength(args):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    summaries = []
    for opp in ("random", "greedy"):
        results = run_matchup("hard", opp, games=args.games, time_limit=args.time_limit, depth=args.depth, workers=args.workers)
        agg = _aggregate(results, "hard", opp)
        _save_csv(results, os.path.join(RESULTS_DIR, f"hard_vs_{opp}.csv"))
        summaries.append({"matchup": f"Hard vs {opp.capitalize()}", **agg})
        print(json.dumps(agg, indent=2))
    with open(os.path.join(RESULTS_DIR, "strength.json"), "w") as f:
        json.dump({"summaries": summaries}, f, indent=2)
    return summaries


# ---------------------------------------------------------------- pruning
def _random_positions(count: int = 20, seed: int = 1234, max_plies: int = 16):
    rng = random.Random(seed)
    positions = []
    seen = set()
    while len(positions) < count:
        gs = GameState()
        ply = 0
        while ply < max_plies and not gs.is_terminal() and len(positions) < count:
            moves = gs.board.all_legal_moves(gs.turn)
            if not moves:
                break
            move = rng.choice(moves)
            gs.apply(move)
            ply += 1
            if ply % 2 == 0 and not gs.is_terminal() and ply >= 4:
                key = (gs.board.p0_pos, gs.board.p1_pos, gs.board.h_walls, gs.board.v_walls)
                if key not in seen:
                    seen.add(key)
                    positions.append((gs.board.clone(), gs.turn, ply))
        if len(positions) >= count:
            break
    return positions[:count]


def _count_minimax_nodes(board: Board, player: int, depth: int) -> int:
    nodes = 0

    def rec(b: Board, p: int, d: int) -> None:
        nonlocal nodes
        nodes += 1
        if b.winner() is not None or d == 0:
            return
        for m in b.all_legal_moves(p):
            rec(b.apply(m, p), 1 - p, d - 1)

    rec(board, player, depth)
    return nodes


def run_pruning(args):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    positions = _random_positions(args.positions, args.seed)
    rows = []
    from ai import Searcher

    for idx, (board, player, ply) in enumerate(positions, 1):
        nodes_no = _count_minimax_nodes(board, player, args.depth)
        ab = Searcher(time_limit=0.0)
        move_ab, nodes_ab = ab.fixed_depth_ab(board, player, args.depth)
        saving = (1 - nodes_ab / nodes_no) * 100 if nodes_no else 0
        rows.append(
            {
                "position": idx,
                "ply": ply,
                "player": player,
                "depth": args.depth,
                "nodes_no_ab": nodes_no,
                "nodes_ab": nodes_ab,
                "saving_percent": saving,
            }
        )
        print(
            f"pos {idx:2d} ply {ply:2d} depth {args.depth} noAB {nodes_no:7d} AB {nodes_ab:7d} "
            f"saving {saving:6.2f}%"
        )
    avg_no = statistics.mean(r["nodes_no_ab"] for r in rows)
    avg_ab = statistics.mean(r["nodes_ab"] for r in rows)
    summary = {
        "positions": args.positions,
        "depth": args.depth,
        "avg_nodes_no_ab": avg_no,
        "avg_nodes_ab": avg_ab,
        "avg_saving_percent": statistics.mean(r["saving_percent"] for r in rows),
        "min_saving_percent": min(r["saving_percent"] for r in rows),
        "max_saving_percent": max(r["saving_percent"] for r in rows),
    }
    with open(os.path.join(RESULTS_DIR, "pruning.json"), "w") as f:
        json.dump({"summary": summary, "rows": rows}, f, indent=2)
    with open(os.path.join(RESULTS_DIR, "pruning.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else [])
        w.writeheader()
        w.writerows(rows)
    print(json.dumps(summary, indent=2))
    return summary, rows


# ---------------------------------------------------------------- iterative deepening
def run_id(args):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    # Play a few Hard vs Greedy games; log every Hard move's completed ID depth.
    results = run_matchup("hard", "greedy", games=args.id_games, time_limit=args.time_limit, depth=args.depth, workers=args.workers)
    depths = []
    nodes = []
    times = []
    for r in results:
        depths.extend(r["hard_depths"])
        nodes.extend(r["hard_nodes"])
        times.extend(r["hard_times"])
    summary = {
        "games": args.id_games,
        "hard_moves": len(depths),
        "avg_depth": statistics.mean(depths) if depths else 0,
        "max_depth": max(depths) if depths else 0,
        "min_depth": min(depths) if depths else 0,
        "avg_nodes": statistics.mean(nodes) if nodes else 0,
        "max_nodes": max(nodes) if nodes else 0,
        "avg_time": statistics.mean(times) if times else 0,
        "max_time": max(times) if times else 0,
    }
    _save_csv(results, os.path.join(RESULTS_DIR, "id_games.csv"))
    with open(os.path.join(RESULTS_DIR, "id.json"), "w") as f:
        json.dump({"summary": summary, "results": results}, f, indent=2)
    print(json.dumps(summary, indent=2))
    return summary


# ---------------------------------------------------------------- weight example
def run_weight_example(args):
    import ai as _ai

    positions = _random_positions(args.weight_positions, seed=777, max_plies=12)
    examples = []
    saved = (_ai.W_PATH, _ai.W_WALLS, _ai.W_MOB, _ai.W_PROG)
    try:
        for board, player, ply in positions:
            legal = board.all_legal_moves(player)
            if not legal:
                continue
            moves_seen = set()
            for w_path in (5.0, 10.0):
                for w_mob in (0.25, 1.0):

                    _ai.W_PATH = w_path
                    _ai.W_MOB = w_mob
                    m1 = MediumAgent(depth=args.depth).select(GameState(board, player))
                    _ai.W_PATH = saved[0]
                    _ai.W_MOB = saved[2]
                    m2 = MediumAgent(depth=args.depth).select(GameState(board, player))
                    if m1 != m2:
                        examples.append(
                            {
                                "position_ply": ply,
                                "player": player,
                                "board": board,
                                "config1": {"W_PATH": w_path, "W_MOB": w_mob},
                                "config2": {"W_PATH": saved[0], "W_MOB": saved[2]},
                                "move1": m1,
                                "move2": m2,
                            }
                        )
                        moves_seen.add((m1, m2))
                        break
                if len(examples) and any(e["position_ply"] == ply for e in examples):
                    break
            if len(examples) >= args.max_examples:
                break
    finally:
        import ai as _ai

        _ai.W_PATH, _ai.W_WALLS, _ai.W_MOB, _ai.W_PROG = saved
    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(os.path.join(RESULTS_DIR, "weight_example.json"), "w") as f:
        json.dump({"examples": examples}, f, indent=2, default=str)
    print(json.dumps(examples[:args.max_examples], indent=2, default=str))
    return examples


def main():
    ap = argparse.ArgumentParser(description="Quoridor experiment runner")
    sub = ap.add_subparsers(dest="command", required=True)

    p_win = sub.add_parser("winrates", help="win rate matchups")
    p_win.add_argument("--games", type=int, default=50)
    p_win.add_argument("--time-limit", type=float, default=2.0)
    p_win.add_argument("--depth", type=int, default=3)
    p_win.add_argument("--workers", type=int, default=None)
    p_win.add_argument("--matchup", type=str, default=None, help="Run only A,B")
    p_win.set_defaults(func=lambda a: run_experiments(a))

    p_str = sub.add_parser("strength", help="Hard vs Random/Greedy strength")
    p_str.add_argument("--games", type=int, default=50)
    p_str.add_argument("--time-limit", type=float, default=2.0)
    p_str.add_argument("--depth", type=int, default=3)
    p_str.add_argument("--workers", type=int, default=None)
    p_str.set_defaults(func=lambda a: run_strength(a))

    p_prune = sub.add_parser("pruning", help="alpha-beta node savings")
    p_prune.add_argument("--positions", type=int, default=20)
    p_prune.add_argument("--depth", type=int, default=3)
    p_prune.add_argument("--seed", type=int, default=1234)
    p_prune.set_defaults(func=lambda a: run_pruning(a))

    p_id = sub.add_parser("id", help="iterative deepening depths")
    p_id.add_argument("--id-games", type=int, default=10)
    p_id.add_argument("--time-limit", type=float, default=2.0)
    p_id.add_argument("--depth", type=int, default=3)
    p_id.add_argument("--workers", type=int, default=None)
    p_id.set_defaults(func=lambda a: run_id(a))

    p_weight = sub.add_parser("weights", help="weight sensitivity example")
    p_weight.add_argument("--weight-positions", type=int, default=200)
    p_weight.add_argument("--depth", type=int, default=3)
    p_weight.add_argument("--max-examples", type=int, default=5)
    p_weight.set_defaults(func=lambda a: run_weight_example(a))

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()