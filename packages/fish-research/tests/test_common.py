"""Whether the public view is common knowledge (``fish_research.common``; EL1; docs/common.md).

- **The groups** against a second way of finding them, from every placement the masks allow and
  every pair of deals compared hand by hand, facts included; and their number of deals against
  Layer 2.
- **The theorem**: on every position of 3 seats and up to 6 cards in doubt, and of 4 seats and up to
  5, without facts, the deals split exactly when there is a ring, into the groups the formula gives;
  and on random positions of 5 and 6 seats made to have rings often.
- **The faster ways**: the groups' sizes without listing every deal, and links found one pair at a
  time, against the full lists.
- **One set by itself**: the groups its cards fall into, against every deal of the whole position;
  a game of full-size Fish that splits from the deal, with no set called; and one that splits in as
  few asks with two sets left.
- **Two legal games** whose deals split, one by a ring and one by facts alone, with every deal that
  could have shown the same game found by playing it through the engine.
- **What facts do**: one that splits deals no ring splits, one that leaves a ring whole, and the one
  thing they cannot do, which is split deals when some seat's hand is settled.
"""

import itertools
import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from fish_agents.layer2 import count_deals
from fish_research.common import (
    all_linked,
    counted_set,
    group_sizes,
    groups,
    in_doubt,
    linked,
    listed,
    ring,
    ring_groups,
    settled_seat,
)
from fish_research.ring import possible
from fish_rules.cards import CARDS, SEATS, Hand, set_of
from fish_rules.codec import action_from_data
from fish_rules.deduce.games import knowledge
from fish_rules.deduce.history import AtLeastOne, Constraints, seat_mask, seats_in
from fish_rules.engine import IllegalActionError, apply
from fish_rules.events import (
    Action,
    Ask,
    Assign,
    CloseWindow,
    Declare,
    OpenWindow,
    Record,
    Visibility,
    Vote,
)
from fish_rules.state import new_game

type Masks = tuple[int, ...]

ALL = 10**6


def position(
    allowed: Mapping[int, Sequence[int]], sizes: Sequence[int], *needs: AtLeastOne
) -> tuple[Constraints, Masks]:
    """The facts and, for each card, the seats some fitting deal puts it with."""
    masks = tuple(seat_mask(allowed.get(card, ())) for card in CARDS)
    c = Constraints(
        None,
        0,
        (*sizes, *[0] * (len(SEATS) - len(sizes))),
        masks,
        needs,
        (None,) * len(CARDS),
        tuple(mask > 0 for mask in masks),
    )
    found = possible(c)
    assert found is not None
    return c, found


def by_pairs(c: Constraints, found: Masks, seats: Sequence[int]) -> list[list[tuple[int, ...]]]:
    """The groups found the long way: every placement tried, and every pair of deals compared."""
    cards = [card for card in CARDS if c.allowed[card]]
    deals = [
        dict(zip(cards, where, strict=True))
        for where in itertools.product(*(seats_in(c.allowed[card]) for card in cards))
        if all(where.count(s) == c.sizes[s] for s in SEATS)
    ]
    deals = [
        d
        for d in deals
        if all(any(d[k] == need.seat for k in need.cards) for need in c.at_least_one)
    ]
    hands = [[frozenset(k for k, s in d.items() if s == seat) for seat in seats] for d in deals]
    left, out = set(range(len(deals))), list[list[tuple[int, ...]]]()
    while left:
        part, new = set[int](), {min(left)}
        while new:
            i = new.pop()
            part.add(i)
            new |= {
                j
                for j in left - part
                if any(a == b for a, b in zip(hands[i], hands[j], strict=True))
            }
        left -= part
        out.append(sorted(tuple(deals[i][card] for card in in_doubt(found)) for i in part))
    return sorted(out, key=lambda part: (-len(part), part))


