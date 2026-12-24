"""How fast bot games use up the 126.2 bits of a deal (C2; fish_research.budget).

Four kinds of player with full memory (B0 has none to use): B0, careful players who ask at random
(docs/placebo.md §7), B1 and B2. For each game, the bits left after every event, for the table and
for one seat that also knows its hand. Bot games only, never a person's.

    uv run python scripts/budget.py --workers 10 --json ~/Downloads/budget.json

The same on every machine and for any ``--workers``. About 25 minutes on ten cores of an
M5 MacBook Pro.
"""

import argparse
import json
import os
from collections.abc import Callable, Sequence
from concurrent.futures import Executor, ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fish_agents.memory import FULL
from fish_research.budget import Moment, curve, taken
from fish_research.features import Table, synthetic_table
from fish_research.l1score import STAGES
from fish_research.selection import scored, stage_of
from fish_research.synthetic import Player, play, read_record
from fish_research.walk import random_askers
from fish_rules.cards import NUM_CARDS, SEATS
from fish_rules.events import AskEvent, CallEvent, Event

type Floats = NDArray[np.float64]

FIRST_SEEDS: Final = {"B0": 18_200_000_000, "random askers": 18_300_000_000,
                      "B1": 18_400_000_000, "B2": 18_500_000_000}  # fmt: skip
PLAYERS: Final = {"B0": Player("b0-v1"), "B1": Player("b1-v1", FULL), "B2": Player("b2-v1", FULL)}
STAGE_NAMES: Final = tuple(f"{high} to {low}" for low, high in STAGES)
KINDS: Final = ("card given", "card refused", "call", "choice")
SEED: Final = 20261225
RESAMPLES: Final = 10_000


@dataclass(frozen=True, slots=True)
class GameBudget:
    """One game. Tuples by stage run early, middle, late (docs/selection.md §6). The moments they
    cover leave out the deal and the end of the game; the events are all of them. Tuples by kind
    run as ``KINDS``."""

    events: int
    end: float
    """Bits left for the table when the game ended."""
    half: int | None
    """The first event after which the table had half the deal's bits left or fewer."""
    reached: tuple[tuple[int, float, int], ...]
    """Cards in play, the table's bits when that number was first reached, and the event."""
    moments: tuple[int, ...]
    table_bits: tuple[float, ...]
    seat_bits: tuple[float, ...]
    cards: tuple[int, ...]
    """Cards RQ1 scores the seat on."""
    took: tuple[float, ...]
    """Bits the events of each stage took from the table, by the stage they happened in."""
    times: tuple[int, ...]
    took_by_kind: tuple[float, ...]
    times_by_kind: tuple[int, ...]


def kind_of(event: Event) -> int:
    if isinstance(event, AskEvent):
        return 0 if event.success else 1
    return 2 if isinstance(event, CallEvent) else 3


def table_of(who: str, number: int) -> tuple[Table, tuple[tuple[tuple[int, ...], ...], ...]]:
    seed = FIRST_SEEDS[who] + number
    if who == "random askers":
        return random_askers(seed)
    return synthetic_table(read_record(play([PLAYERS[who]] * 6, seed)))


def first_reached(moments: Sequence[Moment]) -> tuple[tuple[int, float, int], ...]:
    out: list[tuple[int, float, int]] = []
    for m in moments:
        if not out or m.in_play < out[-1][0]:
            out.append((m.in_play, m.bits, m.seen))
    return tuple(out)


def measure(who: str, number: int) -> GameBudget:
    table, hands = table_of(who, number)
    seat = SEATS[number % len(SEATS)]
    everyone, mine = curve(table, hands), curve(table, hands, seat)
    n = len(STAGES)
    moments, cards, times = [0] * n, [0] * n, [0] * n
    table_bits, seat_bits, took = [0.0] * n, [0.0] * n, [0.0] * n
    for m, own in zip(everyone[1:-1], mine[1:-1], strict=True):
        s = stage_of(m.in_play)
        moments[s] += 1
        table_bits[s] += m.bits
        seat_bits[s] += own.bits
        cards[s] += len(scored(table, m.seen, seat, hands[m.seen][seat]))
    by_kind, times_by_kind = [0.0] * len(KINDS), [0] * len(KINDS)
    for before, shown, bits in zip(everyone, table.shown, taken(everyone), strict=False):
        s, k = stage_of(before.in_play), kind_of(shown.event)
        took[s] += bits
        times[s] += 1
        by_kind[k] += bits
        times_by_kind[k] += 1
    whole = everyone[0].bits
    return GameBudget(
        events=len(table.shown),
        end=everyone[-1].bits,
        half=next((m.seen for m in everyone if m.bits <= whole / 2), None),
        reached=first_reached(everyone),
        moments=tuple(moments),
        table_bits=tuple(table_bits),
        seat_bits=tuple(seat_bits),
        cards=tuple(cards),
        took=tuple(took),
        times=tuple(times),
        took_by_kind=tuple(by_kind),
        times_by_kind=tuple(times_by_kind),
    )


