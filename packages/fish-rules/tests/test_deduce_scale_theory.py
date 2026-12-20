"""K1 and R3 checked on Layer 1's real tables (L1 Belief Scaling Plan §4; docs/l1.md).

- **R3's condition.** The scaling converges to a table positive on every allowed entry if
  some table with the right sums is positive on every allowed entry. The proof builds one
  from Layer 1's exactness: for each allowed (card, seat) a deal that fits with the card
  there, and their average. These tests build it on real positions, from the deals Layer 1
  itself finds, and check that it has the sums and is positive exactly where Layer 1 allows.
- **K1.** L1 is the most even table with Layer 1's zeros and the sums: moving mass around
  any rectangle of allowed entries (+e, -e, +e, -e, which keeps every sum) never raises its
  entropy, in either direction.
- **The gap in the pass counts.** When every connected piece of the allowed entries is
  complete (every card in it allowed for every seat in it), the scaling finishes in at most
  two passes: the first column step makes it exact. Other tables need more.
"""

import math
from collections.abc import Iterator

from hypothesis import given, settings
from hypothesis import strategies as st

from fish_rules.cards import CARDS, SEATS, Card, Seat
from fish_rules.deduce.history import Constraints, SeatMask, constraints, seat_mask, seats_in
from fish_rules.deduce.scale import TOLERANCE, belief, scale
from fish_rules.deduce.solve import Deduction, example_deal, solve
from fish_rules.engine import apply
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.playout import random_game, random_website_game
from fish_rules.state import new_game
from fish_rules.view import PlayerView, latest_event, project

U64 = st.integers(0, 2**64 - 1)

