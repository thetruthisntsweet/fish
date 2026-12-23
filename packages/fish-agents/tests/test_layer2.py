"""Layer 2's exact count (``fish_agents.layer2``; T5.3, D133).

- **Closed forms** at the deal: 54! / (9!)^6 deals in the public view, 45! / (9!)^5 from one
  seat, and every unseen card equally likely to be with every other seat.
- **Brute force** on small made-up constraints: the total and every card's count, with and
  without fitting deals.
- **Real positions**, for each seat and the public view, with full, last-8 and no memory: a
  card has a positive count with a seat exactly where Layer 1, which decides by maximum flow,
  says the seat may hold it; each card's counts sum to the total; and each seat's sum to its
  hand size, at the anchor and now.
- **Fixing a card**: the count of deals with a card at a seat is the count of the constraints
  with that card allowed nowhere else, computed by the forward pass alone.
- **Symmetry (A1)**: relabelling cards or seats leaves the total alone and relabels the counts.
- **C3 and L1's figure**: with nothing ruled out, a card is with seat t with chance n_t / U.
- **Whole sets**: each combination of holders of a set's six cards, against brute force and,
  on real positions, against the single-card counts it must add up to.
- **Draws**: the numbering of the deals is one-to-one on made-up positions, so a uniform number
  is a uniform deal; on real positions a numbered deal fits every fact.
- **The hands now (MMA3)**: with the whole game remembered, every placement of the cards a seat
  cannot place, matching the hand sizes now, is played from the deal it comes from through the
  engine. The placements that show the seat exactly the game it saw, and for the public view
  the ones that show everyone the same public game, are the ones Layer 2
  counts, each once, with every card's count.
"""

import itertools
import math
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import replace
from fractions import Fraction

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from fish_agents.layer2 import (
    Count,
    Deals,
    assignments,
    count,
    count_deals,
    hands_now,
    layer2,
    uniform_below,
)
from fish_rules.cards import CARDS, SEATS, SETS, Hand, set_cards, set_of, team_of
from fish_rules.deduce.history import (
    AtLeastOne,
    Constraints,
    HistoryError,
    constraints,
    seat_mask,
    seats_in,
)
from fish_rules.deduce.solve import solve
from fish_rules.engine import IllegalActionError, apply
from fish_rules.events import Action, AskEvent, CallEvent, ChoiceEvent, Event, Visibility
from fish_rules.playout import random_game, random_website_game
from fish_rules.rng import SplitMix64
from fish_rules.state import State, new_game
from fish_rules.symmetry import SEAT_MAPS, CardMap, SeatMap
from fish_rules.view import PlayerView, latest_event, project

U64 = st.integers(0, 2**64 - 1)

