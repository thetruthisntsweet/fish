"""L1 (``fish_rules.deduce.scale``; L1 Belief Scaling Plan §2, D154).

L1's table is the unique one with Layer 1's zeros, rows summing to 1, columns summing to the
hand sizes, and the form ``a(card) * b(seat)`` on every allowed entry. So the tests check those
three things of the result, at every kind of position, rather than trusting the algorithm that
found it: together they say it is the right table. On top of that:

- the true holder of every card always gets a positive probability, so log loss is finite;
- known closed forms: with no zeros, every card is with seat t with probability n_t / U
  (C3's rules-only floor for an ask); a known card is fixed; separate blocks scale separately;
- L1 commutes with A1's card and seat maps (to the stopping tolerance, since a relabelled table
  is summed in a different order);
- tables that are not Layer 1's are refused rather than half-scaled.
"""

import math
from collections import deque
from collections.abc import Iterator

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from fish_rules.cards import CARDS, SEATS, Card, Hand, Seat
from fish_rules.deduce.history import SeatMask, seat_mask, seats_in
from fish_rules.deduce.scale import MAX_PASSES, TOLERANCE, Belief, ScalingError, belief, scale
from fish_rules.deduce.solve import Deduction, deduce
from fish_rules.engine import apply
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.playout import random_game, random_website_game
from fish_rules.state import State, new_game
from fish_rules.symmetry import SEAT_MAPS, CardMap, SeatMap
from fish_rules.view import PlayerView, latest_event, project

U64 = st.integers(0, 2**64 - 1)