@st.composite
def small(draw: st.DrawFn, facts: bool) -> tuple[Constraints, Masks, range]:
    """Up to 8 cards of four sets among 3 to 6 seats, most of them on a ring. Everything comes from
    one deal, so at least one always fits."""
    k = draw(st.integers(3, 6))
    cards = draw(st.lists(st.sampled_from(CARDS[:24]), min_size=2, max_size=8, unique=True))
    allowed: dict[int, list[int]] = {}
    truth: dict[int, int] = {}
    for card in cards:
        seat = draw(st.integers(0, k - 1))
        may = {seat, (seat + 1) % k}
        if draw(st.integers(0, 9)) == 0:
            may = set(draw(st.lists(st.integers(0, k - 1), min_size=1, max_size=3)))
        allowed[card] = sorted(may)
        truth[card] = draw(st.sampled_from(allowed[card]))
    needs: list[AtLeastOne] = []
    for card in cards if facts else ():
        if draw(st.booleans()):
            same = [x for x in cards if set_of(x) == set_of(card) and draw(st.booleans())]
            needs.append(AtLeastOne(truth[card], tuple(sorted({card, *same}))))
    sizes = [list(truth.values()).count(seat) for seat in range(k)]
    return (*position(allowed, sizes, *needs), range(k))


@given(small(facts=True))
@settings(deadline=None)
def test_the_groups_against_every_pair_of_deals(made: tuple[Constraints, Masks, range]) -> None:
    c, found, seats = made
    g = groups(c, found, ALL, seats)
    assert g is not None
    assert [sorted(part) for part in g.parts] == by_pairs(c, found, seats)
    assert sum(map(len, g.parts)) == count_deals(c)
    if settled_seat(found, seats) is not None:
        assert not g.split


@given(small(facts=False))
@settings(deadline=None)
def test_the_theorem_on_up_to_six_seats(made: tuple[Constraints, Masks, range]) -> None:
    the_theorem(*made)


def the_theorem(c: Constraints, found: Masks, seats: range) -> bool:
    g = groups(c, found, ALL, seats)
    assert g is not None
    order = ring(found, seats)
    assert g.split == (order is not None)
    if order is not None:
        assert sorted(order) == list(seats)
        assert sorted(ring_groups(c, found, order)) == sorted(map(len, g.parts))
    return g.split


@pytest.mark.parametrize(("k", "most"), [(3, 6), (4, 5)])
def test_the_theorem_on_every_small_position(k: int, most: int) -> None:
    pairs_up = [mask for mask in range(1 << k) if mask.bit_count() >= 2]
    split = whole = 0
    for n in range(1, most + 1):
        for masks in itertools.combinations_with_replacement(pairs_up, n):
            allowed = {card: seats_in(mask) for card, mask in enumerate(masks)}
            sizes = {
                tuple(where.count(s) for s in range(k))
                for where in itertools.product(*allowed.values())
            }
            for each in sorted(sizes):
                if the_theorem(*position(allowed, each), range(k)):
                    split += 1
                else:
                    whole += 1
    assert split > 0
    assert whole > split


def test_the_smallest_ring_in_fish() -> None:
    """Six cards, each with one of two neighbours round 0, 3, 1, 4, 2, 5: two deals, no step between
    them, and every hand tells its holder which."""
    order = (0, 3, 1, 4, 2, 5)
    allowed: dict[int, Sequence[int]] = {
        6 * i: sorted((order[i], order[(i + 1) % 6])) for i in range(6)
    }
    c, found = position(allowed, [1] * 6)
    assert ring(found) == order
    assert ring_groups(c, found, order) == [1, 1]
    g = groups(c, found, ALL)
    assert g is not None
    one, other = (part[0] for part in g.parts)
    assert [len(part) for part in g.parts] == [1, 1]
    assert all(a != b for a, b in zip(one, other, strict=True))
    # One more card that three seats may hold, and the two are joined.
    allowed[36], sizes = [0, 1, 2], [2, 1, 1, 1, 1, 1]
    c, found = position(allowed, sizes)
    g = groups(c, found, ALL)
    assert g is not None
    assert (g.split, ring(found)) == (False, None)


