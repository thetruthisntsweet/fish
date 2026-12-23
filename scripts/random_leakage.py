"""How much a player who asks at random "leaks" through a game (MMA2; docs/leakage.md §6).

Plays bot games and scores ``fish_research.leakage.POLICIES`` at their asks, each against the
hands the public view allows: what a player asking at random, or leaning to the sets they hold
most of, would score with the asker's true hand at that very decision. Six B0s, six full-memory
B1s, six full-memory B2s, and tables drawn as the synthetic set's (docs/synthetic.md §2), from
seeds none of its parts use. Unfinished games are left out, as RQ2 leaves them out.

Prints bits per ask with 95% intervals that resample whole games, and by stage. The numbers are
the same on every machine for any ``--workers``.

Run: ``uv run python scripts/random_leakage.py --json random-leakage.json``.
"""

import argparse
import json
import os
import sys
import time
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np

from fish_agents.memory import FULL
from fish_research.l1score import STAGES
from fish_research.leakage import POLICIES, AskScores, actions_of, score_game
from fish_research.mix import PARTS
from fish_research.synthetic import Player, play

TABLES = {
    "B0": lambda _: (Player("b0-v1"),) * 6,
    "B1": lambda _: (Player("b1-v1", FULL),) * 6,
    "B2": lambda _: (Player("b2-v1", FULL),) * 6,
    "mixed": PARTS[1].players,
}
FIRST_SEED = {"B0": 2_000_000, "B1": 2_100_000, "B2": 2_200_000, "mixed": 11_500_000_000}
RESAMPLES = 10_000
BOOTSTRAP_SEED = 20261223


def one(table: str, every: int, draws: int, number: int) -> tuple[AskScores, ...] | None:
    """The scores of one table's ``number``-th game, or None if it did not finish."""
    seed = FIRST_SEED[table] + number
    record = play(TABLES[table](seed), seed)
    if record["outcome"] != "finished":
        return None
    return score_game(seed, actions_of(record), every, draws)


def summarize(games: Sequence[tuple[AskScores, ...]]) -> dict[str, object]:
    """Bits over asks, pooled over games, with intervals over games, and by stage."""
    asks = np.array([sum(stage.asks for stage in game) for game in games], dtype=float)
    picks = np.random.default_rng(BOOTSTRAP_SEED).integers(
        0, len(games), size=(RESAMPLES, len(games))
    )
    policies: dict[str, object] = {}

    def interval(bits: np.ndarray[tuple[int], np.dtype[np.float64]]) -> list[float]:
        drawn = bits[picks].sum(axis=1) / asks[picks].sum(axis=1)
        return [float(x) for x in np.quantile(drawn, [0.025, 0.975])]

    each = {
        name: np.array([sum(stage.bits[name] for stage in game) for game in games])
        for name in POLICIES
    }
    for name in POLICIES:
        bits, over = each[name], each[name] - each["random"]
        stages = [
            (sum(g[i].bits[name] for g in games), sum(g[i].asks for g in games))
            for i in range(len(STAGES))
        ]
        policies[name] = {
            "bits": float(bits.sum() / asks.sum()),
            "interval": interval(bits),
            "over_random": float(over.sum() / asks.sum()),
            "over_random_interval": interval(over),
            "stages": [b / n if n else None for b, n in stages],
        }
    return {"games": len(games), "asks": int(asks.sum()), "policies": policies}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score random asking through whole games.")
    parser.add_argument("--games", type=int, default=100, help="games of each table")
    parser.add_argument("--every", type=int, default=10, help="score every n-th ask")
    parser.add_argument("--draws", type=int, default=1_000)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    results: dict[str, dict[str, object]] = {}
    started = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        for table in TABLES:
            job = partial(one, table, args.every, args.draws)
            games: list[tuple[AskScores, ...]] = []
            unfinished = 0
            for done, scores in enumerate(pool.map(job, range(args.games)), start=1):
                if scores is None:
                    unfinished += 1
                else:
                    games.append(scores)
                if done % 10 == 0 or done == args.games:
                    minutes = (time.monotonic() - started) / 60
                    print(f"{table}: {done} of {args.games} games, {minutes:.0f} min",
                          file=sys.stderr, flush=True)  # fmt: skip
            results[table] = {**summarize(games), "unfinished": unfinished}
    stages = " | ".join(f"{high} to {low} cards" for low, high in STAGES)
    print(
        f"| Games | Asks scored | Asker | Bits per ask | 95% interval "
        f"| Over random | 95% interval | {stages} |"
    )
    print("|---" * (7 + len(STAGES)) + "|")
    for table, result in results.items():
        policies = result["policies"]
        assert isinstance(policies, dict)
        for name, row in policies.items():
            by_stage = " | ".join("-" if x is None else f"{x:.3f}" for x in row["stages"])
            (low, high), more = row["interval"], row["over_random_interval"]
            print(f"| {result['games']} {table} | {result['asks']:,} | {name} "
                  f"| {row['bits']:.4f} | {low:.4f} to {high:.4f} "
                  f"| {row['over_random']:+.4f} | {more[0]:+.4f} to {more[1]:+.4f} "
                  f"| {by_stage} |")  # fmt: skip
    if args.json:
        out = {"games": args.games, "every": args.every, "draws": args.draws, "tables": results}
        args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
