"""fish_rules.symmetry: the 18 seat maps, the group laws of both kinds of map, and that every
object's relabelling round-trips and composes (A1 Symmetry Plan §2, §3; docs/symmetry.md).

These tests check the module only: that each field is relabelled, permuted or left alone
consistently. Whether the engine, the views and Layer 1 commute with the maps is A1's next
tests. Positions come from replaying a prefix of a random game, under environment or website
mechanics (R.4.2, R.8.3), so every phase and record type is reached.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import permutations
from typing import get_args

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from fish_rules.action_index import NUM_ACTIONS, legal_indices
from fish_rules.cards import CARDS, SEATS, SETS, TEAMS, team_of, team_seats
from fish_rules.deduce.history import Constraints, constraints
from fish_rules.deduce.solve import Deduction, solve
from fish_rules.engine import apply
from fish_rules.events import (
    Action,
    AskEvent,
    Assign,
    AssignTimeout,
    CallEvent,
    ChoiceEvent,
    Event,
    Record,
)
from fish_rules.playout import random_game, random_website_game
from fish_rules.state import Phase, State, check_consistency, new_game
from fish_rules.symmetry import SEAT_MAPS, CardMap, SeatMap
from fish_rules.view import PlayerView, latest_event, project

U64 = st.integers(0, 2**64 - 1)

PROFILE: int = int(settings().max_examples)  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
EXAMPLES: int = min(1_000, max(100, PROFILE // 10))
"""Each example plays a game up to its cut, so the property tests over positions take a tenth
of the profile's examples, between 100 and 1,000: 100 locally and in CI, 1,000 nightly
(docs/testing.md §2)."""


@st.composite
def card_maps(draw: st.DrawFn) -> CardMap:
    sets = draw(st.permutations(range(9)))
    within = [draw(st.permutations(range(6))) for _ in range(9)]
    return CardMap(sets, within)


seat_maps = st.sampled_from(SEAT_MAPS).map(SeatMap)


@dataclass
class Position:
    """A game cut at a step, with everything the module relabels."""

    states: list[State]
    actions: list[tuple[Action, int | None]]  # with the called set, for an Assign
    records: list[Record]
    events: list[Event]
    views: list[PlayerView]
    deductions: list[Deduction]

    def objects(self) -> Iterator[tuple[object, int | None]]:
        yield from ((s, None) for s in self.states)
        yield from self.actions
        yield from ((r, None) for r in self.records)
        yield from ((v, None) for v in self.views)
        for d in self.deductions:
            yield d, None
            yield d.constraints, None
            yield from ((a, None) for a in d.constraints.at_least_one)
        yield from ((s.window, None) for s in self.states if s.window is not None)


def _position(game_seed: int, policy_seed: int, cut: int, website: bool) -> Position:
    actions = (
        random_website_game(game_seed, policy_seed, 600)[0]
        if website
        else random_game(game_seed, policy_seed)
    )
    state = new_game(game_seed)
    out = Position([state], [], [], [], [], [])
    last: Event | None = None
    for action in actions[:cut]:
        called = state.call.set_id if state.call is not None else None
        out.actions.append((action, called if isinstance(action, Assign) else None))
        state, records = apply(state, action)
        out.states.append(state)
        out.records.extend(records)
        out.events.extend(r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent))
        last = latest_event(records, last)
    out.views = [project(state, seat, last) for seat in SEATS]
    events = out.events
    out.deductions = [solve(constraints(view, events)) for view in out.views]
    out.deductions.append(solve(constraints(out.views[0], events, use_hand=False)))
    return out


positions = st.builds(_position, U64, U64, st.integers(0, 400), st.booleans())


def _map(g: CardMap | SeatMap, obj: object, set_id: int | None) -> object:
    return g.map(obj, set_id=set_id)  # type: ignore[arg-type]


# ---------------------------------------------------------------- the seat maps (§2)


SIGMA = (1, 2, 0, 4, 5, 3)
"""The clockwise step within each team (R.8.1): (0 1 2)(3 4 5)."""


def test_the_seat_maps_are_the_centraliser_of_the_priority_step() -> None:
    keeps_teams = [
        p for p in permutations(SEATS)
        if all(team_of(p[a]) == team_of(p[b]) for a in SEATS for b in SEATS
               if team_of(a) == team_of(b))
    ]  # fmt: skip
    assert len(keeps_teams) == 72
    commuting = [p for p in keeps_teams if all(p[SIGMA[s]] == SIGMA[p[s]] for s in SEATS)]
    assert sorted(commuting) == sorted(SEAT_MAPS)
    assert len(set(SEAT_MAPS)) == 18


def test_the_seat_maps_form_a_group_with_no_reflection() -> None:
    maps = [SeatMap(p) for p in SEAT_MAPS]
    for g in maps:
        assert g.inverse().compose(g) == SeatMap.identity()
        for h in maps:
            assert g.compose(h).seats in SEAT_MAPS
        # no map reverses a team's clockwise order
        for team in TEAMS:
            first = 3 * team
            images = [g.seat(first + i) for i in range(3)]
            assert SIGMA[images[0]] == images[1]
            assert SIGMA[images[1]] == images[2]
    assert sum(g.swaps_teams for g in maps) == 9


def test_only_the_18_seat_maps_are_accepted() -> None:
    with pytest.raises(ValueError, match="18 seat maps"):
        SeatMap((0, 2, 1, 3, 4, 5))  # reflects team 0
    with pytest.raises(ValueError, match="18 seat maps"):
        SeatMap((0, 1, 3, 2, 4, 5))  # splits the teams
    with pytest.raises(ValueError, match="not a team"):
        SeatMap.identity().team(2)


def test_card_maps_check_their_permutations() -> None:
    within = [range(6)] * 9
    with pytest.raises(ValueError, match="sets must be a permutation"):
        CardMap((0, 0, 2, 3, 4, 5, 6, 7, 8), within)
    with pytest.raises(ValueError, match=r"within\[3\]"):
        CardMap(range(9), [range(6)] * 3 + [(0, 1, 2, 3, 4, 4)] + [range(6)] * 5)
    with pytest.raises(ValueError, match="all 9 sets"):
        CardMap(range(9), [range(6)] * 8)
    with pytest.raises(ValueError, match="permutation"):
        CardMap((True, 0, 2, 3, 4, 5, 6, 7, 8), within)
    with pytest.raises(ValueError, match="not a card"):
        CardMap.identity().card(54)


# ---------------------------------------------------------------- group laws on the atoms


@given(card_maps(), card_maps())
def test_card_maps_form_a_group(g: CardMap, h: CardMap) -> None:
    for card in CARDS:
        assert g.compose(h).card(card) == g.card(h.card(card))
        assert g.inverse().card(g.card(card)) == card
        assert g.set_id(card // 6) == g.card(card) // 6  # sets move as wholes
    for set_id in SETS:
        assert g.compose(h).set_id(set_id) == g.set_id(h.set_id(set_id))
    assert sorted(g.card(c) for c in CARDS) == list(CARDS)
    assert g.compose(g.inverse()) == CardMap.identity()
    assert all(g.seat(s) == s for s in SEATS)
    assert all(g.team(t) == t for t in TEAMS)


@given(seat_maps, seat_maps)
def test_seat_maps_move_teams_with_their_seats(g: SeatMap, h: SeatMap) -> None:
    for seat in SEATS:
        assert g.compose(h).seat(seat) == g.seat(h.seat(seat))
        assert g.team(team_of(seat)) == team_of(g.seat(seat))
    assert all(g.card(c) == c for c in CARDS)
    assert all(g.set_id(s) == s for s in SETS)


# ---------------------------------------------------------------- every object (§3)


@given(positions, card_maps(), seat_maps)
@settings(max_examples=EXAMPLES)
def test_every_object_round_trips(p: Position, c: CardMap, s: SeatMap) -> None:
    for g in (c, s):
        for obj, set_id in p.objects():
            image = _map(g, obj, set_id)
            image_set = None if set_id is None else g.set_id(set_id)
            assert _map(g.inverse(), image, image_set) == obj


def test_a_whole_game_with_every_record_round_trips_under_every_seat_map() -> None:
    # Website game (0, 1) has a runout, a vote and a seed choice, so it holds every record type.
    p = _position(0, 1, 600, True)
    records = {type(r) for r in p.records}
    assert records == set(get_args(Record.__value__))
    card = CardMap((1, 2, 3, 4, 5, 6, 7, 8, 0), [(1, 2, 3, 4, 5, 0)] * 9)
    for g in (card, *(SeatMap(m) for m in SEAT_MAPS)):
        for obj, set_id in p.objects():
            image = _map(g, obj, set_id)
            image_set = None if set_id is None else g.set_id(set_id)
            assert _map(g.inverse(), image, image_set) == obj


@given(positions, card_maps(), card_maps(), seat_maps, seat_maps)
@settings(max_examples=EXAMPLES)
def test_every_object_composes(
    p: Position, c1: CardMap, c2: CardMap, s1: SeatMap, s2: SeatMap
) -> None:
    for g, h in ((c1, c2), (s1, s2)):
        gh = g.compose(h)  # type: ignore[arg-type]
        for obj, set_id in p.objects():
            once = _map(gh, obj, set_id)
            inner_set = None if set_id is None else h.set_id(set_id)
            assert once == _map(g, _map(h, obj, set_id), inner_set)


@given(positions, card_maps(), seat_maps)
@settings(max_examples=EXAMPLES)
def test_card_and_seat_maps_commute(p: Position, c: CardMap, s: SeatMap) -> None:
    for obj, set_id in p.objects():
        cs = _map(c, _map(s, obj, set_id), set_id)
        sc = _map(s, _map(c, obj, set_id), None if set_id is None else c.set_id(set_id))
        assert cs == sc


@given(positions, card_maps(), seat_maps)
@settings(max_examples=EXAMPLES)
def test_relabelled_states_stay_well_formed(p: Position, c: CardMap, s: SeatMap) -> None:
    for g in (c, s):
        for state in p.states:
            image = g.map(state)
            check_consistency(image)
            assert all(list(hand) == sorted(hand) for hand in image.hands)
            assert sorted(len(h) for h in image.hands) == sorted(len(h) for h in state.hands)
            assert image.score(g.team(0)) == state.score(0)
            assert (image.windows_opened, image.events, image.asks) == (
                state.windows_opened, state.events, state.asks
            )  # fmt: skip


@given(positions, card_maps(), seat_maps)
@settings(max_examples=EXAMPLES)
def test_relabelled_constraints_keep_their_order(p: Position, c: CardMap, s: SeatMap) -> None:
    for g in (c, s):
        for d in p.deductions:
            kept = g.map(d.constraints).at_least_one
            keys = [(a.seat, a.cards[0] // 6) for a in kept]
            assert keys == sorted(keys)
            assert all(list(a.cards) == sorted(a.cards) for a in kept)
            assert isinstance(g.map(d.constraints), Constraints)


# ---------------------------------------------------------------- action numbers


@given(positions, card_maps(), seat_maps)
@settings(max_examples=EXAMPLES)
@example(  # game (0, 1) in its first assignment, so an assignment's number is always relabelled
    _position(0, 1, 71, False),
    CardMap((1, 2, 3, 4, 5, 6, 7, 8, 0), [(1, 2, 3, 4, 5, 0)] * 9),
    SeatMap(SEAT_MAPS[-1]),
)
def test_action_numbers_relabel_through_decode_and_encode(
    p: Position, c: CardMap, s: SeatMap
) -> None:
    state = p.states[-1]
    called = None if state.call is None else state.call.set_id
    for g in (c, s):
        for seat in SEATS:
            for index in legal_indices(state, seat):
                image = g.map_index(seat, index, state.phase, called)
                assert 0 <= image < NUM_ACTIONS
                back_set = None if called is None else g.set_id(called)
                assert g.inverse().map_index(g.seat(seat), image, state.phase, back_set) == index


def test_an_assignment_needs_its_set() -> None:
    action = Assign(0, (0, 1, 2, 0, 1, 2))
    with pytest.raises(ValueError, match="called set"):
        SeatMap.identity().map(action)
    with pytest.raises(ValueError, match="called set"):
        SeatMap.identity().map_index(0, 181, Phase.ASSIGN)
    with pytest.raises(ValueError, match="six cards"):
        SeatMap.identity().map(Assign(0, (0, 1)), set_id=0)


def test_an_assignment_moves_its_holders_with_their_cards() -> None:
    # Reverse the cards of set 2 and swap sets 2 and 5: card 6*2 + i goes to 6*5 + (5 - i).
    sets = (0, 1, 5, 3, 4, 2, 6, 7, 8)
    within = [range(6)] * 2 + [(5, 4, 3, 2, 1, 0)] + [range(6)] * 6
    g = CardMap(sets, within)
    assert g.map(Assign(0, (0, 0, 1, 1, 2, 2)), set_id=2) == Assign(0, (2, 2, 1, 1, 0, 0))
    # A rotation of team 0 relabels the holders and leaves their order.
    s = SeatMap((1, 2, 0, 3, 4, 5))
    assert s.map(Assign(0, (0, 0, 1, 1, 2, 2)), set_id=2) == Assign(1, (1, 1, 2, 2, 0, 0))


def test_control_actions_and_counters_are_left_alone() -> None:
    g = SeatMap((4, 5, 3, 1, 2, 0))
    assert g.map(AssignTimeout()) == AssignTimeout()
    state = new_game(11)
    assert g.map(state).seed == state.seed


def test_an_unknown_object_is_refused() -> None:
    with pytest.raises(TypeError, match="cannot relabel a str"):
        SeatMap.identity().map("seat 3")  # type: ignore[type-var]


# ---------------------------------------------------------------- each field against its definition
#
# Random cuts reach an open window, an assignment or a half-finished vote only now and then, so
# game (0, 1) is also cut just after each: a declaration at step 69, the assignment at 71 and a
# partial vote at 73.
#
# Round trips and composition cannot catch a field wrongly left alone: leaving it alone is
# consistent. These check each field directly against what the map means.


def _holder(state: State, card: int) -> int | None:
    return next((seat for seat in SEATS if card in state.hands[seat]), None)


@given(positions, card_maps(), seat_maps)
@settings(max_examples=EXAMPLES)
@example(
    _position(0, 1, 74, False),
    CardMap((1, 2, 3, 4, 5, 6, 7, 8, 0), [(1, 2, 3, 4, 5, 0)] * 9),
    SeatMap(SEAT_MAPS[-1]),
)
def test_states_relabel_field_by_field(p: Position, c: CardMap, s: SeatMap) -> None:
    for g in (c, s):
        for state in p.states:
            image = g.map(state)
            for card in CARDS:
                holder = _holder(state, card)
                assert _holder(image, g.card(card)) == (None if holder is None else g.seat(holder))
            for set_id in SETS:
                scorer = state.scored_by[set_id]
                assert image.scored_by[g.set_id(set_id)] == (
                    None if scorer is None else g.team(scorer)
                )
            assert image.current == (None if state.current is None else g.seat(state.current))
            if state.window is not None:
                assert image.window is not None
                for seat in SEATS:
                    declared = state.window.declared[seat]
                    assert image.window.declared[g.seat(seat)] == (
                        None if declared is None else g.set_id(declared)
                    )
                    assert image.window.responded[g.seat(seat)] == state.window.responded[seat]
            if state.call is not None:
                assert image.call is not None
                assert (image.call.caller, image.call.set_id) == (
                    g.seat(state.call.caller), g.set_id(state.call.set_id)
                )  # fmt: skip
            if state.choice is not None:
                choice, mapped = state.choice, image.choice
                assert mapped is not None
                assert mapped.team == g.team(choice.team)
                assert list(mapped.candidates) == sorted(g.seat(x) for x in choice.candidates)
                members, new_members = team_seats(choice.team), team_seats(mapped.team)
                for slot, member in enumerate(members):
                    vote = choice.votes[slot]
                    assert mapped.votes[new_members.index(g.seat(member))] == (
                        None if vote is None else g.seat(vote)
                    )


@given(positions, card_maps(), seat_maps)
@settings(max_examples=EXAMPLES)
@example(
    _position(0, 1, 74, False),
    CardMap((1, 2, 3, 4, 5, 6, 7, 8, 0), [(1, 2, 3, 4, 5, 0)] * 9),
    SeatMap(SEAT_MAPS[-1]),
)
def test_views_relabel_field_by_field(p: Position, c: CardMap, s: SeatMap) -> None:
    for g in (c, s):
        for view in p.views:
            image = g.map(view)
            assert image.seat == g.seat(view.seat)
            assert list(image.hand) == sorted(g.card(x) for x in view.hand)
            assert all(image.hand_sizes[g.seat(x)] == view.hand_sizes[x] for x in SEATS)
            assert image.own_declaration == (
                None if view.own_declaration is None else g.set_id(view.own_declaration)
            )
            if view.choice is not None:
                assert image.choice is not None
                assert list(image.choice.candidates) == sorted(
                    g.seat(x) for x in view.choice.candidates
                )
                vote = view.choice.own_vote
                assert image.choice.own_vote == (None if vote is None else g.seat(vote))
            if isinstance(view.last_event, CallEvent):
                event, mapped = view.last_event, image.last_event
                assert isinstance(mapped, CallEvent)
                for i, card in enumerate(range(6 * event.set_id, 6 * event.set_id + 6)):
                    j = g.card(card) - 6 * mapped.set_id
                    assert mapped.holders[j] == g.seat(event.holders[i])
                    if event.assignment is not None:
                        assert mapped.assignment is not None
                        assert mapped.assignment[j] == g.seat(event.assignment[i])


@given(positions, card_maps(), seat_maps)
@settings(max_examples=EXAMPLES)
@example(
    _position(0, 1, 74, False),
    CardMap((1, 2, 3, 4, 5, 6, 7, 8, 0), [(1, 2, 3, 4, 5, 0)] * 9),
    SeatMap(SEAT_MAPS[-1]),
)
def test_layer_one_relabels_field_by_field(p: Position, c: CardMap, s: SeatMap) -> None:
    def seats_of(mask: int) -> set[int]:
        return {x for x in SEATS if mask >> x & 1}

    for g in (c, s):
        for d in p.deductions:
            image = g.map(d)
            k, mk = d.constraints, image.constraints
            for card in CARDS:
                new = g.card(card)
                assert seats_of(image.holders[new]) == {
                    g.seat(x) for x in seats_of(d.holders[card])
                }
                assert seats_of(image.anchor[new]) == {g.seat(x) for x in seats_of(d.anchor[card])}
                assert seats_of(mk.allowed[new]) == {g.seat(x) for x in seats_of(k.allowed[card])}
                moved = k.moved[card]
                assert mk.moved[new] == (None if moved is None else g.seat(moved))
                assert mk.in_play[new] == k.in_play[card]
            assert all(mk.sizes[g.seat(x)] == k.sizes[x] for x in SEATS)
            assert {(a.seat, a.cards) for a in mk.at_least_one} == {
                (g.seat(a.seat), tuple(sorted(g.card(x) for x in a.cards))) for a in k.at_least_one
            }
            for seat in SEATS:
                assert list(image.example[g.seat(seat)]) == sorted(
                    g.card(x) for x in d.example[seat]
                )