def test_a_ring_with_more_cards_has_a_group_for_each_number_that_sits_one_step_round() -> None:
    """Three seats, two cards between each pair, two cards each: none, one or both of the first pair
    are with the second seat, in 1, 8 and 1 ways."""
    allowed = {0: (0, 1), 1: (0, 1), 2: (1, 2), 3: (1, 2), 4: (0, 2), 5: (0, 2)}
    c, found = position(allowed, [2, 2, 2])
    assert ring(found, range(3)) == (0, 1, 2)
    assert ring_groups(c, found, (0, 1, 2)) == [1, 8, 1]
    # A card everyone knows takes a place in its holder's hand and changes nothing else.
    c, found = position({**allowed, 6: (1,)}, [2, 3, 2])
    assert ring_groups(c, found, (0, 1, 2)) == [1, 8, 1]


def test_what_is_not_a_ring() -> None:
    six = range(6)
    two_rings = {0: (0, 1), 1: (1, 2), 2: (0, 2), 3: (3, 4), 4: (4, 5), 5: (3, 5)}
    _, found = position(two_rings, [1] * 6)
    assert ring(found, six) is None
    _, found = position({0: (0, 1), 1: (1, 2), 2: (0, 2)}, [1, 1, 1])
    assert ring(found, range(3)) == (0, 1, 2)
    assert ring(found, range(4)) is None  # it misses a seat
    assert settled_seat(found, range(4)) == 3
    assert settled_seat(found, range(3)) is None
    # A seat whose cards everyone knows is settled, however many it has.
    _, found = position({0: (0, 1), 1: (1, 2), 2: (0, 2), 3: (3,), 4: (3,)}, [1, 1, 1, 2])
    assert settled_seat(found, range(4)) == 3
    # The right number of pairs, but one seat has three of them.
    _, found = position({0: (0, 1), 1: (0, 2), 2: (0, 3), 3: (1, 2)}, [1, 1, 1, 1])
    assert ring(found, range(4)) is None
    with pytest.raises(ValueError, match="three seats"):
        ring(found, range(2))


def test_facts_can_split_deals_no_ring_splits() -> None:
    """Seat 5 must hold one of cards 0 and 2, and one of 20 and 22. Two loops of cards pass through
    it, and together they touch every seat. Either loop alone would leave a fact unmet."""
    allowed = {0: (3, 5), 2: (4, 5), 3: (2, 3), 6: (0, 1), 11: (1, 2), 20: (0, 5), 22: (4, 5)}
    needs = [AtLeastOne(5, (0, 2)), AtLeastOne(1, (6, 11)), AtLeastOne(5, (20, 22))]
    c, found = position(allowed, [1, 1, 1, 1, 1, 2], *needs)
    g = groups(c, found, ALL)
    assert g is not None
    assert [len(part) for part in g.parts] == [1, 1]
    assert ring(found) is None
    c, found = position(allowed, [1, 1, 1, 1, 1, 2])
    g = groups(c, found, ALL)
    assert g is not None
    assert not g.split


def test_facts_can_leave_a_ring_whole() -> None:
    allowed = {1: (1, 2), 4: (1, 2), 5: (0, 1), 7: (0, 2), 12: (0, 1), 22: (0, 2)}
    needs = [AtLeastOne(1, (1, 4)), AtLeastOne(2, (1, 4))]
    c, found = position(allowed, [2, 2, 2], *needs)
    assert ring(found, range(3)) == (0, 1, 2)
    g = groups(c, found, ALL, range(3))
    assert g is not None
    assert [len(part) for part in g.parts] == [8]


def test_listing_stops_at_its_limit() -> None:
    c, found = position(dict.fromkeys(range(4), (0, 1, 2, 3)), [1, 1, 1, 1])
    assert listed(c, found, 23) is None
    assert groups(c, found, 23) is None
    assert len(listed(c, found, 24) or ()) == 24


def test_a_fact_nobody_can_meet_leaves_no_deal() -> None:
    c, found = position({0: (0, 1), 6: (0, 1), 12: (2,)}, [1, 1, 1])
    broken = Constraints(
        c.observer, c.start, c.sizes, c.allowed, (AtLeastOne(3, (12,)),), c.moved, c.in_play
    )
    assert listed(broken, found, ALL) == []


# ---------------------------------------------------------------- the faster ways


