"""Counting in a truncated polynomial ring (``fish_research.ring``; A4).

``possible``, which cards can be where, with true and false for the numbers:

- against every deal tried one by one on small made-up facts, with and without a fitting deal, and
  against Layer 1's flow on the same facts;
- facts that only the solving can use: a hand that is full, a "held at least one of these" fact
  that forces a card, and ones that contradict the hand sizes;
- on real positions, against Layer 1, for a seat's view and the public view, with full, last-8 and
  no memory. ``scripts/check_layer1.py`` does it at every point of whole bot games.
"""

import itertools
from collections.abc import Mapping, Sequence

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from fish_research.ring import possible
from fish_rules.cards import CARDS, SEATS, set_of
from fish_rules.deduce.games import knowledge
from fish_rules.deduce.history import AtLeastOne, Constraints, HistoryError, seat_mask, seats_in
from fish_rules.deduce.solve import solve
from fish_rules.playout import random_game
from fish_rules.state import new_game


def facts(
    allowed: Mapping[int, Sequence[int]], sizes: Sequence[int], *needs: AtLeastOne
) -> Constraints:
    masks = tuple(seat_mask(allowed.get(card, ())) for card in CARDS)
    return Constraints(
        None, 0, tuple(sizes), masks, needs, (None,) * len(CARDS), tuple(m > 0 for m in masks)
    )


@st.composite
def small(draw: st.DrawFn) -> Constraints:
    """Up to 8 cards of three sets among 2 to 4 seats. The hand sizes usually come from a
    placement the masks allow; now and then they do not add up, or a fact rules it out."""
    seats = draw(st.lists(st.sampled_from(SEATS), min_size=2, max_size=4, unique=True))
    cards = draw(st.lists(st.sampled_from(CARDS[:18]), min_size=1, max_size=8, unique=True))
    allowed: dict[int, list[int]] = {}
    sizes = [0] * len(SEATS)
    for card in cards:
        allowed[card] = draw(st.lists(st.sampled_from(seats), min_size=1, unique=True))
        sizes[draw(st.sampled_from(allowed[card]))] += 1
    if draw(st.integers(0, 9)) == 0:
        sizes[draw(st.sampled_from(seats))] += 1
    needs: list[AtLeastOne] = []
    for set_id in sorted({set_of(card) for card in cards}):
        pool = sorted(card for card in cards if set_of(card) == set_id)
        for seat in draw(st.lists(st.sampled_from(seats), max_size=3, unique=True)):
            some = draw(st.lists(st.sampled_from(pool), min_size=1, unique=True))
            needs.append(AtLeastOne(seat, tuple(sorted(some))))
    return facts(allowed, sizes, *needs)


def one_by_one(c: Constraints) -> tuple[int, ...] | None:
    """The same answer from every placement the masks allow, tried in turn."""
    cards = [card for card in CARDS if c.allowed[card]]
    out = [0] * len(CARDS)
    fits = False
    for seats in itertools.product(*(seats_in(c.allowed[card]) for card in cards)):
        where = dict(zip(cards, seats, strict=True))
        if all(seats.count(s) == c.sizes[s] for s in SEATS) and all(
            any(where[card] == need.seat for card in need.cards) for need in c.at_least_one
        ):
            fits = True
            for card, seat in where.items():
                out[card] |= 1 << seat
    return tuple(out) if fits else None


@given(small())
@settings(deadline=None)
def test_against_every_deal_and_layer_1(c: Constraints) -> None:
    truth = one_by_one(c)
    assert possible(c) == truth
    if truth is None:
        with pytest.raises(HistoryError, match="no deal fits"):
            solve(c)
    else:
        assert solve(c).anchor == truth


def test_what_only_the_solving_can_say() -> None:
    """Seat 0 has one place, and must hold card 0 or 1; so card 6, which its own facts let seat 0
    hold, is with seat 1."""
    c = facts({0: (0, 1), 1: (0, 1), 6: (0, 1)}, (1, 2, 0, 0, 0, 0), AtLeastOne(0, (0, 1)))
    found = possible(c)
    assert found is not None
    assert (found[0], found[1], found[6]) == (0b11, 0b11, 0b10)
    free = possible(facts({0: (0, 1), 1: (0, 1), 6: (0, 1)}, (1, 2, 0, 0, 0, 0)))
    assert free is not None
    assert free[6] == 0b11


def test_no_deal_fits() -> None:
    need = AtLeastOne(1, (0,))
    for c in (
        facts({0: (1,), 1: (1,)}, (1, 1, 0, 0, 0, 0)),  # two known cards, one place
        facts({0: (0, 1)}, (1, 0, 0, 0, 0, 0), need),  # the sizes and the fact disagree
        facts({0: (0,), 1: (0, 1)}, (1, 1, 0, 0, 0, 0), need),  # the fact's card is elsewhere
        facts({0: (0,), 6: (0, 1)}, (1, 1, 0, 0, 0, 0), need),  # and nothing of its set is open
        facts({0: (0, 1)}, (1, 1, 0, 0, 0, 0)),  # more places than cards
    ):
        assert possible(c) is None
        assert one_by_one(c) is None


@given(
    st.integers(0, 2**64 - 1),
    st.sampled_from([*SEATS, None]),
    st.sampled_from([None, 8, 0]),
    st.integers(0, 200),
)
@settings(max_examples=30, deadline=None)
def test_layer_1_on_real_positions(
    seed: int, seat: int | None, remembered: int | None, start: int
) -> None:
    points = knowledge(new_game(seed), random_game(seed, seed), seat, remembered=remembered)
    for d in itertools.islice(points, start % 20, None, 20):
        assert possible(d.constraints) == d.anchor
