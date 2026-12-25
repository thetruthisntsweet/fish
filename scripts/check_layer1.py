"""Check Layer 1 against the same facts solved without a flow (A4; fish_research.ring).

Layer 1 decides which seats may hold each card by a maximum flow; ``fish_research.ring.possible``
does it by Layer 2's method with true and false for the numbers. In every game, at the deal and
after every event, for each of the six seats and the public view, with full memory, the last 8
events and none, the two must name the same seats for every card. Four kinds of game: six random
players (``fish_rules.playout``), six B0s, six B1s and six B2s, the last two with full memory. Bot
games only, never a person's.

    uv run python scripts/check_layer1.py --workers 10 --json layer1-check.json

Stops at the first difference with its game, and exits 1. The counts are the same on every machine
and for any ``--workers``; the times are not.
"""

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from fish_agents.memory import FULL
from fish_research.ring import possible
from fish_research.synthetic import Player, play, read_record
from fish_rules.cards import SEATS
from fish_rules.deduce.games import knowledge
from fish_rules.deduce.solve import solve
from fish_rules.events import Action
from fish_rules.playout import random_game
from fish_rules.state import new_game

FIRST_SEEDS: Final = {"random": 18_600_000_000, "B0": 18_700_000_000,
                      "B1": 18_800_000_000, "B2": 18_900_000_000}  # fmt: skip
PLAYERS: Final = {"B0": Player("b0-v1"), "B1": Player("b1-v1", FULL), "B2": Player("b2-v1", FULL)}
MEMORIES: Final = {"full": None, "last-8": 8, "none": 0}


@dataclass(frozen=True, slots=True)
class Row:
    """One game under one memory, for the six seats or the public view."""

    who: str
    view: str
    memory: str
    points: int
    open_cards: int
    """Cards with more than one possible holder, over the points."""
    ruled_out: int
    """Seats a card's own facts allow but no fitting deal puts it with, over the points: what the
    solving adds to the reading."""
    ring_s: float
    flow_s: float
    most_ms: float


def actions_of(who: str, seed: int) -> tuple[Action, ...]:
    if who == "random":
        return tuple(random_game(seed, seed + 1))
    return read_record(play([PLAYERS[who]] * len(SEATS), seed)).actions


def check(who: str, number: int) -> list[Row]:
    """Every view of one game; ``AssertionError`` at the first difference."""
    seed = FIRST_SEEDS[who] + number
    actions = actions_of(who, seed)
    rows: list[Row] = []
    for memory, remembered in MEMORIES.items():
        for view, seats in (("a seat's", SEATS), ("public", (None,))):
            points = open_cards = ruled_out = 0
            ring_s = flow_s = most = 0.0
            for seat in seats:
                for i, d in enumerate(knowledge(new_game(seed), actions, seat,
                                                remembered=remembered)):  # fmt: skip
                    c = d.constraints
                    a = time.perf_counter()
                    mine = possible(c)
                    b = time.perf_counter()
                    solve(c)
                    flow_s += time.perf_counter() - b
                    ring_s += b - a
                    most = max(most, b - a)
                    if mine != d.anchor:
                        raise AssertionError(f"{who} game {seed}, seat {seat}, {memory}, point {i}")
                    points += 1
                    open_cards += sum(m.bit_count() > 1 for m in d.anchor)
                    ruled_out += sum(
                        (allowed & ~m).bit_count()
                        for allowed, m in zip(c.allowed, d.anchor, strict=True)
                    )
            rows.append(Row(who, view, memory, points, open_cards, ruled_out,
                            ring_s, flow_s, most * 1_000))  # fmt: skip
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check Layer 1 without a flow.")
    parser.add_argument("--games", type=int, default=40, help="games of each kind")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    if min(args.games, args.workers) < 1:
        parser.error("--games and --workers must be at least 1")
    jobs = [(who, n) for n in range(args.games) for who in FIRST_SEEDS]
    rows: list[Row] = []
    with ProcessPoolExecutor(args.workers) as pool:
        try:
            for done, got in enumerate(pool.map(check, *zip(*jobs, strict=True)), 1):
                rows += got
                if done % 10 == 0:
                    print(f"{done} of {len(jobs)} games", file=sys.stderr, flush=True)
        except AssertionError as error:
            pool.shutdown(cancel_futures=True)
            print(f"they differ: {error}")
            return 1
    out: list[dict[str, object]] = []
    print("| Games | View | Memory | Points | Open cards a point | Ruled out a point "
          "| Ring, mean ms | most | Flow, mean ms |")  # fmt: skip
    print("|---" * 9 + "|")
    for who in FIRST_SEEDS:
        for view in ("a seat's", "public"):
            for memory in MEMORIES:
                part = [r for r in rows if (r.who, r.view, r.memory) == (who, view, memory)]
                n = sum(r.points for r in part)
                row = {
                    "games": who,
                    "view": view,
                    "memory": memory,
                    "points": n,
                    "open_cards": sum(r.open_cards for r in part),
                    "ruled_out": sum(r.ruled_out for r in part),
                    "ring_mean_ms": sum(r.ring_s for r in part) / n * 1_000,
                    "ring_most_ms": max(r.most_ms for r in part),
                    "flow_mean_ms": sum(r.flow_s for r in part) / n * 1_000,
                }
                out.append(row)
                print(f"| {who} | {view} | {memory} | {n:,} "
                      f"| {sum(r.open_cards for r in part) / n:.1f} "
                      f"| {sum(r.ruled_out for r in part) / n:.2f} | {row['ring_mean_ms']:.2f} "
                      f"| {row['ring_most_ms']:.0f} | {row['flow_mean_ms']:.2f} |")  # fmt: skip
    points = sum(r.points for r in rows)
    print(f"\n{len(jobs)} games, {points:,} points: the same seats for every card at every one.")
    if args.json:
        result = {"games_of_each": args.games, "points": points, "differences": 0, "rows": out}
        args.json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