@given(small(facts=True))
@settings(deadline=None)
def test_the_sizes_without_listing_every_deal(made: tuple[Constraints, Masks, range]) -> None:
    c, found, seats = made
    if len(seats) < len(SEATS):  # a seat that holds nothing joins every deal
        assert group_sizes(c, found, ALL) == [count_deals(c)]
        return
    g = groups(c, found, ALL)
    assert g is not None
    assert group_sizes(c, found, ALL) == [len(part) for part in g.parts]


@given(small(facts=False), st.integers(1, 3))
@settings(deadline=None)
def test_the_sizes_with_many_cards_alike(made: tuple[Constraints, Masks, range], more: int) -> None:
    """Every card doubled or more, on six seats, against the theorem's groups or the whole count."""
    c, found, seats = made
    if len(seats) < len(SEATS):
        return
    extra = {24 + 6 * k + n: seats_in(c.allowed[card])
             for n, card in enumerate(in_doubt(found)[:6]) for k in range(more)}  # fmt: skip
    allowed = {card: seats_in(c.allowed[card]) for card in CARDS if c.allowed[card]} | extra
    sizes = [size + sum(may[0] == s for may in extra.values()) for s, size in enumerate(c.sizes)]
    c, found = position(allowed, sizes)
    order = ring(found)
    whole = [count_deals(c)] if order is None else sorted(ring_groups(c, found, order))[::-1]
    assert group_sizes(c, found, ALL) == whole


def test_the_sizes_stop_at_their_limit() -> None:
    allowed = {card: tuple(s for s in SEATS if s != card % 6) for card in range(12)}
    c, found = position(allowed, [2] * 6)
    assert group_sizes(c, found, ALL) == [count_deals(c)]
    assert group_sizes(c, found, 100) is None  # too many steps
    assert group_sizes(c, found, 3_000) is None  # few enough steps, too many classes
    # One class, but two steps to find it.
    allowed = {card: (0, 1, 2, 3) if card < 4 else (2, 3, 4, 5) for card in range(8)}
    c, found = position(allowed, [2, 2, 1, 1, 1, 1])
    assert group_sizes(c, found, 2) == [count_deals(c)] == [144]
    assert group_sizes(c, found, 1) is None
    c, found = position({0: (0,)}, [1])
    assert group_sizes(c, found, 1) == [1]


@st.composite
def with_a_set(draw: st.DrawFn) -> tuple[Constraints, Masks, range]:
    """A whole set and up to three cards of another, with facts about them: among 3 or 4 seats, or
    among six with one card of the set each and each seat known to hold one, which splits often.
    Everything comes from two deals of the same sizes."""
    each = draw(st.booleans())
    k = 6 if each else draw(st.integers(3, 4))
    first = [*range(6)] if each else [draw(st.integers(0, k - 1)) for _ in range(6)]
    extra = [draw(st.integers(0, k - 1)) for _ in range(draw(st.integers(0, 3)))]
    one = [*first, *extra]
    if each and draw(st.booleans()):
        other = [*first[1:], first[0], *draw(st.permutations(extra))]
    else:
        other = [*draw(st.permutations(first)), *extra] if each else draw(st.permutations(one))
    allowed = {card: sorted({a, b}) for card, (a, b) in enumerate(zip(one, other, strict=True))}
    needs: list[AtLeastOne] = []
    for card in range(len(one)):
        if each and card < 6:
            all_six = draw(st.integers(0, 3)) > 0
            some = {x for x in range(6) if x == card or all_six or draw(st.booleans())}
            needs.append(AtLeastOne(one[card], tuple(sorted(some))))
        elif draw(st.integers(0, 2)):
            same = [x for x in allowed if set_of(x) == set_of(card) and draw(st.booleans())]
            needs.append(AtLeastOne(one[card], tuple(sorted({card, *same}))))
    return (*position(allowed, [one.count(s) for s in range(k)], *needs), range(k))


