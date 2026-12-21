"""CC1: why exact counting is feasible in Fish (CC1 Exact Counting Plan; docs/cc1.md; D157).

B2 (T5.3, D133) counts the deals that fit Layer 1's constraints card by card, set by set. After
t cards the state is how many of them each seat has received, (r_1, ..., r_k) with
0 <= r_i <= h_i (seat i's hand size at the anchor) and r_1 + ... + r_k = t, with a mask of which
of the current set's "held at least one of these" constraints (R.3.2) are met.

- ``slice_counts(h)``: for each t, how many such vectors there are: the coefficients of the
  product over seats of 1 + x + ... + x^h_i. Fixing k - 1 coordinates fixes the last, so there
  are at most (n + 1)^(k - 1) for n cards: polynomial in the cards while the seats are fixed.
- ``worst(seats, total)``: the largest slice over every vector of hand sizes whose total is at
  most ``total``. Order does not matter, so the search runs over partitions; it is exhaustive,
  so its answer is a proof of the bound.
- ``reachable(holders, sizes)``: the states a count over a real table actually visits after
  each card, with each card given only to a seat its mask allows, so a position can be set
  beside the bound.
- ``mask_bits(c)``: the most "at least one" constraints in any one set. Layer 1 keeps at most
  one per seat per set and drops any already certain, so this is at most 6, and at most 5 in a
  seat's view, whose own are met by its hand.
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from fish_rules.cards import CARDS, set_of
from fish_rules.deduce.history import Constraints, SeatMask

BITS = 7
"""Bits per seat when a state is packed into one integer: counts up to 127."""


def slice_counts(sizes: Sequence[int]) -> list[int]:
    """For t = 0, 1, ..., sum(sizes): the vectors r with 0 <= r_i <= sizes[i] summing to t."""
    poly = [1]
    for size in sizes:
        if size < 0:
            raise ValueError("a hand size is negative")
        new = [0] * (len(poly) + size)
        for i, c in enumerate(poly):
            for j in range(size + 1):
                new[i + j] += c
        poly = new
    return poly


def partitions(total: int, parts: int, largest: int) -> Iterator[tuple[int, ...]]:
    """Every way to write ``total`` as ``parts`` non-negative parts, non-increasing, none
    above ``largest``."""
    if parts == 0:
        if total == 0:
            yield ()
        return
    for first in range(min(total, largest), -1, -1):
        if first * parts < total:
            return
        for rest in partitions(total - first, parts - 1, first):
            yield (first, *rest)


@dataclass(frozen=True, slots=True)
class Worst:
    """The largest slice: its size, the hand sizes that reach it, and after how many cards."""

    states: int
    sizes: tuple[int, ...]
    counted: int


def worst(seats: int, total: int, largest: int | None = None) -> Worst:
    """The largest slice over every vector of ``seats`` hand sizes with sum at most ``total``,
    each at most ``largest`` (no cap by default). Ties go to the first found, from the
    smallest total and, within it, the most uneven sizes."""
    best = Worst(1, (0,) * seats, 0)
    for n in range(total + 1):
        for sizes in partitions(n, seats, n if largest is None else largest):
            counts = slice_counts(sizes)
            top = max(counts)
            if top > best.states:
                best = Worst(top, sizes, counts.index(top))
    return best


def reachable(holders: Sequence[SeatMask], sizes: Sequence[int]) -> list[int]:
    """After each card in play (in card order, so set by set), how many states a count visits:
    each card goes to a seat its mask allows that still has room."""
    if len(holders) != len(CARDS):
        raise ValueError(f"need {len(CARDS)} masks")
    if any(not 0 <= size < 1 << BITS for size in sizes):
        raise ValueError("a hand size is out of range")
    seats = range(len(sizes))
    states = {0}
    out: list[int] = []
    for card in CARDS:
        mask = holders[card]
        if not mask:
            continue
        step = [seat for seat in seats if mask >> seat & 1]
        nxt: set[int] = set()
        for state in states:
            for seat in step:
                shift = BITS * seat
                if (state >> shift) & ((1 << BITS) - 1) < sizes[seat]:
                    nxt.add(state + (1 << shift))
        states = nxt
        out.append(len(states))
    return out


def mask_bits(c: Constraints) -> int:
    """The most "at least one" constraints that fall in one set."""
    per_set: dict[int, int] = {}
    for constraint in c.at_least_one:
        s = set_of(constraint.cards[0])
        per_set[s] = per_set.get(s, 0) + 1
    return max(per_set.values(), default=0)
