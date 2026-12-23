"""Score B2 beside the floor and L1 on bot games (T5.3; docs/b2.md; docs/l1.md §8).

Plays ``--b0`` games of six B0s, ``--b1`` of six B1s and ``--b2`` of six B2s, the last two with
full memory, and scores each with ``fish_research.b2score``: bits per card for the floor, L1 and
B2, what the hand sizes are worth (floor - L1) and what whole consistent deals add (L1 - B2),
with 95% game-level bootstrap intervals and by stage, and the share of B2's gain that is hand
sizes alone. The B0 and B1 games are the first of L1's scoring run (scripts/l1_score.py, the
same seeds). Results do not depend on ``--workers``.

Run: ``uv run python scripts/b2_score.py --json b2-score.json``.
"""

import argparse
import json
import os
import sys
import time
from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from functools import partial
from pathlib import Path

from fish_agents.memory import FULL
from fish_research.b2score import Bot, Losses, Summary, play_and_score, summarize
from fish_research.l1score import STAGES

FIRST_SEED = 1_000_000


def _games(bot: Bot, seeds: range, workers: int) -> Iterator[tuple[Losses, ...]]:
    play = partial(play_and_score, bot, FULL)
    if workers == 1:
        yield from map(play, seeds)
    else:
        with ProcessPoolExecutor(workers) as pool:
            yield from pool.map(play, seeds, chunksize=2)


def run(bot: Bot, games: int, first: int, workers: int) -> Summary:
    scores: list[tuple[Losses, ...]] = []
    started = time.perf_counter()
    for score in _games(bot, range(first, first + games), workers):
        scores.append(score)
        if len(scores) % max(1, games // 10) == 0:
            print(f"{bot}: {len(scores)} of {games} games, {time.perf_counter() - started:.0f} s",
                  file=sys.stderr, flush=True)  # fmt: skip
    return summarize(scores)


def table(rows: Sequence[tuple[str, Summary]]) -> list[str]:
    lines = [
        "| Games | Cards | Floor | L1 | B2 | Hand sizes (floor - L1) | Whole deals (L1 - B2) "
        "| Hand sizes' share of B2's gain |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, s in rows:
        cells = [
            f"{g.gain:.4f} ({g.interval[0]:.4f} to {g.interval[1]:.4f})"
            for g in (s.gains["hand sizes"], s.gains["whole deals"])
        ]
        share = "-"
        if s.hand_size_share is not None and s.share_interval is not None:
            low, high = s.share_interval
            share = f"{s.hand_size_share:.1%} ({low:.1%} to {high:.1%})"
        losses = " | ".join(f"{bits:.4f}" for bits in s.loss)
        lines.append(
            f"| {s.games} {name} | {s.cards:,} | {losses} | {' | '.join(cells)} | {share} |"
        )
    names = [f"{high}-{low}" for low, high in STAGES]
    lines += ["", "| Games | Gain | " + " | ".join(f"{n} in play" for n in names) + " |",
              "|---" * (2 + len(names)) + "|"]  # fmt: skip
    for name, s in rows:
        for gain in ("hand sizes", "whole deals"):
            stages = (("-" if g is None else f"{g:.4f}") for g in s.gains[gain].stages)
            lines.append(f"| {name} | {gain} | {' | '.join(stages)} |")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score B2 beside the floor and L1.")
    parser.add_argument("--b0", type=int, default=1_000)
    parser.add_argument("--b1", type=int, default=300)
    parser.add_argument("--b2", type=int, default=300)
    parser.add_argument("--first-seed", type=int, default=FIRST_SEED)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    bots: tuple[tuple[Bot, int], ...] = (("b0", args.b0), ("b1", args.b1), ("b2", args.b2))
    rows = [
        (bot.upper(), run(bot, games, args.first_seed, args.workers))
        for bot, games in bots
        if games
    ]
    if rows:
        print("\n".join(table(rows)))
    if args.json:
        out = {"first_seed": args.first_seed, "runs": {name: asdict(s) for name, s in rows}}
        args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