PROFILE: int = int(settings().max_examples)  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
EXAMPLES: int = min(200, max(20, PROFILE // 50))
"""Building R3's witness takes a max-flow for every allowed entry, so these take a fiftieth of
the profile's examples, between 20 and 200 (docs/testing.md §2)."""


def _seen(
    game_seed: int, policy_seed: int, cut: int, website: bool, seat: int
) -> tuple[PlayerView, list[Event]]:
    """``seat``'s view after ``cut`` actions, and the events."""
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
    return project(state, seat, last), events


def _deduced(
    view: PlayerView, events: list[Event], keep: int | None, public: bool
) -> tuple[Constraints, Deduction]:
    remembered = events if keep is None else events[-keep:]
    c = constraints(view, remembered, use_hand=not public)
    return c, solve(c)


def _now(c: Constraints, deal: tuple[tuple[Card, ...], ...]) -> dict[Card, Seat]:
    """Where a deal at the anchor puts each card in play now: with the seat it moved to, or
    with its holder in the deal."""
    where: dict[Card, Seat] = {}
    for seat, hand in enumerate(deal):
        for card in hand:
            if c.in_play[card]:
                moved = c.moved[card]
                where[card] = seat if moved is None else moved
    return where


def _witness(c: Constraints, d: Deduction) -> Iterator[dict[Card, Seat]]:
    """For each allowed (card, seat) now, one fitting deal, now, with the card there."""
    for card in CARDS:
        seats = seats_in(d.holders[card])
        for seat in seats:
            if len(seats) == 1 or c.moved[card] is not None:
                deal = d.example
            else:
                found = example_deal(c, {card: seat})
                assert found is not None, (card, seat)  # Layer 1 is exact
                deal = found
            where = _now(c, deal)
            assert where[card] == seat
            yield where


@given(
    st.builds(_seen, U64, U64, st.integers(0, 1_000), st.booleans(), st.integers(0, 5)),
    st.sampled_from([None, 8]),
    st.booleans(),
)
@settings(max_examples=EXAMPLES, deadline=None)
def test_r3_a_positive_table_with_the_sums_exists_on_layer_ones_support(
    seen: tuple[PlayerView, list[Event]], keep: int | None, public: bool
) -> None:
    """The average of one fitting deal per allowed entry has the hand sizes as its column
    sums, 1 as its row sums, and is positive exactly where Layer 1 allows a seat: the
    condition under which the scaling converges and its limit keeps every allowed entry."""
    view, events = seen
    c, d = _deduced(view, events, keep, public)
    deals = list(_witness(c, d))
    if not deals:
        return
    count = [[0] * len(SEATS) for _ in CARDS]
    for where in deals:
        for card, seat in where.items():
            count[card][seat] += 1
    n = len(deals)
    for card in CARDS:
        allowed = set(seats_in(d.holders[card]))
        for seat in SEATS:
            assert (count[card][seat] > 0) == (seat in allowed), (card, seat)
        if allowed:
            assert sum(count[card]) == n
    for seat in SEATS:
        assert sum(count[card][seat] for card in CARDS) == n * view.hand_sizes[seat]


def _entropy(table: list[list[float]]) -> float:
    return -sum(p * math.log(p) for row in table for p in row if p > 0)


@given(
    st.builds(_seen, U64, U64, st.integers(0, 1_000), st.booleans(), st.integers(0, 5)),
    st.data(),
)
@settings(max_examples=EXAMPLES * 5, deadline=None)
def test_k1_no_rectangle_of_allowed_entries_raises_the_entropy(
    seen: tuple[PlayerView, list[Event]], data: st.DataObject
) -> None:
    """Every move that keeps the sums is a sum of rectangles (+e at (c1, s1) and (c2, s2), -e
    at (c1, s2) and (c2, s1)) on allowed entries. At L1 each such move lowers the entropy, in
    both directions, to second order: L1 is the maximum."""
    view, events = seen
    d = solve(constraints(view, events))
    b = belief(view, d)
    rectangles = [
        (c1, c2, s1, s2)
        for c1 in CARDS
        for c2 in CARDS
        if c1 < c2
        for s1 in seats_in(d.holders[c1] & d.holders[c2])
        for s2 in seats_in(d.holders[c1] & d.holders[c2])
        if s1 < s2
    ]
    if not rectangles:
        return
    picked = data.draw(st.sampled_from(rectangles))
    c1, c2, s1, s2 = picked
    base = [list(row) for row in b.table]
    h = _entropy(base)
    step = 1e-4 * min(base[c1][s1], base[c2][s2], base[c1][s2], base[c2][s1])
    for e in (step, -step):
        moved = [list(row) for row in base]
        moved[c1][s1] += e
        moved[c2][s2] += e
        moved[c1][s2] -= e
        moved[c2][s1] -= e
        assert _entropy(moved) < h


def _complete_pieces(holders: tuple[SeatMask, ...]) -> bool:
    """Whether every connected piece of the open rows' allowed entries is complete."""
    open_rows = [frozenset(seats_in(m)) for m in holders if len(seats_in(m)) > 1]
    pieces: list[tuple[set[Seat], set[frozenset[Seat]]]] = []
    for seats in open_rows:
        joined = [p for p in pieces if p[0] & seats]
        merged: tuple[set[Seat], set[frozenset[Seat]]] = (set(seats), {seats})
        for p in joined:
            merged[0].update(p[0])
            merged[1].update(p[1])
            pieces.remove(p)
        pieces.append(merged)
    return all(len(rows) == 1 for _, rows in pieces)


@given(
    st.builds(_seen, U64, U64, st.integers(0, 1_000), st.booleans(), st.integers(0, 5)),
    st.sampled_from([None, 8, 0]),
)
@settings(max_examples=EXAMPLES * 5, deadline=None)
def test_complete_pieces_finish_in_two_passes(
    seen: tuple[PlayerView, list[Event]], keep: int | None
) -> None:
    """With every piece complete, the first column step multiplies each piece's columns to
    their targets, and every card's row in the piece then sums to the piece's targets over its
    cards, which is 1. So the second row step changes nothing and the scaling stops."""
    view, events = seen
    remembered = events if keep is None else events[-keep:] if keep else []
    d = solve(constraints(view, remembered))
    if _complete_pieces(d.holders):
        assert belief(view, d).passes <= 2


@given(
    st.lists(
        st.tuples(st.sets(st.integers(0, 5), min_size=2, max_size=6), st.integers(1, 8)),
        min_size=1,
        max_size=3,
    )
)
def test_disjoint_complete_blocks_finish_in_two_passes(
    blocks: list[tuple[set[int], int]],
) -> None:
    """The same on made-up tables: blocks of seats, each with its own cards allowed for every
    seat in the block and only those."""
    used: set[int] = set()
    holders = [0] * len(CARDS)
    sizes = [0] * len(SEATS)
    card = 0
    for seats, per_seat in blocks:
        seats = seats - used
        if len(seats) < 2:
            continue
        used |= seats
        for seat in seats:
            sizes[seat] += per_seat + seat  # unequal sizes within the block
        for _ in range(sum(per_seat + s for s in seats)):
            if card < len(CARDS):
                holders[card] = seat_mask(sorted(seats))
            card += 1
    if card > len(CARDS) or not card:
        return
    b = scale(tuple(holders), tuple(sizes))
    assert b.passes <= 2
    for seat in SEATS:
        assert abs(sum(b.p(c, seat) for c in CARDS) - sizes[seat]) <= TOLERANCE
