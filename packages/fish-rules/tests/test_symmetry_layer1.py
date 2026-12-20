"""Layer 1 and the golden games under relabelling (A1 Symmetry Plan §4, §7; docs/symmetry.md).

Layer 1 (``fish_rules.deduce``) makes no draws, so it should commute exactly with card maps and
with all 18 seat maps: the constraints from a relabelled view and relabelled events are the
relabelled constraints, for every seat's view and the public one (R.2.2, R.2.5), with full
memory, the last 8 events, or none. Of the solver's deduction, the possible holders and the
anchor must relabel exactly. Its example deal is one particular max-flow solution, so it need
not; it must only still fit the relabelled constraints.

The golden games (docs/determinism.md §8) are replayed from a relabelled start with every
action relabelled, under card maps: the states and records must match step for step (R.10.2).
"""

import json
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from fish_rules.cards import SEATS, Card, Seat
from fish_rules.codec import action_from_data
from fish_rules.deduce.history import Constraints, constraints
from fish_rules.deduce.solve import Deduction, example_deal, solve
from fish_rules.engine import apply
from fish_rules.events import Action, AskEvent, Assign, CallEvent, ChoiceEvent, Event
from fish_rules.playout import random_game, random_website_game
from fish_rules.state import new_game
from fish_rules.symmetry import SEAT_MAPS, CardMap, SeatMap
from fish_rules.view import PlayerView, latest_event, project

U64 = st.integers(0, 2**64 - 1)

PROFILE: int = int(settings().max_examples)  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
EXAMPLES: int = min(1_000, max(100, PROFILE // 10))
"""Each example plays a game up to its cut, so the property tests over positions take a tenth
of the profile's examples, between 100 and 1,000: 100 locally and in CI, 1,000 nightly
(docs/testing.md §2)."""

SHIFT = CardMap((1, 2, 3, 4, 5, 6, 7, 8, 0), [(1, 2, 3, 4, 5, 0)] * 9)
REVERSE_RANKS = CardMap(range(9), [(5, 4, 3, 2, 1, 0)] * 8 + [(0, 1, 2, 3, 4, 5)])


@st.composite
def card_maps(draw: st.DrawFn) -> CardMap:
    sets = draw(st.permutations(range(9)))
    within = [draw(st.permutations(range(6))) for _ in range(9)]
    return CardMap(sets, within)


maps = st.one_of(card_maps(), st.sampled_from(SEAT_MAPS).map(SeatMap))
"""Either kind of map: Layer 1 should commute with both exactly."""

MEMORY = (None, 8, 0)
"""How many events each observer remembers: all of them, the last 8, or none."""


def _seen(
    game_seed: int, policy_seed: int, cut: int, website: bool
) -> tuple[list[PlayerView], list[Event]]:
    """Every seat's view of the game after ``cut`` actions, and all the events so far."""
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
    return [project(state, seat, last) for seat in SEATS], events


seen = st.builds(_seen, U64, U64, st.integers(0, 1_000), st.booleans())


def _remembered(events: list[Event], keep: int | None) -> list[Event]:
    return events if keep is None else events[-keep:] if keep else []


def fits(c: Constraints, example: tuple[tuple[Card, ...], ...]) -> bool:
    """Whether ``example`` is a deal at the anchor that fits ``c``: Layer 1 finds a deal with
    every card fixed where the example puts it, and it is the example."""
    fixed = {card: seat for seat, hand in enumerate(example) for card in hand}
    return example_deal(c, fixed) == tuple(tuple(sorted(hand)) for hand in example)


def _check(g: CardMap | SeatMap, view: PlayerView, events: list[Event], use_hand: bool) -> None:
    c = constraints(view, events, use_hand=use_hand)
    mapped = constraints(g.map(view), [g.map(e) for e in events], use_hand=use_hand)
    assert mapped == g.map(c)
    d, image = solve(c), solve(mapped)
    expected: Deduction = g.map(d)
    assert image.holders == expected.holders
    assert image.anchor == expected.anchor
    assert fits(c, d.example)
    assert fits(mapped, image.example)
    assert fits(mapped, expected.example)


@given(seen, maps)
@settings(max_examples=EXAMPLES, deadline=None)
def test_layer_one_relabels_exactly(
    seen: tuple[list[PlayerView], list[Event]], g: CardMap | SeatMap
) -> None:
    """For every seat's view and the public view (R.2.2), with full memory, the last 8 events
    and none: the constraints relabel exactly; the possible holders now and at the anchor
    relabel exactly; and the relabelled example deal still fits the relabelled constraints,
    as does the one Layer 1 finds for them. Asks (R.3.2), calls and their reveals (R.4.4,
    R.2.3) and choices (R.5) are all events Layer 1 reads."""
    views, events = seen
    for keep in MEMORY:
        remembered = _remembered(events, keep)
        for view in views:
            _check(g, view, remembered, use_hand=True)
        _check(g, views[0], remembered, use_hand=False)


def test_a_relabelled_example_need_not_be_the_one_layer_one_finds() -> None:
    """The example deal is a convention, one particular max-flow solution: under some map the
    relabelled example differs from the example Layer 1 finds for the relabelled constraints,
    which is why the tests check only that both fit."""
    views, events = _seen(0, 1, 72, False)
    differs = False
    for g in (SHIFT, REVERSE_RANKS, *(SeatMap(p) for p in SEAT_MAPS)):
        for view in views:
            d = solve(constraints(view, events))
            image = solve(constraints(g.map(view), [g.map(e) for e in events]))
            differs = differs or g.map(d).example != image.example
    assert differs


def test_an_example_that_breaks_a_constraint_does_not_fit() -> None:
    """``fits`` can say no: moving one card of the example to a seat it may not be in."""
    views, events = _seen(0, 1, 72, False)
    d = solve(constraints(views[0], events))
    hands = [list(hand) for hand in d.example]
    card = hands[0][0]
    other: Seat = next(s for s in SEATS if not d.constraints.allowed[card] >> s & 1)
    hands[0].remove(card)
    hands[other].append(card)
    assert not fits(d.constraints, tuple(tuple(sorted(h)) for h in hands))


# ---------------------------------------------------------------- the golden games (§7)


GOLDEN = sorted((Path(__file__).parent / "golden").glob("*.json"))


@pytest.mark.parametrize("g", [SHIFT, REVERSE_RANKS], ids=["shift", "reverse-ranks"])
@pytest.mark.parametrize("path", GOLDEN, ids=lambda p: p.stem)
def test_r10_2_golden_games_replay_relabelled_under_card_maps(path: Path, g: CardMap) -> None:
    """R.10.2: each golden game, replayed from g·new_game(seed) with every action relabelled,
    gives the relabelled state and records after every action. States are compared, not the
    stored hashes, which any map changes. Under seat maps a replay diverges at the first step a
    draw decides, so this is for card maps only."""
    game = json.loads(path.read_text(encoding="utf-8"))
    actions: list[Action] = [action_from_data(data) for data in game["actions"]]
    state = new_game(int(game["seed"]))
    image = g.map(state)
    for action in actions:
        called = state.call.set_id if isinstance(action, Assign) and state.call else None
        state, records = apply(state, action)
        image, mapped = apply(image, g.map(action, set_id=called))
        assert image == g.map(state)
        assert mapped == tuple(g.map(r) for r in records)
    assert (
        image.winner()
        == state.winner()
        == (None if game["winner"] is None else int(game["winner"]))
    )