PROFILE: int = int(settings().max_examples)  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
EXAMPLES: int = min(1_000, max(100, PROFILE // 10))
"""Each example plays a game up to its cut, so the property tests over positions take a tenth
of the profile's examples, between 100 and 1,000 (docs/testing.md §2)."""

FORM = 1e-9
"""How far log p may be from a(card) + b(seat). Every iterate of the scaling has that form, so
only rounding separates them."""


def _seen(
    game_seed: int, policy_seed: int, cut: int, website: bool
) -> tuple[State, list[PlayerView], list[Event]]:
    """The state after ``cut`` actions, every seat's view of it, and all the events so far."""
    actions = (
        random_website_game(game_seed, policy_seed, 1_000)[0]
        if website
        else random_game(game_seed, policy_seed)
    )
    state = new_game(game_seed)
    last: Event | None = None
    events: list[Event] = []
    for action in actions[:cut]:
        state, records = apply(state, action)
        events.extend(r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent))
        last = latest_event(records, last)
    return state, [project(state, seat, last) for seat in SEATS], events


seen = st.builds(_seen, U64, U64, st.integers(0, 1_000), st.booleans())

MEMORY = (None, 8, 0)
"""How many events the observer remembers: all of them, the last 8, or none."""


def _remembered(events: list[Event], keep: int | None) -> list[Event]:
    return events if keep is None else events[-keep:] if keep else []


@st.composite
def card_maps(draw: st.DrawFn) -> CardMap:
    sets = draw(st.permutations(range(9)))
    within = [draw(st.permutations(range(6))) for _ in range(9)]
    return CardMap(sets, within)


maps = st.one_of(card_maps(), st.sampled_from(SEAT_MAPS).map(SeatMap))


def assert_is_l1(holders: tuple[SeatMask, ...], sizes: tuple[int, ...], b: Belief) -> None:
    """The three properties that fix L1's table uniquely: Layer 1's zeros, the sums, and the
    form a(card) * b(seat) on the allowed entries."""
    allowed = {(c, s) for c in CARDS for s in seats_in(holders[c])}
    for c in CARDS:
        for s in SEATS:
            if (c, s) in allowed:
                assert b.p(c, s) > 0, (c, s)
            else:
                assert b.p(c, s) == 0.0, (c, s)
        if holders[c]:
            assert math.isclose(sum(b.table[c]), 1.0, abs_tol=1e-12), c
    for s in SEATS:
        assert abs(sum(b.p(c, s) for c in CARDS) - sizes[s]) <= TOLERANCE * 1.01, s
    # The form: on each connected piece of the allowed entries (cards and seats joined by an
    # allowed entry), set a = 0 at one card, read a and b off a spanning tree, and check every
    # allowed entry, including those that close a cycle.
    a: dict[Card, float] = {}
    bb: dict[Seat, float] = {}
    for root in CARDS:
        if not holders[root] or root in a:
            continue
        a[root] = 0.0
        queue: deque[tuple[str, int]] = deque([("card", root)])
        while queue:
            kind, x = queue.popleft()
            if kind == "card":
                for s in seats_in(holders[x]):
                    if s not in bb:
                        bb[s] = math.log(b.p(x, s)) - a[x]
                        queue.append(("seat", s))
            else:
                for c in CARDS:
                    if (c, x) in allowed and c not in a:
                        a[c] = math.log(b.p(c, x)) - bb[x]
                        queue.append(("card", c))
    for c, s in allowed:
        assert abs(math.log(b.p(c, s)) - a[c] - bb[s]) <= FORM, (c, s)


def _views(
    state: State, views: list[PlayerView], events: list[Event]
) -> Iterator[tuple[PlayerView, Deduction, tuple[Hand, ...]]]:
    """Every seat's deduction and the public one, under each memory."""
    for keep in MEMORY:
        remembered = _remembered(events, keep)
        for view in views:
            yield view, deduce(view, remembered), state.hands
        yield views[0], deduce(views[0], remembered, use_hand=False), state.hands


@given(seen)
@settings(max_examples=EXAMPLES, deadline=None)
def test_l1_meets_the_sums_has_the_form_and_keeps_layer_ones_zeros(
    seen: tuple[State, list[PlayerView], list[Event]],
) -> None:
    """For every seat's view and the public one (R.2.2), with full memory, the last 8 events
    and none: L1 is the table the plan defines, the true holder of every card is positive, and
    the scaling stops far inside its guard."""
    state, views, events = seen
    for view, d, hands in _views(state, views, events):
        b = belief(view, d)
        assert_is_l1(d.holders, view.hand_sizes, b)
        for seat, hand in enumerate(hands):
            for card in hand:
                assert b.p(card, seat) > 0
        assert b.passes < MAX_PASSES // 10


@given(seen, maps)
@settings(max_examples=EXAMPLES, deadline=None)
def test_l1_relabels(
    seen: tuple[State, list[PlayerView], list[Event]], g: CardMap | SeatMap
) -> None:
    """L1 of a relabelled position is the relabelled L1 (A1): the model has no favourite card
    or seat. Equal to the stopping tolerance, since the relabelled table is summed in another
    order."""
    _, views, events = seen
    for view in views[:2]:
        mine: Deduction = deduce(view, events)
        image = deduce(g.map(view), [g.map(e) for e in events])
        b, mapped = belief(view, mine), belief(g.map(view), image)
        for c in CARDS:
            for s in SEATS:
                assert abs(mapped.p(g.card(c), g.seat(s)) - b.p(c, s)) <= 1e-7


def test_at_the_deal_every_hidden_card_is_one_in_five() -> None:
    """At the deal every other seat holds nine cards, so L1 is the floor and C3's 9 / 45."""
    state = new_game(2026)
    view = project(state, 3, None)
    b = belief(view, deduce(view, []))
    assert b.passes == 1
    for seat, hand in enumerate(state.hands):
        for card in hand:
            for s in SEATS:
                expected = (1.0 if s == 3 else 0.0) if seat == 3 else (0.0 if s == 3 else 0.2)
                assert math.isclose(b.p(card, s), expected, abs_tol=1e-15)


@given(st.lists(st.integers(0, 12), min_size=6, max_size=6).filter(lambda n: sum(n) <= 54))
def test_with_no_zeros_a_card_is_with_seat_t_with_chance_n_t_over_u(sizes: list[int]) -> None:
    """C3's rules-only floor for an ask: with every seat that holds cards allowed for every
    card in play, p(card, t) = n_t / U, whatever the sizes."""
    u = sum(sizes)
    every = seat_mask([s for s in SEATS if sizes[s]])
    holders = tuple(every if c < u else 0 for c in CARDS)
    b = scale(holders, tuple(sizes))
    for c in range(u):
        for s in SEATS:
            assert math.isclose(b.p(c, s), sizes[s] / u, abs_tol=1e-12)
    # One column step finishes it: one pass if the seats' sizes are equal (the uniform start
    # is already right), two if not, none if a single seat holds every card (all known).
    held = {n for n in sizes if n}
    assert b.passes == (0 if sum(1 for n in sizes if n) < 2 else 1 if len(held) == 1 else 2)


def test_a_known_card_is_fixed_and_the_rest_scale_on_what_is_left() -> None:
    """Card 0 is known to be with seat 1. The other eleven, allowed anywhere among seats 1, 2
    and 4, share the rest: seat 1 has 3 left of its 4, so each is with it with chance 3 / 11."""
    holders = [0] * len(CARDS)
    holders[0] = seat_mask([1])
    for c in range(1, 12):
        holders[c] = seat_mask([1, 2, 4])
    b = scale(tuple(holders), (0, 4, 5, 0, 3, 0))
    assert b.p(0, 1) == 1.0
    assert b.p(0, 2) == 0.0
    for c in range(1, 12):
        assert math.isclose(b.p(c, 1), 3 / 11, abs_tol=1e-12)
        assert math.isclose(b.p(c, 2), 5 / 11, abs_tol=1e-12)
        assert math.isclose(b.p(c, 4), 3 / 11, abs_tol=1e-12)


def test_separate_blocks_scale_separately() -> None:
    """Cards 0-5 may be with seats 0 or 1 only, cards 6-9 with seats 2 or 3 only: each block
    is its own n_t / U."""
    holders = [0] * len(CARDS)
    for c in range(6):
        holders[c] = seat_mask([0, 1])
    for c in range(6, 10):
        holders[c] = seat_mask([2, 3])
    b = scale(tuple(holders), (2, 4, 3, 1, 0, 0))
    assert_is_l1(tuple(holders), (2, 4, 3, 1, 0, 0), b)
    assert math.isclose(b.p(0, 0), 2 / 6, abs_tol=1e-12)
    assert math.isclose(b.p(7, 3), 1 / 4, abs_tol=1e-12)


def test_a_staircase_is_not_n_t_over_u() -> None:
    """A small table with zeros and no closed form: four cards, three seats, each card
    allowed for two of them. It still has the sums and the form, and takes more than one
    pass."""
    holders = [0] * len(CARDS)
    holders[0] = seat_mask([0, 1])
    holders[1] = seat_mask([0, 1])
    holders[2] = seat_mask([1, 2])
    holders[3] = seat_mask([0, 2])
    b = scale(tuple(holders), (2, 1, 1, 0, 0, 0))
    assert_is_l1(tuple(holders), (2, 1, 1, 0, 0, 0), b)
    assert b.passes > 1


def test_nothing_in_play_needs_no_passes() -> None:
    assert scale((0,) * len(CARDS), (0,) * len(SEATS)) == Belief(
        ((0.0,) * len(SEATS),) * len(CARDS), 0
    )


def _holders(**masks: list[int]) -> tuple[SeatMask, ...]:
    out = [0] * len(CARDS)
    for name, seats in masks.items():
        out[int(name[1:])] = seat_mask(seats)
    return tuple(out)


@pytest.mark.parametrize(
    ("holders", "sizes", "message"),
    [
        ((0,) * 53, (0,) * 6, "need 54 masks"),
        ((0,) * 54, (0,) * 5, "need 54 masks"),
        (_holders(c0=[0, 1]), (1, 1, 0, 0, 0, 0), "do not add up"),
        (_holders(c0=[0], c1=[0]), (1, 1, 0, 0, 0, 0), "more cards are known"),
        (_holders(c0=[0, 1], c1=[0, 1]), (0, 1, 1, 0, 0, 0), "more cards than could be"),
        (_holders(c0=[1, 2], c1=[0, 1]), (2, 0, 0, 0, 0, 0), "no seat left"),
        (_holders(c0=[0, 1], c1=[0, 1], c2=[0, 2]), (1, 2, 0, 0, 0, 0), "did not converge"),
    ],
)
def test_tables_that_are_not_layer_ones_are_refused(
    holders: tuple[SeatMask, ...], sizes: tuple[int, ...], message: str
) -> None:
    """Holders and sizes that no deal fits, or that fit only with an allowed entry at zero
    (the last: card 2 must be with seat 0, so cards 0 and 1 cannot be, and the scaling only
    creeps towards that), are refused rather than returned half-scaled. Layer 1 never gives
    either, since it is exact."""
    with pytest.raises(ScalingError, match=message):
        scale(holders, sizes)
