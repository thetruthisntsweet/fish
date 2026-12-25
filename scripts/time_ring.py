"""Time the polynomial count against B2's and the November prototype (A4; fish_research.ring).

The positions of ``scripts/time_layer2.py``: ``--games`` random games fixed by their seeds, for
every seat's view and the public view, with full memory and with the last 8 events. At each it
times ``fish_research.ring.coefficients``, ``fish_agents.layer2.count`` and the prototype's
``marginals``, in milliseconds on one core, and checks that all three give the same total and that
the first two give the same count for every card with every seat. ``at the deal`` is each game's
first position.

Run alone on an idle machine: ``uv run python scripts/time_ring.py --json ring-times.json``.
"""

import argparse
import json
import platform
import statistics
import sys
import time
from pathlib import Path

from time_layer2 import prototype

from fish_agents.layer2 import count
from fish_research.ring import coefficients
from fish_rules.cards import SEATS
from fish_rules.deduce.games import knowledge
from fish_rules.playout import random_game
from fish_rules.state import new_game

WHAT = ("ring", "count", "prototype")
"""What is timed, in order."""


def measure(games: int, every: int) -> dict[tuple[str, str, str], list[float]]:
    """Milliseconds for each (view, memory, what), at every ``every``-th decision point."""
    old = prototype()
    times: dict[tuple[str, str, str], list[float]] = {}
    for g in range(games):
        actions = random_game(1000 + g, 2000 + g)
        for memory, remembered in (("full", None), ("last-8", 8)):
            for seat in (None, *SEATS):
                view = "public" if seat is None else "seat"
                points = knowledge(new_game(1000 + g), actions, seat, remembered=remembered)
                for i, deduction in enumerate(points):
                    if i % every:
                        continue
                    c = deduction.constraints
                    marks = [time.perf_counter()]
                    ring = coefficients(c)
                    marks.append(time.perf_counter())
                    layer2 = count(c)
                    marks.append(time.perf_counter())
                    total, _ = old(c)
                    marks.append(time.perf_counter())
                    if (
                        ring is None
                        or not ring.total == layer2.total == total
                        or ring.anchor != layer2.anchor
                    ):
                        raise AssertionError(f"the counts differ: game {g}, {view}, point {i}")
                    for what, a, b in zip(WHAT, marks, marks[1:], strict=False):
                        times.setdefault((view, memory, what), []).append((b - a) * 1_000)
                        if i == 0:
                            at_deal = f"{what}, at the deal"
                            times.setdefault((view, memory, at_deal), []).append((b - a) * 1_000)
        print(f"{g + 1} of {games} games", file=sys.stderr, flush=True)
    return times


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Time the polynomial count against B2's.")
    parser.add_argument("--games", type=int, default=10)
    parser.add_argument("--every", type=int, default=1, help="time every n-th decision point")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    if min(args.games, args.every) < 1:
        parser.error("--games and --every must be at least 1")
    rows: list[dict[str, object]] = []
    print("| View | Memory | What | Points | Median ms | Mean ms | 99% | Most |")
    print("|---" * 8 + "|")
    for (view, memory, what), ms in measure(args.games, args.every).items():
        ms.sort()
        row = {
            "view": view,
            "memory": memory,
            "what": what,
            "points": len(ms),
            "median_ms": statistics.median(ms),
            "mean_ms": statistics.fmean(ms),
            "p99_ms": ms[min(len(ms) - 1, int(len(ms) * 0.99))],
            "max_ms": ms[-1],
        }
        rows.append(row)
        print(f"| {view} | {memory} | {what} | {len(ms):,} | {row['median_ms']:.2f} "
              f"| {row['mean_ms']:.2f} | {row['p99_ms']:.1f} | {row['max_ms']:.1f} |")  # fmt: skip
    if args.json:
        out = {
            "machine": platform.platform(),
            "python": platform.python_version(),
            "every": args.every,
            "rows": rows,
        }
        args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
