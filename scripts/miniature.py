"""Solve the miniatures (GT2; docs/miniature.md).

For each miniature, limit on asks and rule on who may call, the value to the team that moves first
when both teams agree their plans before play, with the bounds that prove it.

    uv run python scripts/miniature.py --workers 2 --json docs/miniature.json

About 4 minutes with two workers. Values are the same on every machine to within the gap shown.
"""

import argparse
import json
import multiprocessing as mp
from dataclasses import replace
from pathlib import Path
from typing import Final

from fish_research.mini import A, B, D, Mini
from fish_research.minitree import Calls, tree
from fish_research.teams import Solver

FIRST: Final = {"A": Mini(A, 1), "B": Mini(B, 1), "D": Mini(D, 1, before=(4, 4))}
GAMES: Final = (
    *(("A", limit, False) for limit in range(1, 9)),
    *(("B", limit, False) for limit in range(1, 11)),
    *(("B", limit, True) for limit in range(1, 8)),
    *(("D", limit, False) for limit in range(1, 7)),
)
"""With one set, as in A and D, a call before the run-out always loses, so it makes no difference
who may make one."""
HOPELESS: Final = (
    *(("B", limit, False) for limit in range(1, 6)),
    *(("B", limit, True) for limit in range(1, 4)),
)
"""Solved again with calls that disagree with the caller's own hand."""

type Row = dict[str, str | int | float | bool]


def solve(game: tuple[str, int, bool, bool]) -> Row:
    name, limit, anyone, hopeless = game
    m = replace(FIRST[name], limit=limit, anyone=anyone)
    several = Calls.ALL if hopeless else Calls.SENSIBLE
    built = tree(m, several if m.shape.sets > 1 else Calls.NONE)
    found = Solver(built).solve()
    return {
        "game": name,
        "limit": limit,
        "anyone": anyone,
        "hopeless": hopeless,
        "histories": len(built.nodes),
        "plans": sum(len(p) for p in found.plans),
        "low": round(found.low, 12) + 0.0,
        "high": round(found.high, 12) + 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Solve the miniatures.")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be at least 1")
    todo = [(*game, False) for game in GAMES] + [(*game, True) for game in HOPELESS]
    rows: list[Row] = []
    print("| Mini | Limit | Who calls | Hopeless calls | Histories | Plans found | Low | High |")
    print("|---" * 8 + "|")
    with mp.get_context("spawn").Pool(args.workers) as pool:
        for row in pool.imap(solve, todo):
            rows.append(row)
            who = "anyone" if row["anyone"] else "turn"
            print(
                f"| {row['game']} | {row['limit']} | {who} | {row['hopeless']} "
                f"| {row['histories']:,} | {row['plans']} "
                f"| {row['low']:.9f} | {row['high']:.9f} |",
                flush=True,
            )
    if args.json:
        args.json.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
