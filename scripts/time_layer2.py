"""Time Layer 2's exact count against the November prototype (T5.3, D133; docs/b2.md).

Every decision point of ``--games`` random games fixed by their seeds (as many as the prototype's
``timing.py`` played, but other games), for every seat's view and the public view, with full
memory and with the last 8 events. For each it times Layer 1, ``fish_agents.layer2.count``, the
prototype's ``marginals``, building ``Deals`` and one draw from it, in milliseconds on one core,
and checks that the three counts agree. ``at the deal`` is each game's first position, the
costliest, reported beside the whole. The prototype is read from
``packages/fish-research/prototypes/b2_count``; nothing else imports it.

Run alone on an idle machine: ``uv run python scripts/time_layer2.py --json layer2-times.json``.
"""

import argparse
import importlib.util
import json
import platform
import statistics
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fish_agents.layer2 import Deals, count
from fish_rules.cards import SEATS
from fish_rules.deduce.games import knowledge
from fish_rules.deduce.solve import solve
from fish_rules.playout import random_game
from fish_rules.rng import SplitMix64
from fish_rules.state import new_game

PROTOTYPE = Path(__file__).parents[1] / "packages/fish-research/prototypes/b2_count/count.py"
WHAT = ("layer 1", "count", "prototype", "deals", "draw")
"""What is timed, in order."""


def prototype() -> Callable[[Any], tuple[int, object]]:
    spec = importlib.util.spec_from_file_location("b2_count_prototype", PROTOTYPE)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    marginals: Callable[[Any], tuple[int, object]] = module.marginals
    return marginals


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
                    solve(c)
                    marks.append(time.perf_counter())
                    mine = count(c)
                    marks.append(time.perf_counter())
                    total, _ = old(c)
                    marks.append(time.perf_counter())
                    deals = Deals(c)
                    marks.append(time.perf_counter())
                    deals.draw(SplitMix64(i))
                    marks.append(time.perf_counter())
                    if not mine.total == total == deals.total:
                        raise AssertionError(f"the counts differ: game {g}, {view}, point {i}")
                    for what, a, b in zip(WHAT, marks, marks[1:], strict=False):
                        times.setdefault((view, memory, what), []).append((b - a) * 1_000)
                        if i == 0:
                            at_deal = f"{what}, at the deal"
                            times.setdefault((view, memory, at_deal), []).append((b - a) * 1_000)
        print(f"{g + 1} of {games} games", file=sys.stderr, flush=True)
    return times


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Time Layer 2 against its prototype.")
    parser.add_argument("--games", type=int, default=10)
    parser.add_argument("--every", type=int, default=1, help="time every n-th decision point")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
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
        print(f"| {view} | {memory} | {what} | {len(ms)} | {row['median_ms']:.2f} "
              f"| {row['mean_ms']:.2f} | {row['p99_ms']:.1f} | {row['max_ms']:.1f} |")  # fmt: skip
    if args.json:
        out = {"machine": platform.platform(), "python": platform.python_version(), "rows": rows}
        args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
