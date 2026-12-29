"""Measure how often six B1s finish at each memory setting, and how they stall (DY1; docs/dy1.md).

Plays ``--games`` games of six B1s at each memory setting (no memory, last-k for each k in
``--k``, full memory) from seeds ``--first-seed`` on, and describes each with
``fish_research.dy1.course``: whether it finished, how many asks it took, how many were made
while the position was locked (every open set held by one team, split between teammates, so
every ask fails), how often it entered the lock, its calls, and how its open sets ended. Games
are spread over ``--workers`` processes; the results do not depend on how many. A line goes to
stderr at every tenth of each setting's games.

A second table describes the lock as a chain (``fish_research.dy1``): the share of asks that
hit, what follows a missed ask, how many games locked and how many of those finished, against
how many the chain predicts. With ``--proofs N`` it also plays N games at each memory in
``--proof-k`` and full memory, and for every call B1 chose to make while the game was locked,
finds the fewest of the latest events from which the caller still proves the set.

Run: ``uv run python scripts/dy1.py --proofs 100`` for the plan's run (500 games at each of 12
settings, and the proofs), with ``--json out.json`` to also write every game's course.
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
from fish_research.dy1 import (
    Call,
    Course,
    LockStart,
    Summary,
    locked_proof_lengths,
    play_course,
    summarize,
)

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


def chain_table(rows: Sequence[tuple[str, Summary]]) -> list[str]:
    lines = [
        "| B1 memory | Asks that hit | After a miss: same card / its hits | Games that locked / "
        "finished | With both teams holding cards / finished | Predicted by the chain | "
        "Rate per locked set per ask |",
        "|---" * 7 + "|",
    ]
    for name, s in rows:
        after, same, same_hit = s.after_miss
        predicted = "-" if s.locked_predicted is None else f"{s.locked_predicted:.1f}"
        rate = "-" if s.rate is None else f"{s.rate:.2e}"
        lines.append(
            f"| {name} | {s.hits / s.asks:.3f} | {same / after:.3f} / "
            f"{(same_hit / same if same else 0):.3f} | {s.locked_games} / {s.locked_finished} | "
            f"{s.waiting_games} / {s.waiting_finished} | {predicted} | {rate} |"
        )
    return lines


def ages_table(rows: Sequence[tuple[str, Summary]]) -> list[str]:
    """Sets proved per ten thousand chances, by how long the game has been locked."""
    ages = rows[0][1].ages
    heads = ["At the lock", *(f"{a.after + 1} to {a.upto} asks" for a in ages[1:])]
    lines = ["| B1 memory | " + " | ".join(heads) + " |", "|---" * (len(heads) + 1) + "|"]
    for name, s in rows:
        rates = [f"{1e4 * a.proved / a.chances:,.1f}" if a.chances else "-" for a in s.ages]
        lines.append(f"| {name} | " + " | ".join(rates) + " |")
    return lines


def read_courses(path: Path) -> tuple[dict[str, list[Course]], dict[str, list[int]]]:
    """The games' courses and the proof lengths of a file this script wrote with ``--json``."""
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, list[Course]] = {}
    for name, games in data["courses"].items():
        out[name] = [
            Course(**game | {
                "calls": tuple(Call(**call) for call in game["calls"]),
                "end_states": tuple((s, v) for s, v in game["end_states"]),
                "lock": game["lock"] and LockStart(
                    game["lock"]["after_asks"],
                    tuple(game["lock"]["need"]),
                    tuple(game["lock"]["held"]),
                ),
                "after_miss": tuple(game["after_miss"]),
            })
            for game in games
        ]  # fmt: skip
    return out, data["proof_lengths"]


def proofs(ks: Sequence[int | None], games: int, first: int, workers: int) -> dict[str, list[int]]:
    """For each memory, the proof lengths of every call B1 chose to make while locked."""
    out: dict[str, list[int]] = {}
    for k in ks:
        memory = FULL if k is None else MemorySetting.last_k(k)
        found = _progress(
            f"proofs, {memory}",
            _map(partial(locked_proof_lengths, memory), range(first, first + games), workers),
            games,
        )
        out[str(memory)] = sorted(n for game in found for n in game if n is not None)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="How often six B1s finish, by memory.")
    parser.add_argument("--games", type=int, default=500)
    parser.add_argument("--k", type=int, nargs="*", default=list(KS))
    parser.add_argument("--no-none", action="store_true", help="skip the no-memory setting")
    parser.add_argument("--no-full", action="store_true", help="skip the full-memory setting")
    parser.add_argument("--first-seed", type=int, default=FIRST_SEED)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--proofs", type=int, default=0, help="games per setting for proofs")
    parser.add_argument("--proof-k", type=int, nargs="*", default=[8, 12, 16, 24])
    parser.add_argument("--json", type=Path)
    parser.add_argument(
        "--from",
        dest="saved",
        type=Path,
        help="summarize a file written with --json, without playing",
    )
    parser.add_argument("--summary", type=Path, help="write the summaries and proof lengths here")
    args = parser.parse_args(argv)
    rows: list[tuple[str, Summary]] = []
    courses: dict[str, list[Course]] = {}
    lengths: dict[str, list[int]] = {}
    settings: list[MemorySetting] = []
    if args.saved:
        courses, lengths = read_courses(args.saved)
        rows = [(name, summarize(games)) for name, games in courses.items()]
    elif args.games:
        settings = [] if args.no_none else [NONE]
        settings += [MemorySetting.last_k(k) for k in args.k]
        settings += [] if args.no_full else [FULL]
    for memory in settings:
        games = run(memory, args.games, args.first_seed, args.workers)
        courses[str(memory)] = games
        rows.append((str(memory), summarize(games)))
    if rows:
        print("\n".join(table(rows)))
        print()
        print("\n".join(chain_table(rows)))
        print()
        print("\n".join(ages_table(rows)))
    if args.proofs and not args.saved:
        lengths = proofs([*args.proof_k, None], args.proofs, args.first_seed, args.workers)
        print()
        print("| B1 memory | Calls made locked | Fewest latest events that prove it: median, max |")
        print("|---|---|---|")
        for name, found in lengths.items():
            summary = f"{found[len(found) // 2]}, {found[-1]}" if found else "-"
            print(f"| {name} | {len(found)} | {summary} |")
    if args.summary:
        kept = {
            "first_seed": min(c.seed for games in courses.values() for c in games),
            "games_per_setting": max(len(games) for games in courses.values()),
            "proof_games_per_setting": args.proofs,
            "summaries": {name: asdict(s) for name, s in rows},
            "proof_lengths": lengths,
        }
        args.summary.write_text(json.dumps(kept, indent=2) + "\n", encoding="utf-8")
    if args.json:
        out = {
            "first_seed": args.first_seed,
            "summaries": {name: asdict(s) for name, s in rows},
            "proof_lengths": lengths,
            "courses": {name: [asdict(c) for c in games] for name, games in courses.items()},
        }
        args.json.write_text(json.dumps(out) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
