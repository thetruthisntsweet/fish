"""L1: Layer 1's possible holders scaled to the hand sizes (L1 Belief Scaling Plan, D154).

Layer 1 says which seats may hold each card. Its floor weights them equally, which ignores how
many cards each seat holds. L1 keeps Layer 1's zeros and finds the one table that

- gives each card in play a probability for each seat, summing to 1 (the card is somewhere);
- gives each seat probabilities summing to its hand size, which is public (R.2.2); and
- has the form ``p(card, seat) = a(card) * b(seat)`` wherever Layer 1 allows the seat.

That table is the most even one (greatest entropy) that respects Layer 1 and the hand sizes.
It exists, is unique and is positive wherever Layer 1 allows a seat, because Layer 1 is exact:
every allowed (card, seat) lies on some deal that fits, and the average of such deals is a
table with the right sums that is positive on every allowed entry.

It is found by Sinkhorn-Knopp scaling: divide each row by its sum, multiply each column by its
target over its sum, and repeat. Every iterate already has the form above, so the scaling
stops when the sums hold: straight after a row step, every column sum within ``TOLERANCE`` of
its seat's hand size. Cards whose holder is known are fixed at 1 and taken out of their seat's
target first. Rows and columns are visited in card and seat order, so the result is the same
float for float on every machine.

L1 uses each card's possible holders and each seat's hand size, nothing else: not that a seat
that asked holds a card of the set (R.3.2), nor that a deal gives each card to one seat. It is
a model of the rules and the hand sizes, not of play.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from fish_rules.cards import CARDS, SEATS, Card, Seat
from fish_rules.deduce.history import SeatMask, seats_in
from fish_rules.deduce.solve import Deduction
from fish_rules.view import PlayerView

TOLERANCE: Final = 1e-9
"""How far a column sum may be from its seat's hand size when the scaling stops. Row sums are
exact to rounding, since the scaling stops straight after a row step."""

MAX_PASSES: Final = 10_000
"""A guard: the scaling provably converges on Layer 1's tables and stops after a few hundred
passes at most, so reaching this means the input was not one."""


class ScalingError(ValueError):
    """No table with Layer 1's zeros meets the sums: the holders and hand sizes disagree."""


@dataclass(frozen=True, slots=True)
class Belief:
    """L1's table: ``table[card][seat]``, 0.0 wherever Layer 1 rules the seat out and for
    cards out of play. ``passes``: how many row steps the scaling took (0 when every card's
    holder is known)."""

    table: tuple[tuple[float, ...], ...]
    passes: int

    def p(self, card: Card, seat: Seat) -> float:
        """The probability that ``seat`` holds ``card``."""
        return self.table[card][seat]


def scale(holders: Sequence[SeatMask], sizes: Sequence[int]) -> Belief:
    """L1 for Layer 1's ``holders`` (a mask per card, 0 for cards out of play) and each seat's
    hand size now. Raises ``ScalingError`` if no table with those zeros meets those sums."""
    if len(holders) != len(CARDS) or len(sizes) != len(SEATS):
        raise ScalingError(f"need {len(CARDS)} masks and {len(SEATS)} sizes")
    if sum(1 for mask in holders if mask) != sum(sizes):
        raise ScalingError("the hand sizes do not add up to the cards in play")
    table = [[0.0] * len(SEATS) for _ in CARDS]
    target = [float(size) for size in sizes]
    open_rows: list[tuple[Card, tuple[Seat, ...]]] = []
    for card in CARDS:
        seats = seats_in(holders[card])
        if len(seats) == 1:
            table[card][seats[0]] = 1.0
            target[seats[0]] -= 1.0
        elif seats:
            open_rows.append((card, seats))
    if any(t < 0 for t in target):
        raise ScalingError("more cards are known to be with a seat than it holds")
    weight = [[1.0] * len(seats) for _, seats in open_rows]
    passes = 0
    while open_rows:
        passes += 1
        column = [0.0] * len(SEATS)
        for row, (_, seats) in zip(weight, open_rows, strict=True):
            total = sum(row)
            if total == 0.0:
                raise ScalingError("a card has no seat left that could hold it")
            for k, seat in enumerate(seats):
                row[k] /= total
                column[seat] += row[k]
        if max(abs(column[s] - target[s]) for s in SEATS) <= TOLERANCE:
            break
        if passes == MAX_PASSES:
            raise ScalingError(f"the scaling did not converge in {MAX_PASSES} passes")
        if any(column[s] == 0.0 < target[s] for s in SEATS):
            raise ScalingError("a seat holds more cards than could be with it")
        factor = [target[s] / column[s] if column[s] else 1.0 for s in SEATS]
        for row, (_, seats) in zip(weight, open_rows, strict=True):
            for k, seat in enumerate(seats):
                row[k] *= factor[seat]
    for row, (card, seats) in zip(weight, open_rows, strict=True):
        for k, seat in enumerate(seats):
            table[card][seat] = row[k]
    return Belief(tuple(tuple(row) for row in table), passes)


def belief(view: PlayerView, deduction: Deduction) -> Belief:
    """L1 for the seat (or the public) that ``deduction`` was made for, with the hand sizes
    in ``view``, which must be the view it was made from (every view shows them, R.2.2)."""
    return scale(deduction.holders, view.hand_sizes)
