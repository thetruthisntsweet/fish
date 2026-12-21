"""CC1 (``fish_research.cc1``; CC1 Exact Counting Plan; docs/cc1.md).

- Slice counts and the exhaustive search against brute force on small boxes and totals.
- Fish's three bounds, and each reached: 55,252 by the public view at the deal, 6,000 by a
  seat's view at the deal, 11,606 by a constructed table.
- On real positions, the states a count visits never exceed the bound for their hand sizes,
  and the "at least one" mask never has more than 6 bits, or 5 in a seat's view.
"""

import itertools
import math
from functools import cache

import pytest
from hypothesis import given
from hypothesis import strategies as st

from fish_research.cc1 import (
    Worst,
    mask_bits,
    partitions,
    reachable,
    slice_counts,
    worst,
)
from fish_rules.cards import CARDS, set_of
from fish_rules.deduce.history import constraints
from fish_rules.engine import apply
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.playout import random_game
from fish_rules.state import State, new_game
from fish_rules.view import latest_event, project


@given(st.lists(st.integers(0, 5), min_size=1, max_size=4))
def test_slice_counts_against_brute_force(sizes: list[int]) -> None:
    counts = slice_counts(sizes)
    for t, n in enumerate(counts):
        brute = sum(1 for r in itertools.product(*(range(h + 1) for h in sizes)) if sum(r) == t)
        assert n == brute
    assert sum(counts) == math.prod(h + 1 for h in sizes)


def test_slice_counts_refuse_a_negative_size() -> None:
    with pytest.raises(ValueError, match="negative"):
        slice_counts([3, -1])


@pytest.mark.parametrize(("seats", "total"), [(3, 12), (4, 10), (2, 15)])
def test_the_search_against_brute_force(seats: int, total: int) -> None:
    """Every ordered vector of hand sizes with sum at most ``total``: the search over
    partitions finds the same largest slice."""
    brute = max(
        max(slice_counts(sizes))
        for sizes in itertools.product(range(total + 1), repeat=seats)
        if sum(sizes) <= total
    )
    assert worst(seats, total).states == brute


def test_partitions() -> None:
    assert list(partitions(4, 2, 4)) == [(4, 0), (3, 1), (2, 2)]
    assert list(partitions(5, 2, 2)) == []
    assert list(partitions(0, 2, 0)) == [(0, 0)]
    assert list(partitions(3, 0, 3)) == []
    assert len(list(partitions(10, 3, 10))) == 14


@cache
def _fish(seats: int, largest: int | None = None) -> Worst:
    return worst(seats, 54, largest)


def test_fishs_bounds() -> None:
    assert _fish(6) == Worst(55_252, (9,) * 6, 27)
    assert max(slice_counts((9,) * 5)) == 6_000
    assert _fish(5) == Worst(11_606, (11, 11, 11, 11, 10), 27)
    assert _fish(5, 9).states == 6_000  # hands capped at nine: the full-memory case


def test_the_public_view_at_the_deal_reaches_55252() -> None:
    c = constraints(project(new_game(2026), 0, None), (), use_hand=False)
    counts = reachable(c.allowed, c.sizes)
    assert max(counts) == 55_252
    assert counts.index(55_252) + 1 == 27


def test_a_seats_view_at_the_deal_reaches_6000() -> None:
    c = constraints(project(new_game(2026), 4, None), ())
    assert max(reachable(c.allowed, c.sizes)) == 6_000


def test_a_constructed_table_reaches_11606() -> None:
    """The observer holds nothing and the other five hold 11, 11, 11, 11 and 10, every card
    possible for each of them."""
    holders = (0b111110,) * len(CARDS)
    assert max(reachable(holders, (0, 11, 11, 11, 11, 10))) == 11_606


def test_forbidden_entries_are_respected() -> None:
    """Two cards, two seats of one card each: free, both orders are states after one card;
    with card 0 forbidden to seat 1, only one."""
    free = (0b11, 0b11) + (0,) * (len(CARDS) - 2)
    assert reachable(free, (1, 1)) == [2, 1]
    one_way = (0b01, 0b11) + (0,) * (len(CARDS) - 2)
    assert reachable(one_way, (1, 1)) == [1, 1]


def test_reachable_refuses_bad_input() -> None:
    with pytest.raises(ValueError, match="masks"):
        reachable((0b1,), (1,))
    with pytest.raises(ValueError, match="range"):
        reachable((0,) * len(CARDS), (200,))


def _positions(seeds: range) -> list[tuple[State, Event | None, list[Event]]]:
    out: list[tuple[State, Event | None, list[Event]]] = []
    for seed in seeds:
        state, last = new_game(seed), None
        events: list[Event] = []
        for i, action in enumerate(random_game(seed, seed + 7)):
            state, records = apply(state, action)
            last = latest_event(records, last)
            events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
            if i % 53 == 30 and state.outcome is None:
                out.append((state, last, list(events)))
    return out


def test_real_positions_stay_within_their_bound_and_mask() -> None:
    """For every seat's view and the public one, with full memory and the last 8 events: the
    states visited after every card are within the slice bound for the anchor's hand sizes,
    and no set has more than 6 "at least one" constraints, or 5 in a seat's view, none of them
    the seat's own."""
    seen_mask = 0
    for state, last, events in _positions(range(3)):
        for keep in (None, 8):
            remembered = events if keep is None else events[-keep:]
            # the public view is the costliest to walk: once, with full memory
            for seat in (*range(6), *((None,) if keep is None else ())):
                view = project(state, 0 if seat is None else seat, last)
                c = constraints(view, remembered, use_hand=seat is not None)
                bound = max(slice_counts(c.sizes))
                assert max(reachable(c.allowed, c.sizes), default=1) <= bound
                bits = mask_bits(c)
                seen_mask = max(seen_mask, bits)
                assert bits <= (6 if seat is None else 5)
                if seat is not None:
                    assert all(a.seat != seat for a in c.at_least_one)
                for a in c.at_least_one:
                    assert len({set_of(card) for card in a.cards}) == 1
    assert seen_mask > 0
