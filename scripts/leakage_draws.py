"""How many alternative hands the leakage score needs (MMA2; docs/leakage.md §10).

At asks of six full-memory B1s, an ask is sampled from each of four ways of asking, from the
smoothest to the sharpest: at random, by how many cards of a set are held, as B1, and as B2. Many
alternative hands are drawn for it. Their spread says how many are needed to keep the first-order
bias under a tenth of RQ2's MDE. Drawing small samples from them shows the bias that is really
there, before and after the registered correction.

    uv run python scripts/leakage_draws.py --json leakage-draws.json

The same on every machine and for any ``--workers``. About ten minutes on ten cores.
"""

import argparse
import json
import math
import os
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from fish_agents.memory import FULL
from fish_research.alternatives import Alternatives, best_asks, needed
from fish_research.leakage import actions_of, hand_count_asks, random_asks
from fish_research.synthetic import Player, play
from fish_rules.cards import Card, Hand
from fish_rules.codec import action_from_data
from fish_rules.deduce.history import constraints
from fish_rules.engine import apply
from fish_rules.events import Ask, AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.rng import SplitMix64
from fish_rules.state import new_game
from fish_rules.view import latest_event, project

FIRST_SEED = 15_000_000_000
EVERY = 23
WAYS = ("at random", "by cards held", "as B1", "as B2")
POOL = {"at random": 2_000, "by cards held": 2_000, "as B1": 2_000, "as B2": 1_000}
SAMPLES = (30, 300, 3_000)
REPEATS = 20_000
TENTH = 0.00062
"""A tenth of RQ2's MDE at 150 games (docs/mde.md §3), in bits."""

type Floats = NDArray[np.float64]
type Asks = Callable[[Hand], Mapping[Card, float]]


@dataclass(frozen=True, slots=True)
class Drawn:
    """One ask under one way of asking: its chance with the true hand, and how many of the
    alternative hands drawn give it each chance."""

    way: str
    chance: float
    values: tuple[float, ...]
    counts: tuple[int, ...]

    @property
    def seen(self) -> bool:
        return max(self.values) > 0

    @property
    def mean(self) -> float:
        return float(np.average(self.values, weights=self.counts))

    @property
    def relative(self) -> float:
        """The chances' variance over their squared mean."""
        spread = np.average((np.array(self.values) - self.mean) ** 2, weights=self.counts)
        return float(spread) / self.mean**2

    def again(self, n: int, dice: np.random.Generator) -> tuple[Floats, Floats]:
        """The score's first-order bias and its value before correction, for many samples of
        ``n`` of the hands drawn (``estimate``, all at once); infinite where none makes the ask."""
        shares = np.array(self.counts) / sum(self.counts)
        return self.scores(dice.multinomial(n, shares, size=REPEATS))

    def scores(self, counts: NDArray[np.int64]) -> tuple[Floats, Floats]:
        n, values = counts.sum(axis=1), np.array(self.values)
        mean = counts @ values / n
        with np.errstate(divide="ignore", invalid="ignore"):
            variance = (counts @ values**2 / n - mean**2) * n / (n - 1)
            bias = variance / (2 * n * mean**2 * math.log(2))
            return bias, np.log2(self.chance / mean)


def draws(number: int) -> list[Drawn]:
    """Every so many asks of one game."""
    rng, dice = SplitMix64(number), np.random.default_rng(number)
    state, last = new_game(FIRST_SEED + number), None
    events: list[Event] = []
    out: list[Drawn] = []
    asked = 0
    for data in actions_of(play((Player("b1-v1", FULL),) * 6, FIRST_SEED + number)):
        action = action_from_data(data)
        if isinstance(action, Ask):
            if asked % EVERY == number % EVERY:
                seat = action.seat
                public = constraints(project(state, 0, last), events, use_hand=False)
                sharp = partial(best_asks, state, last, tuple(events), seat)
                ways: dict[str, Asks] = {
                    "at random": random_asks,
                    "by cards held": hand_count_asks,
                    "as B1": partial(sharp, exact=False),
                    "as B2": partial(sharp, exact=True),
                }
                for way, asks in ways.items():
                    mine = asks(state.hands[seat])
                    cards, chances = list(mine), np.array(list(mine.values()))
                    card = cards[int(dice.choice(len(cards), p=chances / chances.sum()))]
                    others = Alternatives(public, seat, card)
                    found = Counter(asks(others.draw(rng)).get(card, 0.0) for _ in range(POOL[way]))
                    values = tuple(sorted(found))
                    out.append(Drawn(way, mine[card], values, tuple(found[v] for v in values)))
            asked += 1
        state, records = apply(state, action)
        last = latest_event(records, last)
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
    return out


def errors(asks: Sequence[Drawn], n: int, dice: np.random.Generator) -> dict[str, float]:
    """Mean error, in bits, of the score from ``n`` draws, taking all the hands drawn as the truth:
    as it comes, corrected, and corrected with the true hand put among the draws. A sample in
    which no hand would make the ask has no score for the first two, and is left out of them."""
    plain, corrected, kept, missed = [], [], [], []
    for ask in asks:
        truth = math.log2(ask.chance / ask.mean)
        bias, score = ask.again(n, dice)
        found = np.isfinite(score)
        missed.append(1 - found.mean())
        plain.append((score[found] - truth).mean())
        corrected.append((score - bias)[found].mean() - truth)
        own = Drawn(ask.way, ask.chance, (*ask.values, ask.chance), (*ask.counts, 0))
        shares = np.array(ask.counts) / sum(ask.counts)
        drawn = dice.multinomial(n, shares, size=REPEATS)
        bias, score = own.scores(np.column_stack([drawn, np.ones(REPEATS, dtype=np.int64)]))
        kept.append((score - bias).mean() - truth)
    return {
        "as it comes": round(float(np.mean(plain)), 5),
        "corrected": round(float(np.mean(corrected)), 5),
        "corrected, true hand kept": round(float(np.mean(kept)), 5),
        "samples without the ask": round(float(np.mean(missed)), 5),
    }


def summary(asks: Sequence[Drawn]) -> dict[str, object]:
    dice = np.random.default_rng(0)
    seen = [ask for ask in asks if ask.seen]
    relative = [ask.relative for ask in seen]
    n = needed(float(np.mean(relative)), TENTH)
    return {
        "score, bits": round(float(np.mean([math.log2(a.chance / a.mean) for a in seen])), 3),
        "relative variance": {
            "median": round(float(np.median(relative)), 2),
            "mean": round(float(np.mean(relative)), 2),
            "largest": round(max(relative), 1),
        },
        "asks no hand drawn would make": len(asks) - len(seen),
        "draws needed": n,
        "draws needed on average, if set for each ask": math.ceil(
            float(np.mean(np.sqrt(relative))) ** 2 / (2 * math.log(2) * TENTH)
        ),
        "mean error, bits": {str(m): errors(seen, m, dice) for m in (*SAMPLES, n)},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=25)
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    rows: list[Drawn] = []
    with ProcessPoolExecutor(args.workers) as pool:
        for n, some in enumerate(pool.map(draws, range(args.games)), 1):
            rows += some
            if n % 5 == 0:
                print(f"{n} of {args.games} games, {len(rows) // len(WAYS)} asks", flush=True)
    result: dict[str, object] = {"games": args.games, "asks": len(rows) // len(WAYS)}
    for way in WAYS:
        result[way] = summary([row for row in rows if row.way == way])
    print(json.dumps(result, indent=2))
    if args.json:
        args.json.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
