"""Measure how often six B1s finish at each memory setting, and how they stall (DY1; docs/dy1.md).

Plays ``--games`` games of six B1s at each memory setting (no memory, last-k for each k in
``--k``, full memory) from seeds ``--first-seed`` on, and describes each with
``fish_research.dy1.course``: whether it finished, how many asks it took, how many were made
while the position was locked (every open set held by one team, split between teammates, so
every ask fails), how often it entered the lock, its calls, and how its open sets ended. Games
are spread over ``--workers`` processes; the results do not depend on how many. A line goes to
stderr at every tenth of each setting's games.

Run: ``uv run python scripts/dy1.py`` for the plan's run (500 games at each of 12 settings),
with ``--json out.json`` to also write every game's course.
"""

import argparse
import json
import os
import sys
from collections.abc import Callable, Iterable, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from functools import partial
from pathlib import Path

from fish_agents.memory import FULL, NONE, MemorySetting
from fish_research.dy1 import Course, Summary, play_course, summarize

FIRST_SEED = 7_000_000
KS = (1, 2, 3, 4, 6, 8, 12, 16, 24, 32)


def _progress[T](name: str, results: Iterable[T], games: int) -> list[T]:
    """Collect ``results``, printing a line to stderr at every tenth of the games."""
    out: list[T] = []
    step = max(1, games // 10)
    for result in results:
        out.append(result)
        if len(out) % step == 0 or len(out) == games:
            print(f"{name}: {len(out):,} of {games:,} games", file=sys.stderr, flush=True)
    return out


def _map[T](f: Callable[[int], T], seeds: range, workers: int) -> Iterator[T]:
    if workers == 1:
        yield from map(f, seeds)
    else:
        with ProcessPoolExecutor(workers) as pool:
            yield from pool.map(f, seeds, chunksize=2)


def run(memory: MemorySetting, games: int, first: int, workers: int) -> list[Course]:
    seeds = range(first, first + games)
    return _progress(str(memory), _map(partial(play_course, memory), seeds, workers), games)


def table(rows: Sequence[tuple[str, Summary]]) -> list[str]:
    lines = [
        "| B1 memory | Finished | 95% interval | Mean asks | Ever locked | Unfinished: locked "
        "/ churning | Asks made locked | Calls made locked / not | Open sets at the end of "
        "unfinished games: team-split / across / whole |",
        "|---" * 9 + "|",
    ]
    for name, s in rows:
        share = s.asks_locked / (s.asks_locked + s.asks_unlocked)
        ends = s.end_states
        lines.append(
            f"| {name} | {s.finished} of {s.games} | {s.interval[0]:.2f} to {s.interval[1]:.2f} "
            f"| {s.mean_asks:.0f} | {s.ever_locked} | {s.unfinished_locked} / "
            f"{s.unfinished_churning} | {share:.3f} | {s.calls_locked} / {s.calls_unlocked} | "
            f"{ends['team-split']} / {ends['across']} / {ends['whole']} |"
        )
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="How often six B1s finish, by memory.")
    parser.add_argument("--games", type=int, default=500)
    parser.add_argument("--k", type=int, nargs="*", default=list(KS))
    parser.add_argument("--no-none", action="store_true", help="skip the no-memory setting")
    parser.add_argument("--no-full", action="store_true", help="skip the full-memory setting")
    parser.add_argument("--first-seed", type=int, default=FIRST_SEED)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    settings: list[MemorySetting] = [] if args.no_none else [NONE]
    settings += [MemorySetting.last_k(k) for k in args.k]
    settings += [] if args.no_full else [FULL]
    rows: list[tuple[str, Summary]] = []
    courses: dict[str, list[Course]] = {}
    for memory in settings:
        games = run(memory, args.games, args.first_seed, args.workers)
        courses[str(memory)] = games
        rows.append((str(memory), summarize(games)))
    print("\n".join(table(rows)))
    if args.json:
        out = {
            "first_seed": args.first_seed,
            "summaries": {name: asdict(s) for name, s in rows},
            "courses": {name: [asdict(c) for c in games] for name, games in courses.items()},
        }
        args.json.write_text(json.dumps(out) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
