"""What a perfect model of random play gains over B2 (MMA4; docs/placebo.md §3).

The placebo's validation games, six B0s each: at every sixth event of each game, for one seat, how
much the perfect belief gains over B2, per card RQ1 scores (docs/features.md §6). It is found two
ways: on average over the deals the perfect belief allows, which is precise, and on the cards really
held, which checks it.

    uv run python scripts/placebo.py --json placebo.json

The same on every machine and for any ``--workers``. About five minutes on ten cores.
"""

import argparse
import json
import os
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import numpy as np

from fish_research.features import synthetic_table
from fish_research.randomplay import believe, gain, gain_on, unbiased
from fish_research.selection import scored
from fish_research.synthetic import Player, play, read_record
from fish_rules.rng import SplitMix64

FIRST_SEED = 13_000_000_000
EVERY = 6
STAGES = {"54 to 37": (37, 54), "36 to 19": (19, 36), "18 to 0": (0, 18)}


@dataclass(frozen=True)
class Position:
    game: int
    in_play: int
    cards: int
    expected: float
    """Bits over the cards, averaged over the perfect belief."""
    real: float
    """Bits over the cards, on those really held."""
    worth: float

    @property
    def difference(self) -> float:
        return self.expected - self.real


def positions(draws: int, number: int) -> list[Position]:
    game = read_record(play([Player("b0-v1")] * 6, FIRST_SEED + number))
    table, hands = synthetic_table(game)
    out: list[Position] = []
    for seen in range(1 + number % EVERY, len(table.shown) + 1, EVERY):
        seat = (number + seen) % 6
        rng = SplitMix64(10_000 * number + seen)
        counted = len(scored(table, seen, seat, hands[seen][seat]))
        parts = believe(table, seen, seat, hands[seen][seat], draws, rng)
        whole = parts[0]
        if counted:
            where = {card: s for s, hand in enumerate(hands[seen]) for card in hand}
            at = [where[card] for card in whole.cards]
            real = unbiased(parts, partial(gain_on, holders=at))
            in_play = sum(map(len, hands[seen]))
            out.append(
                Position(number, in_play, counted, unbiased(parts, gain), real, whole.worth / draws)
            )
    return out


def ratio(rows: Sequence[Position], what: str) -> dict[str, object]:
    """Bits per card with a 95% interval, resampling games."""
    games = sorted({r.game for r in rows})
    index = {g: n for n, g in enumerate(games)}
    bits, cards = np.zeros(len(games)), np.zeros(len(games))
    for r in rows:
        bits[index[r.game]] += getattr(r, what)
        cards[index[r.game]] += r.cards
    rng = np.random.default_rng(20261223)
    picks = rng.integers(0, len(games), size=(10_000, len(games)))
    low, high = np.quantile(bits[picks].sum(axis=1) / cards[picks].sum(axis=1), [0.025, 0.975])
    return {
        "bits per card": round(float(bits.sum() / cards.sum()), 4),
        "95% interval": [round(float(low), 4), round(float(high), 4)],
        "cards": int(cards.sum()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=1_000)
    parser.add_argument("--draws", type=int, default=4_000)
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    rows: list[Position] = []
    with ProcessPoolExecutor(args.workers) as pool:
        work = partial(positions, args.draws)
        for n, found in enumerate(pool.map(work, range(args.games)), 1):
            rows += found
            if n % 50 == 0:
                print(f"{n} of {args.games} games, {len(rows)} positions", flush=True)
    result = {
        "games": args.games,
        "positions": len(rows),
        "draws": args.draws,
        "expected": ratio(rows, "expected"),
        "on the cards really held": ratio(rows, "real"),
        "expected less really held": ratio(rows, "difference"),
        "by cards in play": {
            name: ratio([r for r in rows if low <= r.in_play <= high], "expected")
            for name, (low, high) in STAGES.items()
        },
        "draws are worth, mean": round(float(np.mean([r.worth for r in rows])), 3),
        "positions where they are worth under 100": sum(r.worth * args.draws < 100 for r in rows),
    }
    print(json.dumps(result, indent=2))
    if args.json:
        args.json.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
