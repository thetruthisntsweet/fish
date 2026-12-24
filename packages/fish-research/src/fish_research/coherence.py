"""Do a model's card chances fit together? (MMA8; docs/coherence.md)

A belief model gives each hidden card a chance at each seat. Each row can be right on its own
terms and the table still impossible: more cards expected with a seat than it holds, or fewer
than one in a set it asked in. This module measures that, and mends the first kind.

- ``size_gap``: how far the cards expected with a seat are from its hand size.
- ``broken_facts``: for each "held at least one of these", how much the table falls short of 1.
- ``scaled``: the table with the right hand sizes that is closest to a model's (goal L2). Its loss
  is lower by ``spared`` bits at that position, whoever holds the cards.
- ``Calibration``: the registered calibration error, in ten bins.

A table has a row for each of the 54 cards and a column for each seat: 0 where Layer 1 rules the
seat out, 1 where it knows the holder, and all 0 for cards out of play.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fish_rules.cards import CARDS, SEATS, Seat
from fish_rules.deduce.history import Constraints, SeatMask

type Table = NDArray[np.float64]

BINS: Final = 10
TOLERANCE: Final = 1e-10
ROUNDS: Final = 100_000


def allowed(holders: Sequence[SeatMask]) -> NDArray[np.bool_]:
    """Layer 1's possible holders, as a table."""
    return np.array([[bool(mask >> s & 1) for s in SEATS] for mask in holders])


def check(table: Table, holders: Sequence[SeatMask]) -> None:
    """Raises ``ValueError`` unless ``table`` is a belief under ``holders``: positive exactly
    where a seat is possible, each row in play summing to 1."""
    can = allowed(holders)
    if table.shape != (len(CARDS), len(SEATS)) or not np.isfinite(table).all():
        raise ValueError("a belief is a number for each of 54 cards at each of 6 seats")
    if (table[~can] != 0).any():
        raise ValueError("a chance where the rules leave none")
    if (table[can] <= 0).any():
        raise ValueError("no chance where the rules leave one: apply the floor first")
    if not np.allclose(table.sum(axis=1), can.any(axis=1), atol=1e-6):
        raise ValueError("the chances of a card in play must sum to 1")


def size_gap(table: Table, sizes: Sequence[int]) -> NDArray[np.float64]:
    """For each seat, the cards expected with it less the cards it holds."""
    return table.sum(axis=0) - np.array(sizes)


def broken_facts(table: Table, c: Constraints) -> tuple[float, ...]:
    """For each open "at least one of these cards", how far the expected number is below 1."""
    return tuple(
        max(0.0, 1.0 - sum(float(table[card, fact.seat]) for card in fact.cards))
        for fact in c.at_least_one
    )


def scaled(table: Table, holders: Sequence[SeatMask], sizes: Sequence[int]) -> Table:
    """The table closest to ``table`` (least total KL divergence over the cards) that gives each
    seat its hand size: ``table`` times one factor for each card and one for each seat."""
    check(table, holders)
    target = np.array(sizes, dtype=np.float64)
    can = allowed(holders)
    opened = can.sum(axis=1) > 1
    left = target - can[~opened].sum(axis=0)
    rows = table[opened].copy()
    for _ in range(ROUNDS):
        rows /= rows.sum(axis=1, keepdims=True)
        column = rows.sum(axis=0)
        if np.abs(column - left).max(initial=0) < TOLERANCE:
            break
        rows *= np.divide(left, column, out=np.ones(len(SEATS)), where=column > 0)
    else:
        raise ArithmeticError("the hand sizes do not fit the possible holders")
    out = table.copy()
    out[opened] = rows
    return out


def spared(before: Table, after: Table) -> float:
    """The total KL divergence, in bits, of ``after`` from ``before``."""
    on = after > 0
    return float((after[on] * np.log2(after[on] / before[on])).sum())


def loss(table: Table, true: Sequence[Seat | None]) -> float:
    """Total log loss in bits over the cards with a true holder."""
    return -sum(float(np.log2(table[card, s])) for card, s in enumerate(true) if s is not None)


@dataclass(slots=True)
class Calibration:
    """Ten equal bins of chance. Every chance that a hidden card is with a seat the rules allow is
    counted, against whether it was there. Known cards are left out: their 1s and 0s are the
    rules', not the model's. Over all seats a model that spreads each card evenly scores exactly 0,
    whatever happens, so teammates and opponents are also counted apart."""

    count: NDArray[np.int64] = field(default_factory=lambda: np.zeros(BINS, dtype=np.int64))
    said: Table = field(default_factory=lambda: np.zeros(BINS))
    was: Table = field(default_factory=lambda: np.zeros(BINS))

    def add(
        self,
        table: Table,
        holders: Sequence[SeatMask],
        true: Sequence[Seat | None],
        seats: Sequence[Seat] = SEATS,
    ) -> None:
        """One position's chances for ``seats``."""
        can = allowed(holders)
        for card in np.flatnonzero(can.sum(axis=1) > 1).tolist():
            for seat in seats:
                if can[card, seat]:
                    p = float(table[card, seat])
                    b = min(int(p * BINS), BINS - 1)
                    self.count[b] += 1
                    self.said[b] += p
                    self.was[b] += true[card] == seat

    @property
    def error(self) -> float:
        """The mean over all chances of how far their bin's average chance is from how often it
        came true."""
        return float(np.abs(self.said - self.was).sum() / self.count.sum())
