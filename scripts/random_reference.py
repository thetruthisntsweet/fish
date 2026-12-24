"""How much does "the rules, and asks made at random" explain? (MMA4; docs/placebo.md §7)

A reference model that knows no behaviour: when a player asks, every ask the rules allow them was
as likely. Its gain over B2 is measured on the cards really held, in games of careful players who do
ask at random, and of B1s and B2s, who do not. All have full memory. One seat, at every so many
events.

    uv run python scripts/random_reference.py --json random-reference.json

The same on every machine and for any ``--workers``. About eight minutes on ten cores.
"""

import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np

from fish_agents.memory import FULL
from fish_research.features import synthetic_table
from fish_research.randomplay import Beliefs, gain
from fish_research.selection import scored
from fish_research.synthetic import Player, play, read_record
from fish_research.walk import believe, random_askers
from fish_rules.cards import SEATS

FIRST_SEEDS = {"careful, asking at random": 17_000_000_000, "B1": 15_000_000_000,
               "B2": 16_000_000_000}  # fmt: skip
FLOOR = 0.001
"""Spread over the seats a card may be with, as B3's is (D162): a crowd can miss a rare holder."""


def mean(parts: tuple[Beliefs, Beliefs]) -> Beliefs:
    table = (parts[0].perfect + parts[1].perfect) / 2
    return Beliefs(parts[0].cards, parts[0].b2, table, 0)


def on_real(b: Beliefs, at: list[int]) -> float:
    can = b.b2 > 0
    table = (1 - FLOOR) * b.perfect + FLOOR * can / can.sum(axis=1, keepdims=True)
    rows = np.arange(len(at))
    return float(np.log2(table[rows, at] / b.b2[rows, at]).sum())


def positions(every: int, job: tuple[str, int]) -> list[tuple[int, int, float, float, float]]:
    """For each position: the game, the cards RQ1 scores (docs/features.md §6), and in bits over
    them the gain on the real cards, the gain the model itself expects, and B2's loss."""
    who, number = job
    seed = FIRST_SEEDS[who] + number
    if who in ("B1", "B2"):
        bot = Player(f"{who.lower()}-v1", FULL)
        table, hands = synthetic_table(read_record(play([bot] * 6, seed)))
    else:
        table, hands = random_askers(seed)
    out: list[tuple[int, int, float, float, float]] = []
    for seen in range(1 + number % every, len(table.shown) + 1, every):
        seat = (number + seen) % len(SEATS)
        counted = len(scored(table, seen, seat, hands[seen][seat]))
        parts = believe(table, seen, seat, hands[seen][seat], "ASKERS", 1_000 * number + seen)
        whole = mean(parts)
        if counted:
            where = {card: s for s, hand in enumerate(hands[seen]) for card in hand}
            at = [where[card] for card in whole.cards]
            expected = 2 * gain(whole) - (gain(parts[0]) + gain(parts[1])) / 2
            lost = -float(np.log2(whole.b2[np.arange(len(at)), at]).sum())
            out.append((number, counted, on_real(whole, at), expected, lost))
    return out


def ratio(rows: np.ndarray, column: int) -> dict[str, object]:
    """Bits per card and a 95% interval, resampling games."""
    games = np.unique(rows[:, 0])
    bits = np.array([rows[rows[:, 0] == g, column].sum() for g in games])
    cards = np.array([rows[rows[:, 0] == g, 1].sum() for g in games])
    picks = np.random.default_rng(20261223).integers(0, len(games), size=(10_000, len(games)))
    low, high = np.quantile(bits[picks].sum(axis=1) / cards[picks].sum(axis=1), [0.025, 0.975])
    return {
        "bits per card": round(float(bits.sum() / cards.sum()), 4),
        "95% interval": [round(float(low), 4), round(float(high), 4)],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=80)
    parser.add_argument("--every", type=int, default=25)
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    result: dict[str, object] = {"games of each": args.games, "every": args.every}
    with ProcessPoolExecutor(args.workers) as pool:
        for who in FIRST_SEEDS:
            jobs = [(who, n) for n in range(args.games)]
            found: list[tuple[int, int, float, float, float]] = []
            for n, some in enumerate(pool.map(partial(positions, args.every), jobs), 1):
                found += some
                if n % 20 == 0:
                    print(f"{who}: {n} of {args.games} games, {len(found)} positions", flush=True)
            rows = np.array(found)
            result[who] = {
                "positions": len(rows),
                "cards": int(rows[:, 1].sum()),
                "B2's loss": round(float(rows[:, 4].sum() / rows[:, 1].sum()), 4),
                "gain over B2 on the real cards": ratio(rows, 2),
                "gain the model expects": ratio(rows, 3),
            }
    print(json.dumps(result, indent=2))
    if args.json:
        args.json.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