PROFILE: int = int(settings().max_examples)  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
EXAMPLES: int = min(200, max(20, PROFILE // 50))
"""An early position takes the count up to half a second, so tests over real positions take a
fiftieth of the profile's examples, between 20 and 200 (docs/testing.md §2)."""

# ---------------------------------------------------------------- the deal


def test_the_public_view_at_the_deal() -> None:
    r = layer2(project(new_game(2026), 0, None), (), use_hand=False)
    assert r.total == math.factorial(54) // math.factorial(9) ** 6
    for card in CARDS:
        assert r.ways(card) == (r.total // 6,) * 6


@pytest.mark.parametrize("seat", [0, 4])
def test_a_seats_view_at_the_deal(seat: int) -> None:
    view = project(new_game(2026), seat, None)
    r = layer2(view, ())
    assert r.total == math.factorial(45) // math.factorial(9) ** 5
    for card in CARDS:
        for s in SEATS:
            mine = card in view.hand
            assert r.p(card, s) == (int(s == seat) if mine else Fraction(int(s != seat), 5))


# ---------------------------------------------------------------- brute force


@st.composite
def small(draw: st.DrawFn) -> Constraints:
    """Constraints on 3 to 8 cards of the first three sets and 2 to 4 seats. The hand sizes
    come from one placement the masks allow, which the "at least one" facts may rule out, so
    some have no fitting deal."""
    seats = draw(st.lists(st.sampled_from(SEATS), min_size=2, max_size=4, unique=True))
    cards = sorted(draw(st.lists(st.sampled_from(CARDS[:18]), min_size=3, max_size=8, unique=True)))
    allowed = [0] * len(CARDS)
    sizes = [0] * len(SEATS)
    for card in cards:
        may = draw(st.lists(st.sampled_from(seats), min_size=1, max_size=4, unique=True))
        allowed[card] = seat_mask(may)
        sizes[draw(st.sampled_from(may))] += 1
    needs: list[AtLeastOne] = []
    for set_id in sorted({set_of(card) for card in cards}):
        pool = [card for card in cards if set_of(card) == set_id]
        for seat in draw(st.lists(st.sampled_from(seats), max_size=3, unique=True)):
            some = draw(st.lists(st.sampled_from(pool), min_size=1, unique=True))
            needs.append(AtLeastOne(seat, tuple(sorted(some))))
    return Constraints(
        observer=None,
        start=0,
        sizes=tuple(sizes),
        allowed=tuple(allowed),
        at_least_one=tuple(needs),
        moved=(None,) * len(CARDS),
        in_play=tuple(bool(mask) for mask in allowed),
    )


def deals(c: Constraints) -> Iterator[dict[int, int]]:
    """Every deal that fits ``c``, by trying every placement the masks allow."""
    cards = [card for card in CARDS if c.allowed[card]]
    for seats in itertools.product(*(seats_in(c.allowed[card]) for card in cards)):
        where = dict(zip(cards, seats, strict=True))
        if all(seats.count(s) == c.sizes[s] for s in SEATS) and all(
            any(where[card] == need.seat for card in need.cards) for need in c.at_least_one
        ):
            yield where


@given(small())
@settings(deadline=None)
def test_against_brute_force(c: Constraints) -> None:
    fitting = list(deals(c))
    assert count_deals(c) == len(fitting)
    if not fitting:
        with pytest.raises(HistoryError, match="no deal fits"):
            count(c)
        return
    r = count(c)
    assert r.total == len(fitting)
    for card in CARDS:
        assert r.anchor[card] == tuple(
            sum(where.get(card) == s for where in fitting) for s in SEATS
        )


def _made_up(
    allowed: Mapping[int, Sequence[int]], sizes: Sequence[int], *needs: AtLeastOne
) -> Constraints:
    masks = tuple(seat_mask(allowed.get(card, [])) for card in CARDS)
    return Constraints(
        None, 0, tuple(sizes), masks, needs, (None,) * len(CARDS), tuple(m > 0 for m in masks)
    )


def test_constraints_no_deal_fits() -> None:
    """Too many known cards for a hand; and sizes that fit until a set's end rules them out."""
    crowded = _made_up({0: [1], 1: [1]}, (1, 1, 0, 0, 0, 0))
    torn = _made_up({0: [0, 1]}, (1, 0, 0, 0, 0, 0), AtLeastOne(1, (0,)))
    for c in (crowded, torn):
        assert count_deals(c) == 0
        for answer in (count, Deals, lambda c: assignments(c, 0)):
            with pytest.raises(HistoryError, match="no deal fits"):
                answer(c)


def test_a_known_card_can_meet_a_constraint() -> None:
    """Seat 0 is known to hold card 0, which is one of the two it must hold one of, so card 1
    is free; without card 0's help it would have to be card 1."""
    met = _made_up({0: [0], 1: [0, 1], 2: [0, 1]}, (2, 1, 0, 0, 0, 0), AtLeastOne(0, (0, 1)))
    assert count(met).anchor[1][:2] == (1, 1)
    unmet = _made_up({0: [0], 1: [0, 1], 2: [0, 1]}, (2, 1, 0, 0, 0, 0), AtLeastOne(0, (1,)))
    assert count(unmet).anchor[1][:2] == (1, 0)


def test_cards_nothing_tells_apart_are_placed_together() -> None:
    """Cards 12 to 16 may go to seats 0, 1 and 2 and meet no constraint, so ``count`` places
    them with a multinomial coefficient. Beside them: cards for seats 0 and 3 only, one of them
    seat 3's constraint, so some states leave seat 3 a place the five cannot fill."""
    c = _made_up(
        dict.fromkeys(range(12, 17), (0, 1, 2)) | dict.fromkeys((0, 1, 2), (0, 3)),
        (3, 2, 1, 2, 0, 0),
        AtLeastOne(3, (0, 1)),
    )
    fitting = list(deals(c))
    r = count(c)
    assert r.total == len(fitting) == count_deals(c)
    for card in CARDS:
        assert r.anchor[card] == tuple(sum(w.get(card) == s for w in fitting) for s in SEATS)


def test_with_nothing_ruled_out_a_card_is_with_seat_t_with_chance_n_t_over_u() -> None:
    sizes = (3, 0, 5, 1, 0, 3)
    r = count(_made_up({card: [0, 2, 3, 5] for card in range(12)}, sizes))
    assert r.total == math.factorial(12) // math.prod(map(math.factorial, sizes))
    for card in range(12):
        assert [r.p(card, s) for s in SEATS] == [Fraction(n, 12) for n in sizes]


# ---------------------------------------------------------------- real positions


def _seen(
    game_seed: int, policy_seed: int, cut: int, website: bool
) -> tuple[State, Event | None, list[Event]]:
    """The state after ``cut`` actions, its most recent event and every event so far."""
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
    return state, last, events


seen = st.builds(_seen, U64, U64, st.integers(0, 1_000), st.booleans())
memory = st.sampled_from([None, 8, 0])


def _remembered(events: list[Event], keep: int | None) -> list[Event]:
    return events if keep is None else events[-keep:] if keep else []


def _check(state: State, view: PlayerView, events: list[Event], use_hand: bool) -> None:
    c = constraints(view, events, use_hand=use_hand)
    r = count(c)
    d = solve(c)
    for card in CARDS:
        for s in SEATS:
            assert (r.anchor[card][s] > 0) == bool(d.anchor[card] >> s & 1), (card, s)
            assert (r.ways(card)[s] > 0) == bool(d.holders[card] >> s & 1), (card, s)
        assert sum(r.anchor[card]) == (r.total if c.allowed[card] else 0)
        assert sum(r.ways(card)) == (r.total if c.in_play[card] else 0)
    for s in SEATS:
        assert sum(r.anchor[card][s] for card in CARDS) == c.sizes[s] * r.total
        assert sum(r.ways(card)[s] for card in CARDS) == view.hand_sizes[s] * r.total
        assert all(r.p(card, s) > 0 for card in state.hands[s])  # the truth always fits


@given(seen, st.sampled_from(SEATS), memory)
@settings(max_examples=EXAMPLES, deadline=None)
def test_a_seats_view_agrees_with_layer_1_and_the_hand_sizes(
    seen: tuple[State, Event | None, list[Event]], seat: int, keep: int | None
) -> None:
    state, last, events = seen
    _check(state, project(state, seat, last), _remembered(events, keep), True)


@pytest.mark.parametrize(("seed", "cut", "keep"), [(1, 45, None), (2, 90, None), (3, 60, 8)])
def test_the_public_view_agrees_with_layer_1_and_the_hand_sizes(
    seed: int, cut: int, keep: int | None
) -> None:
    """The public view is the costliest to count, so a few fixed positions."""
    state, last, events = _seen(seed, seed + 100, cut, False)
    _check(state, project(state, 0, last), _remembered(events, keep), False)


@given(seen, st.sampled_from(SEATS), memory, st.data())
@settings(max_examples=EXAMPLES, deadline=None)
def test_a_cards_count_is_the_count_with_the_card_fixed_there(
    seen: tuple[State, Event | None, list[Event]], seat: int, keep: int | None, data: st.DataObject
) -> None:
    state, last, events = seen
    c = constraints(project(state, seat, last), _remembered(events, keep))
    r = count(c)
    assert count_deals(c) == r.total
    open_cards = [card for card in CARDS if len(seats_in(c.allowed[card])) > 1]
    if not open_cards:
        return
    card = data.draw(st.sampled_from(open_cards))
    s = data.draw(st.sampled_from(seats_in(c.allowed[card])))
    only_there = tuple(1 << s if k == card else mask for k, mask in enumerate(c.allowed))
    assert count_deals(replace(c, allowed=only_there)) == r.anchor[card][s]


# ---------------------------------------------------------------- symmetry (A1)


@st.composite
def card_maps(draw: st.DrawFn) -> CardMap:
    sets = draw(st.permutations(range(9)))
    return CardMap(sets, [draw(st.permutations(range(6))) for _ in range(9)])


maps = st.one_of(card_maps(), st.sampled_from(SEAT_MAPS).map(SeatMap))


def _relabelled(r: Count, image: Count, g: CardMap | SeatMap) -> None:
    assert image.total == r.total
    for card in CARDS:
        for s in SEATS:
            assert image.anchor[g.card(card)][g.seat(s)] == r.anchor[card][s]
            assert image.ways(g.card(card))[g.seat(s)] == r.ways(card)[s]


@given(seen, st.sampled_from(SEATS), memory, maps)
@settings(max_examples=EXAMPLES, deadline=None)
def test_relabelling_relabels_the_count(
    seen: tuple[State, Event | None, list[Event]],
    seat: int,
    keep: int | None,
    g: CardMap | SeatMap,
) -> None:
    """The count takes cards in card order, set by set, so a relabelled position is counted
    in another order through other states, and must still give the relabelled answer."""
    state, last, events = seen
    view, remembered = project(state, seat, last), _remembered(events, keep)
    _relabelled(layer2(view, remembered), layer2(g.map(view), [g.map(e) for e in remembered]), g)


def test_cards_that_moved_are_where_they_went() -> None:
    """After a hit, the anchor has the card with the seat that lost it, and now it is with the
    asker."""
    state, last = new_game(7), None
    events: list[Event] = []
    for action in random_game(7, 8):
        state, records = apply(state, action)
        last = latest_event(records, last)
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
        if isinstance(last, AskEvent) and last.success:
            break
    assert isinstance(last, AskEvent)
    watcher = next(s for s in SEATS if s not in (last.asker, last.target))
    r = layer2(project(state, watcher, last), events)
    assert r.anchor[last.card][last.target] == r.total
    assert r.p(last.card, last.asker) == 1


# ---------------------------------------------------------------- whole sets


@given(small(), st.integers(0, 2))
@settings(deadline=None)
def test_assignments_against_brute_force(c: Constraints, set_id: int) -> None:
    """The first three sets hold every made-up card; a card not in the position has no holder,
    so the sets are cut to the cards that are."""
    fitting = list(deals(c))
    if not fitting:
        with pytest.raises(HistoryError, match="no deal fits"):
            assignments(c, set_id)
        return
    brute: dict[tuple[int, ...], int] = {}
    for where in fitting:
        key = tuple(where.get(card, -1) for card in set_cards(set_id))
        brute[key] = brute.get(key, 0) + 1
    found = assignments(c, set_id)
    if c.in_play[set_cards(set_id)[0]]:
        assert found == brute
    else:
        assert found == {}


@given(seen, st.sampled_from(SEATS), memory, st.sampled_from(SETS))
@settings(max_examples=EXAMPLES, deadline=None)
def test_assignments_add_up_to_the_single_card_counts(
    seen: tuple[State, Event | None, list[Event]], seat: int, keep: int | None, set_id: int
) -> None:
    state, last, events = seen
    c = constraints(project(state, seat, last), _remembered(events, keep))
    r = count(c)
    found = assignments(c, set_id)
    if state.scored_by[set_id] is not None:
        assert found == {}
        return
    assert sum(found.values()) == r.total
    for i, card in enumerate(set_cards(set_id)):
        for s in SEATS:
            assert sum(n for key, n in found.items() if key[i] == s) == r.ways(card)[s]
    truth = tuple(next(s for s in SEATS if card in state.hands[s]) for card in set_cards(set_id))
    assert found[truth] > 0


def test_a_team_is_dealt_a_whole_set_as_often_as_c3_says() -> None:
    """In the public view at the deal, a given team holds a given set with chance 506 / 44,149
    (docs/baselines.md), which no single card's chances can give."""
    c = constraints(project(new_game(5), 0, None), (), use_hand=False)
    found = assignments(c, 4)
    ours = sum(n for key, n in found.items() if all(team_of(s) == 0 for s in key))
    assert Fraction(ours, sum(found.values())) == Fraction(506, 44_149)


# ---------------------------------------------------------------- draws


CROWDED = _made_up(
    {card: [0, 1, 2] for card in (0, 1, 6, 7, 8, 12, 13)},
    (3, 2, 2, 0, 0, 0),
    AtLeastOne(0, (6, 7)),
    AtLeastOne(1, (7, 8)),
    AtLeastOne(0, (12, 13)),
)
"""Two cards of a set can each meet one constraint, for seats that also take cards from earlier
sets: random small positions seldom have that, and reading a deal back depends on it."""


@given(small())
@example(CROWDED)
@settings(deadline=None)
def test_the_deals_are_numbered_one_to_one(c: Constraints) -> None:
    fitting = list(deals(c))
    if not fitting:
        with pytest.raises(HistoryError, match="no deal fits"):
            Deals(c)
        return
    d = Deals(c)
    assert d.total == len(fitting)
    numbered = [d.nth(i) for i in range(d.total)]
    as_hands = {
        tuple(tuple(card for card, s in where.items() if s == seat) for seat in SEATS)
        for where in fitting
    }
    assert len(set(numbered)) == d.total
    assert set(numbered) == as_hands
    for outside in (-1, d.total):
        with pytest.raises(IndexError):
            d.nth(outside)


@given(seen, st.sampled_from(SEATS), memory, U64)
@settings(max_examples=EXAMPLES, deadline=None)
def test_a_drawn_deal_fits_every_fact(
    seen: tuple[State, Event | None, list[Event]], seat: int, keep: int | None, draw_seed: int
) -> None:
    state, last, events = seen
    view = project(state, seat, last)
    c = constraints(view, _remembered(events, keep))
    d = Deals(c)
    rng = SplitMix64(draw_seed)
    for deal in (d.nth(0), d.nth(d.total - 1), d.draw(rng), d.draw(rng)):
        assert tuple(map(len, deal)) == c.sizes
        assert all(c.allowed[card] >> s & 1 for s in SEATS for card in deal[s])
        assert all(set(need.cards) & set(deal[need.seat]) for need in c.at_least_one)
        now = hands_now(c, deal)
        assert tuple(map(len, now)) == view.hand_sizes
        assert now[seat] == tuple(sorted(view.hand))


class _Scripted(SplitMix64):
    """A generator whose outputs are given."""

    __slots__ = ("_outputs",)

    def __init__(self, *outputs: int) -> None:
        super().__init__(0)
        self._outputs = list(outputs)

    def next_u64(self) -> int:
        return self._outputs.pop(0)


def test_uniform_below() -> None:
    for n in (1, 2, 54, 2**63 + 1, 2**64):
        assert uniform_below(SplitMix64(n), n) == SplitMix64(n).below(n)
    big = 2**64 + 1  # two outputs; 2**128 - 1 = big * (2**64 - 1), so only 0 is turned away
    assert uniform_below(_Scripted(3, 5), big) == ((3 << 64) + 5) % big
    assert uniform_below(_Scripted(0, 0, 0, 7), big) == 7
    with pytest.raises(ValueError, match="at least 1"):
        uniform_below(SplitMix64(0), 0)


# ---------------------------------------------------------------- the hands now (MMA3)


def _placements(cards: Sequence[int], room: tuple[int, ...]) -> Iterator[dict[int, int]]:
    """Every way to give ``cards`` to seats with exactly ``room`` places."""
    if not cards:
        yield {}
        return
    for s in SEATS:
        if room[s]:
            less = tuple(n - (t == s) for t, n in enumerate(room))
            for rest in _placements(cards[1:], less):
                yield {cards[0]: s, **rest}


def _dealt_from(now: dict[int, int], events: Sequence[Event]) -> tuple[Hand, ...]:
    """The deal behind the placement ``now`` of the cards in play, undoing every event."""
    where = dict(now)
    for e in reversed(events):
        if isinstance(e, AskEvent) and e.success:
            where[e.card] = e.target
        elif isinstance(e, CallEvent):
            where.update(zip(set_cards(e.set_id), e.holders, strict=True))
    return tuple(tuple(card for card in CARDS if where[card] == s) for s in SEATS)


def _shows(
    seed: int, deal: tuple[Hand, ...], actions: Sequence[Action], seat: int | None
) -> list[object] | None:
    """What ``seat`` is shown when ``actions`` are played from ``deal``: its view and the
    public records after each; None if an action is illegal. With no ``seat``, what everyone
    is shown: the public records and the hand sizes."""
    state, last = replace(new_game(seed), hands=deal), None
    out: list[object] = [] if seat is None else [project(state, seat, last)]
    for action in actions:
        try:
            state, records = apply(state, action)
        except IllegalActionError:
            return None
        last = latest_event(records, last)
        out.append(tuple(r for r in records if r.visibility is Visibility.PUBLIC))
        out.append(tuple(map(len, state.hands)) if seat is None else project(state, seat, last))
    return out


@pytest.mark.parametrize(
    ("seed", "public"),
    [*((s, False) for s in (5, 14, 19, 24, 46, 53)), *((s, True) for s in (2, 14, 16, 46, 61, 77))],
)
def test_layer_2_counts_the_hands_now_that_the_rules_allow_each_once(
    seed: int, public: bool
) -> None:
    """Layer 2 counts deals at the anchor from Layer 1's list of facts. Here the engine is the
    judge instead: of all placements now that match the hand sizes and what is publicly known
    of the cards that moved, the ones from which the whole game replays as the seat saw it are
    as many as Layer 2's total, and put each card with each seat as often as its counts say.
    ``public`` asks the same of what everyone sees, the reference RQ2's leakage uses. The games
    are ones where, once few enough placements are left to try, the rules allow some and not
    others."""
    actions = random_game(seed, seed + 50)
    seat = None if public else seed % 6
    played: list[Action] = []
    state, last = new_game(seed), None
    events: list[Event] = []
    possible = math.inf
    placed: dict[int, int] = {}
    unplaced: list[int] = []
    room = (0,) * len(SEATS)
    for action in actions:
        played.append(action)
        state, records = apply(state, action)
        last = latest_event(records, last)
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
        placed = {} if seat is None else dict.fromkeys(state.hands[seat], seat)
        for e in events:
            if isinstance(e, AskEvent) and e.success and state.scored_by[set_of(e.card)] is None:
                placed[e.card] = e.asker
        unplaced = [card for hand in state.hands for card in hand if card not in placed]
        room = tuple(len(h) - list(placed.values()).count(s) for s, h in enumerate(state.hands))
        possible = math.factorial(len(unplaced)) // math.prod(map(math.factorial, room))
        if possible <= 2_500:
            break
    seen_by_seat = _shows(seed, new_game(seed).hands, played, seat)
    kept = [
        now
        for rest in _placements(sorted(unplaced), room)
        if _shows(seed, _dealt_from(now := placed | rest, events), played, seat) == seen_by_seat
    ]
    assert 1 < len(kept) < possible
    r = layer2(project(state, seat or 0, last), events, use_hand=not public)
    assert r.total == len(kept)
    for card in CARDS:
        assert r.ways(card) == tuple(sum(now.get(card) == s for now in kept) for s in SEATS)
