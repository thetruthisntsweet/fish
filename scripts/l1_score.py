"""Score L1 against Layer 1's floor on bot games (L1 Belief Scaling Plan §3; docs/l1.md).

Plays ``--b0`` games of six B0s, ``--b1`` games of six B1s with full memory and ``--b1-none``
games of six B1s that remember nothing beyond their view, from seeds ``--first-seed`` on, and
scores every one with ``fish_research.l1score``: the floor's and L1's log loss in bits per card,
the paired gain with a 95% game-level bootstrap interval, the gain by stage, and how many
passes L1's scaling took. Games are spread over ``--workers`` processes; the results do not
depend on how many.

Run: ``uv run python scripts/l1_score.py`` for the plan's run (2,000, 500 and 500 games), with
``--json out.json`` to also write every number.
"""

import argparse
import json
import os
import sys
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from functools import partial
from pathlib import Path

from fish_agents.memory import FULL, NONE, MemorySetting
from fish_research.l1score import (
    STAGES,
    Bot,
    GameScore,
    Summary,
    play_and_score,
    quantile,
    summarize,
)

FIRST_SEED = 1_000_000


def run(bot: Bot, memory: MemorySetting, games: int, first: int, workers: int) -> Summary:
    seeds = range(first, first + games)
    if workers == 1:
        scores: list[GameScore] = [play_and_score(bot, memory, seed) for seed in seeds]
    else:
        with ProcessPoolExecutor(workers) as pool:
            scores = list(pool.map(partial(play_and_score, bot, memory), seeds, chunksize=4))
    return summarize(scores)


def table(rows: Sequence[tuple[str, Summary]]) -> list[str]:
    stage_names = [f"{high}-{low} in play" for low, high in STAGES]
    lines = [
        "| Games | Cards | Floor | L1 | Gain | 95% interval | "
        + " | ".join(f"Gain, {name}" for name in stage_names)
        + " | Passes: median, 99%, max |",
        "|---" * (7 + len(STAGES)) + "|",
    ]
    for name, s in rows:
        stages = " | ".join("-" if g is None else f"{g:.4f}" for g in s.stage_gain)
        passes = f"{quantile(s.passes, 0.5)}, {quantile(s.passes, 0.99)}, {quantile(s.passes, 1.0)}"
        lines.append(
            f"| {s.games:,} {name} | {s.cards:,} | {s.floor:.4f} | {s.l1:.4f} | {s.gain:.4f} | "
            f"{s.interval[0]:.4f} to {s.interval[1]:.4f} | {stages} | {passes} |"
        )
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score L1 against Layer 1's floor on bot games.")
    parser.add_argument("--b0", type=int, default=2_000)
    parser.add_argument("--b1", type=int, default=500)
    parser.add_argument("--b1-none", type=int, default=500)
    parser.add_argument("--first-seed", type=int, default=FIRST_SEED)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    runs: list[tuple[str, Bot, MemorySetting, int]] = [
        ("B0", "b0", FULL, args.b0),
        ("B1, full memory", "b1", FULL, args.b1),
        ("B1, no memory", "b1", NONE, args.b1_none),
    ]
    rows: list[tuple[str, Summary]] = []
    for name, bot, memory, games in runs:
        if games:
            rows.append((name, run(bot, memory, games, args.first_seed, args.workers)))
    print("\n".join(table(rows)))
    if args.json:
        out = {"first_seed": args.first_seed, "runs": {name: asdict(s) for name, s in rows}}
        args.json.write_text(json.dumps(out, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