@given(with_a_set())
@settings(deadline=None)
def test_one_counted_set_against_every_deal(made: tuple[Constraints, Masks, range]) -> None:
    """The set's groups are those of its cards in every fitting deal, whose counts are then all the
    same; and if it splits, so does the position."""
    c, found, seats = made
    sizes = counted_set(c, found, 0)
    if sizes is None:
        return
    doubt = in_doubt(found)
    whole = groups(c, found, ALL, seats)
    assert whole is not None
    ways = {
        tuple(
            deal[doubt.index(card)] if card in doubt else seats_in(found[card])[0]
            for card in range(6)
        )
        for part in whole.parts
        for deal in part
    }
    assert len({tuple(way.count(s) for s in seats) for way in ways}) == 1
    left, out = set(ways), list[int]()
    while left:
        part, new = set[tuple[int, ...]](), {min(left)}
        while new:
            way = new.pop()
            part.add(way)
            new |= {
                x
                for x in left - part
                if any(
                    all((a == s) == (b == s) for a, b in zip(way, x, strict=True)) for s in seats
                )
            }
        left -= part
        out.append(len(part))
    assert sorted(out, reverse=True) == sizes
    assert whole.split or len(sizes) == 1


def test_full_size_fish_can_split_from_the_deal() -> None:
    """Twelve asks in one set, all missed, in the game of seed 0. Every seat asks, so each holds one
    of the six cards; the misses leave each card two seats, in a ring. Then every seat knows the
    whole set, and no other card is any nearer to known."""
    state = new_game(0)
    asks = "3-1-7 1-5-9 5-0-8 0-3-6 3-1-10 1-5-11 5-2-7 2-4-6 4-0-10 0-4-9 4-2-11 2-3-8"
    actions = [Ask(*map(int, move.split("-"))) for move in asks.split()]  # who, whom, which card
    *_, before, after = knowledge(state, actions, None)
    assert counted_set(before.constraints, before.anchor, 1) == [4]
    assert counted_set(after.constraints, after.anchor, 1) == [1, 1]
    assert ring(after.anchor) is None  # not in the theorem's sense: 48 other cards are in doubt
    assert all(after.anchor[card] == 0b111111 for card in CARDS if set_of(card) != 1)
    assert counted_set(after.constraints, after.anchor, 0) is None


def test_the_last_two_sets_can_split_in_twelve_asks() -> None:
    """With two sets left, each of their twelve cards is asked for once: eight miss, four are found.
    That leaves a ring of cards of both sets, though neither was dealt one card to each seat."""
    holders = [int(s) for s in "311240014540"]  # of cards 0 to 11
    others = iter(range(12, 54))
    hands = [[card for card, s in enumerate(holders) if s == seat] for seat in SEATS]
    for hand in hands:
        hand += itertools.islice(others, 9 - len(hand))
    dealt = replace(new_game(0), hands=tuple(tuple(hand) for hand in hands))
    state, actions = dealt, list[Action]()

    def act(*some: Action) -> None:
        nonlocal state
        for action in some:
            state, _ = apply(state, action)
            actions.append(action)

    for n, set_id in enumerate(range(2, 9)):  # each called wrongly, by the team that does not score
        caller, voters = ((0, (3, 4, 5)), (3, (0, 1, 2)))[n % 2]
        act(OpenWindow(), Declare(caller, set_id), CloseWindow())
        true = [state.holder(card) for card in range(6 * set_id, 6 * set_id + 6)]
        act(Assign(caller, (caller,) * 5 + (caller + (true == [caller] * 6),)))
        act(*(Vote(seat, voters[2] if n == 6 else voters[0]) for seat in voters))
    asks = "5-1-8 1-4-0 4-0-11 4-2-1 2-4-2 4-0-7 0-4-4 0-4-10 0-4-9 4-1-6 1-3-3 3-0-5"
    act(*(Ask(*map(int, move.split("-"))) for move in asks.split()))  # who, whom, which card
    *_, before, after = knowledge(dealt, actions, None)
    whole = group_sizes(before.constraints, before.anchor, ALL)
    assert whole is not None
    assert len(whole) == 1
    assert group_sizes(after.constraints, after.anchor, ALL) == [2, 2]
    found = ring(after.anchor)
    assert found is not None
    assert {set_of(card) for card in in_doubt(after.anchor)} == {0, 1}
    assert all(len(set(half)) < len(SEATS) for half in (holders[:6], holders[6:]))


def hands_of(c: Constraints, found: Masks, placing: Sequence[int]) -> tuple[Hand, ...]:
    where = dict(zip(in_doubt(found), placing, strict=True))
    for card in CARDS:
        if found[card].bit_count() == 1:
            where[card] = seats_in(found[card])[0]
    return tuple(tuple(k for k in CARDS if where.get(k) == s) for s in SEATS)