def ratio(top: Sequence[float], bottom: Sequence[float]) -> list[float] | None:
    """The ratio of totals over games and its 95% interval, resampling games; None if nothing is
    counted."""
    a, b = np.array(top, dtype=float), np.array(bottom, dtype=float)
    if not b.sum():
        return None
    picks = np.random.default_rng(SEED).integers(0, len(a), size=(RESAMPLES, len(a)))
    below = b[picks].sum(axis=1)
    drawn = a[picks].sum(axis=1)[below > 0] / below[below > 0]
    low, high = np.quantile(drawn, [0.025, 0.975])
    return [round(float(x), 4) for x in (a.sum() / b.sum(), low, high)]


def _mean(values: Sequence[float]) -> list[float] | None:
    return ratio(values, [1] * len(values)) if values else None


def summary(games: Sequence[GameBudget]) -> dict[str, object]:
    def staged(
        top: Callable[[GameBudget], Sequence[float]], bottom: Callable[[GameBudget], Sequence[int]]
    ) -> dict[str, list[float] | None]:
        return {
            name: ratio([top(g)[s] for g in games], [bottom(g)[s] for g in games])
            for s, name in enumerate(STAGE_NAMES)
        }

    lengths = [g.events for g in games]
    halves = [g.half for g in games if g.half is not None]
    found: dict[str, object] = {
        "games": len(games),
        "events a game": _mean(lengths),
        "bits left at the end": _mean([g.end for g in games]),
        "games that end with one deal left": sum(g.end == 0 for g in games),
        "games that lose half the bits": len(halves),
        "event by which half are gone, median": float(np.median(halves)) if halves else None,
        "share of the game by then, median": round(
            float(np.median([g.half / g.events for g in games if g.half is not None])), 3
        )
        if halves
        else None,
        "bits left for the table": staged(lambda g: g.table_bits, lambda g: g.moments),
        "bits left for a seat": staged(lambda g: g.seat_bits, lambda g: g.moments),
        "bits left for a seat, per scored card": staged(lambda g: g.seat_bits, lambda g: g.cards),
        "scored cards a moment": staged(lambda g: g.cards, lambda g: g.moments),
        "bits an event takes": staged(lambda g: g.took, lambda g: g.times),
    }
    found["bits by kind of event"] = {
        kind: {
            "a game": _mean([g.took_by_kind[k] for g in games]),
            "an event": ratio([g.took_by_kind[k] for g in games],
                              [g.times_by_kind[k] for g in games]),
        }
        for k, kind in enumerate(KINDS)
    }  # fmt: skip
    first: dict[str, object] = {}
    for in_play in range(NUM_CARDS, -1, -6):
        there = [bits for g in games for left, bits, _ in g.reached if left == in_play]
        if there:
            first[str(in_play)] = {"games": len(there), "bits": _mean(there)}
    found["when this many cards are first in play"] = first
    return found


def run(pool: Executor, who: str, number: int) -> list[GameBudget]:
    out: list[GameBudget] = []
    for n, game in enumerate(pool.map(partial(measure, who), range(number)), 1):
        out.append(game)
        if n % 20 == 0 or n == number:
            print(f"{who}: {n} of {number} games", flush=True)
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="How fast bot games use up a deal's bits.")
    parser.add_argument("--games", type=int, default=200)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    with ProcessPoolExecutor(args.workers) as pool:
        result = {who: summary(run(pool, who, args.games)) for who in FIRST_SEEDS}
    print(json.dumps(result, indent=1))
    if args.json:
        args.json.expanduser().write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
