"""B3's whole-set chances, tried where the true ones are known (MMA7; docs/wholeset.md §4).

In games of six random players the true chance of a deal follows from the rules and what was
asked: each ask was one of so many legal ones. At positions of the placebo's validation games,
deals are drawn evenly and weighted by that. A perfect model of the single cards is then given to
each way of turning card chances into whole-set chances, and each is scored against the truth.

    uv run python scripts/whole_set.py --json whole-set.json

The same on every machine and for any ``--workers``. About two minutes on ten cores.
"""

import argparse
import json
import math
import os
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np

from fish_agents.layer2 import Deals
from fish_research.features import deduced, synthetic_table
from fish_research.synthetic import Player, play, read_record
from fish_research.wholeset import Law, card_chances, exact, fit, product
from fish_rules.cards import CARDS, NUM_SETS, SEATS, Hand, set_cards, set_of
from fish_rules.events import AskEvent, CallEvent, Event
from fish_rules.rng import SplitMix64

FIRST_SEED = 13_000_000_000
WAYS = ("B2", "fitted", "product", "product, rescaled")


def log_weight(deal: tuple[Hand, ...], events: list[Event]) -> tuple[float, list[int]]:
    """The log chance that six random players made these asks from ``deal``, and who holds each
    card now. What does not depend on the deal is left out."""
    where = [0] * len(CARDS)
    held = [[0] * NUM_SETS for _ in SEATS]
    for seat, hand in enumerate(deal):
        for card in hand:
            where[card] = seat
            held[seat][set_of(card)] += 1
    total = 0.0
    for event in events:
        if isinstance(event, AskEvent):
            total -= math.log(sum(6 - n for n in held[event.asker] if n))
            if event.success:
                s = set_of(event.card)
                held[event.asker][s] += 1
                held[event.target][s] -= 1
                where[event.card] = event.asker
        elif isinstance(event, CallEvent):
            for seat in SEATS:
                held[seat][event.set_id] = 0
    return total, where


def score(truth: Law, law: Law) -> float:
    return -sum(p * math.log2(law[h]) for h, p in truth.items())


def positions(draws: int, number: int) -> list[dict[str, float]]:
    """Every twelfth position of one game, for one seat and every set not wholly known to it."""
    game = read_record(play([Player("b0-v1")] * 6, FIRST_SEED + number))
    table, hands = synthetic_table(game)
    out: list[dict[str, float]] = []
    for seen in range(8, len(table.shown), 12):
        seat = (number + seen) % 6
        known = deduced(table, seen, seat, hands[seen][seat])
        c = known.constraints
        events = [s.event for s in table.shown[:seen]]
        sets = [
            s
            for s in range(NUM_SETS)
            if c.in_play[set_cards(s)[0]]
            and any(known.known(card) is None for card in set_cards(s))
        ]
        if not sets:
            continue
        deals, rng = Deals(c), SplitMix64(1_000 * number + seen)
        drawn = [log_weight(deals.draw(rng), events) for _ in range(draws)]
        logs = np.array([w for w, _ in drawn])
        weights = np.exp(logs - logs.max())
        weights /= weights.sum()
        for s in sets:
            truth: dict[tuple[int, ...], float] = defaultdict(float)
            for w, (_, where) in zip(weights, drawn, strict=True):
                truth[tuple(where[card] for card in set_cards(s))] += float(w)
            law = exact(c, s)
            chances = card_chances(truth)
            alone = product(chances, law)
            kept = math.fsum(alone.values())
            fitted = fit(law, chances)
            out.append(
                {
                    "B2": score(truth, law),
                    "fitted": score(truth, fitted.law),
                    "product": score(truth, alone),
                    "product, rescaled": score(truth, {h: p / kept for h, p in alone.items()}),
                    "lost": 1 - kept,
                    "agrees": fitted.agrees,
                }
            )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=60)
    parser.add_argument("--draws", type=int, default=4_000)
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    rows: list[dict[str, float]] = []
    with ProcessPoolExecutor(args.workers) as pool:
        for n, found in enumerate(pool.map(partial(positions, args.draws), range(args.games)), 1):
            rows += found
            if n % 10 == 0:
                print(f"{n} of {args.games} games, {len(rows)} sets", flush=True)
    mean = {way: math.fsum(r[way] for r in rows) / len(rows) for way in WAYS}
    result = {
        "games": args.games,
        "draws": args.draws,
        "sets": len(rows),
        "bits": {way: round(value, 4) for way, value in mean.items()},
        "worse than B2": {
            way: sum(r[way] > r["B2"] + 1e-6 for r in rows) for way in WAYS if way != "B2"
        },
        "product: mean chance on impossible combinations": round(
            math.fsum(r["lost"] for r in rows) / len(rows), 4
        ),
        "least agreement": min(r["agrees"] for r in rows),
    }
    print(json.dumps(result, indent=2))
    if args.json:
        args.json.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