@pytest.mark.parametrize("seat", SEATS)
def test_one_settled_seat_is_enough(seat: int) -> None:
    """A ring round the other five: two deals that differ in all five hands, one step apart through
    the seat that holds the same in both."""
    others = [s for s in SEATS if s != seat]
    allowed = {6 * i: sorted((others[i], others[(i + 1) % 5])) for i in range(5)}
    c, found = position(allowed, [int(s != seat) for s in SEATS])
    assert ring(found, others) is not None
    assert settled_seat(found) == seat
    assert group_sizes(c, found, ALL) == [2]
    g = groups(c, found, ALL)
    assert g is not None
    assert not g.split
    one, other = (hands_of(c, found, placing) for placing in g.parts[0])
    assert linked(c, one, other)


@given(small(facts=True))
@settings(max_examples=60, deadline=None)
def test_links_never_join_two_groups(made: tuple[Constraints, Masks, range]) -> None:
    c, found, _ = made
    g = groups(c, found, ALL)
    assert g is not None
    deals = [[hands_of(c, found, placing) for placing in part[:4]] for part in g.parts]
    for part, others in itertools.permutations(deals, 2):
        assert not linked(c, part[0], others[0])
        assert not all_linked(c, [part[0], *others])


# ---------------------------------------------------------------- two legal games


GAMES = json.loads((Path(__file__).parent / "vectors/common.json").read_text())["games"]
"""A game whose deals a ring splits, and one whose deals only the facts split. Found by a search
that steered legal asks towards cards that few seats may hold; the check below does not trust it."""


def shown(hands: Sequence[Hand], actions: Sequence[Action]) -> list[Record] | None:
    """What everyone is shown when ``actions`` are played from ``hands``; None if one is illegal."""
    state = replace(new_game(1), hands=tuple(hands))
    out: list[Record] = []
    for action in actions:
        try:
            state, records = apply(state, action)
        except IllegalActionError:
            return None
        out += [r for r in records if r.visibility is Visibility.PUBLIC]
    return out


@pytest.mark.parametrize("name", ["ring", "facts"])
def test_a_legal_game_whose_deals_split(name: str) -> None:
    """Every way to place the cards in doubt that the hand sizes allow is played through the engine.
    The ones that show everyone the same game are the deals listed, and joined hand by hand they
    fall into the same groups."""
    game = GAMES[name]
    dealt = tuple(tuple(hand) for hand in game["hands"])
    actions = [action_from_data(data) for data in game["actions"]]
    *_, d = knowledge(replace(new_game(1), hands=dealt), actions, None)
    c, found = d.constraints, d.anchor
    assert (ring(found) is not None) == (name == "ring")
    assert settled_seat(found) is None
    g = groups(c, found, ALL)
    assert g is not None
    assert [len(part) for part in g.parts] == game["groups"] == group_sizes(c, found, ALL)
    assert g.split

    seen = shown(dealt, actions)
    cards = in_doubt(found)
    room = [sum(card in hand for card in cards) for hand in dealt]
    # The ring: every one of the 6! ways. The other: the ways the seats each card may be with allow.
    may = [SEATS if name == "ring" else seats_in(found[card]) for card in cards]
    fits = {
        placing
        for placing in itertools.product(*may)
        if [placing.count(s) for s in SEATS] == room
        and shown(hands_of(c, found, placing), actions) == seen
    }
    assert fits == {placing for part in g.parts for placing in part}
    # In a group's deals nobody's hand is ever a hand from another group: each hand tells its
    # holder which group is real.
    for part, other in itertools.combinations(g.parts, 2):
        for s in SEATS:
            mine = {tuple(k for k, h in enumerate(p) if h == s) for p in part}
            assert mine.isdisjoint(tuple(k for k, h in enumerate(p) if h == s) for p in other)
        one, two = ([hands_of(c, found, placing) for placing in p] for p in (part, other))
        assert all_linked(c, one)
        assert not any(linked(c, x, y) for x in one for y in two)
        assert not all_linked(c, [*one, *two])
