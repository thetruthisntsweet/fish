"""The engine and the views commute with card maps, exactly (A1 Symmetry Plan §2, §4, §7;
docs/symmetry.md).

A card map shuffles the nine sets and the six cards within each set. The rules ask only which
set a card is in and who holds it (R.3.2, R.4.1, R.4.4, R.4.6), and the seeded draws after the
deal pick only seats, so for a fixed seed relabelling the cards of a state and of an action
gives exactly the relabelled next state and records. Positions are random games cut at a drawn
step, under environment and website mechanics (R.4.2, R.8.3), with game (0, 1) also cut in
every phase so shrinking never loses the rare ones.

Seat maps are A1's next tests: they are exact only at steps no seeded draw decides (R.8.1).
"""

from collections.abc import Callable
from dataclasses import dataclass

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from fish_rules.cards import SEATS, SETS, TEAMS, set_cards, team_of
from fish_rules.engine import (
    IllegalActionError,
    apply,
    legal_actions,
    press_is_stale,
)
from fish_rules.events import (
    Action,
    Assign,
    AssignTimeout,
    ChoiceTimeout,
    CloseWindow,
    Event,
    OpenWindow,
    Record,
)
from fish_rules.playout import random_game, random_website_game
from fish_rules.state import Phase, State, check_consistency, new_game, state_hash
from fish_rules.symmetry import CardMap
from fish_rules.view import latest_event, project

U64 = st.integers(0, 2**64 - 1)

PROFILE: int = int(settings().max_examples)  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
EXAMPLES: int = min(1_000, max(100, PROFILE // 10))
"""Each example plays a game up to its cut, so the property tests over positions take a tenth
of the profile's examples, between 100 and 1,000: 100 locally and in CI, 1,000 nightly
(docs/testing.md §2)."""
GAMES: int = min(100, max(10, PROFILE // 20))
"""Whole games: 10 locally, 50 in CI, 100 nightly."""

IDENTITY_WITHIN: tuple[int, ...] = (0, 1, 2, 3, 4, 5)
REVERSE_RANKS = CardMap(range(9), [(5, 4, 3, 2, 1, 0)] * 8 + [IDENTITY_WITHIN])
"""Reverses the ranks inside sets 0-7 and leaves the 9th set alone: the map GT5 relies on."""

SHIFT = CardMap((1, 2, 3, 4, 5, 6, 7, 8, 0), [(1, 2, 3, 4, 5, 0)] * 9)
"""Moves every set and every card within it: fixes no card."""


@st.composite
def card_maps(draw: st.DrawFn) -> CardMap:
    sets = draw(st.permutations(range(9)))
    within = [draw(st.permutations(range(6))) for _ in range(9)]
    return CardMap(sets, within)


# ---------------------------------------------------------------- positions


@dataclass(frozen=True)
class Cut:
    """A game cut after ``len(actions)`` actions."""

    state: State
    last: Event | None
    records: tuple[Record, ...]


def _actions(game_seed: int, policy_seed: int, website: bool) -> tuple[Action, ...]:
    if website:
        return random_website_game(game_seed, policy_seed, 1_000)[0]
    return random_game(game_seed, policy_seed)


def _can_score(state: State) -> bool:
    """An assignment the caller can get right: its team holds the whole called set (R.4.4)."""
    if state.phase is not Phase.ASSIGN or state.call is None:
        return False
    team = team_of(state.call.caller)
    holders = [state.holder(card) for card in set_cards(state.call.set_id)]
    return all(h is not None and team_of(h) == team for h in holders)


def _cut(
    game_seed: int, policy_seed: int, cut: int, website: bool, to_assignment: bool = False
) -> Cut:
    """The game after ``cut`` actions, or, with ``to_assignment``, at the first assignment
    from there on that the caller can get right, if the game reaches one."""
    state = new_game(game_seed)
    last: Event | None = None
    records: list[Record] = []
    for done, action in enumerate(_actions(game_seed, policy_seed, website)):
        if done >= cut and (not to_assignment or _can_score(state)):
            break
        state, new = apply(state, action)
        records.extend(new)
        last = latest_event(new, last)
    return Cut(state, last, tuple(records))


cuts = st.builds(_cut, U64, U64, st.integers(0, 1_000), st.booleans(), st.booleans())
"""Half the cuts run on to the next assignment the caller can get right: a correct call is
where a set scores for the caller's team (R.4.4), and a cut drawn uniformly rarely lands there."""


def every_phase[F: Callable[..., None]](test: F) -> F:
    """Game (0, 1) cut once in each phase: environment turn, window, assignment, vote, the
    caller's own choice (R.5.1) and the end; website run-out (R.6.2) and a window opened by a
    Call press (R.8.3). Each with SHIFT, and the window and the vote with REVERSE_RANKS too."""
    for cut, g in (
        (_cut(0, 1, 0, False), SHIFT),
        (_cut(0, 1, 1, False), SHIFT),
        (_cut(0, 1, 1, False), REVERSE_RANKS),
        (_cut(0, 1, 71, False), SHIFT),
        (_cut(0, 1, 72, False), SHIFT),
        (_cut(0, 1, 72, False), REVERSE_RANKS),
        (_cut(0, 1, 664, False), SHIFT),
        (_cut(0, 1, 1_000, False), SHIFT),
        (_cut(0, 1, 5, True), SHIFT),
        (_cut(0, 1, 59, True), SHIFT),
    ):
        test = example(cut, g)(test)
    return test


def _called(state: State) -> int | None:
    """The set an Assign in ``state`` is for: its pending call's."""
    return None if state.call is None else state.call.set_id


def _step(state: State, action: Action) -> tuple[State, tuple[Record, ...]] | None:
    try:
        return apply(state, action)
    except IllegalActionError:
        return None


def _commutes(g: CardMap, state: State, action: Action) -> None:
    """apply(g·S, g·a) is g·apply(S, a); an action refused in S is refused in g·S."""
    mapped_action = g.map(action, set_id=_called(state) if isinstance(action, Assign) else None)
    before, after = _step(state, action), _step(g.map(state), mapped_action)
    if before is None:
        assert after is None
        return
    assert after is not None
    assert after[0] == g.map(before[0])
    assert after[1] == tuple(g.map(r) for r in before[1])


CONTROLS: tuple[Action, ...] = (OpenWindow(), CloseWindow(), AssignTimeout(), ChoiceTimeout())


# ---------------------------------------------------------------- the engine (§4)


@given(cuts, card_maps())
@every_phase
@settings(max_examples=EXAMPLES, deadline=None)
def test_legal_actions_relabel_under_card_maps(cut: Cut, g: CardMap) -> None:
    """legal_actions(g·S, s) is g applied to legal_actions(S, s), compared as sets: asks
    (R.3.2), calls on sets in play (R.4.1, R.4.6), declarations and passes (R.4.3),
    assignments (R.4.4) and the after-call choice and vote (R.5.1, R.5.2)."""
    state, image = cut.state, g.map(cut.state)
    called = _called(state)
    for seat in SEATS:
        listed = legal_actions(state, seat)
        assert set(legal_actions(image, seat)) == {
            g.map(a, set_id=called if isinstance(a, Assign) else None) for a in listed
        }


@given(cuts, card_maps())
@every_phase
@settings(max_examples=EXAMPLES, deadline=None)
def test_every_step_relabels_under_card_maps(cut: Cut, g: CardMap) -> None:
    """For every legal seat action and every control action, applying the relabelled action to
    the relabelled state gives the relabelled next state and records, and a control action
    refused in S is refused in g·S: asks (R.3.2, R.3.3), windows (R.4.2, R.4.3, R.8.3), calls
    and their scoring (R.4.4, R.4.5), choices (R.5.1, R.5.2), run-out (R.6.2), the end
    (R.7.1, R.7.2) and the website's timeouts (R.8.5)."""
    for seat in SEATS:
        for action in legal_actions(cut.state, seat):
            _commutes(g, cut.state, action)
    for action in CONTROLS:
        _commutes(g, cut.state, action)


scorable_cuts = st.builds(_cut, U64, U64, st.integers(0, 1_000), st.booleans(), st.just(True))
"""Cuts at an assignment the caller can get right; games that never reach one are dropped."""


@given(scorable_cuts.filter(lambda cut: _can_score(cut.state)), card_maps())
@settings(max_examples=EXAMPLES, deadline=None)
def test_a_correct_call_scores_alike_whichever_set_it_becomes(cut: Cut, g: CardMap) -> None:
    """R.4.4, R.4.5: a correct call scores for the caller's team and a wrong or timed-out one
    for the other team, whatever the set. The called set is sent to each of the nine sets in
    turn, so every correct call drawn is checked against every set, the 9th included."""
    state = cut.state
    assert state.call is not None
    called = state.call.set_id
    truth = tuple(state.holder(card) for card in set_cards(called))
    correct = next(a for a in legal_actions(state, state.call.caller)
                   if isinstance(a, Assign) and a.holders == truth)  # fmt: skip
    wrong = next(a for a in legal_actions(state, state.call.caller)
                 if isinstance(a, Assign) and a.holders != truth)  # fmt: skip
    for target in SETS:
        sets = list(g.sets)
        sets[called], sets[g.sets.index(target)] = target, g.sets[called]
        h = CardMap(sets, g.within)
        assert h.set_id(called) == target
        for action in (correct, wrong, AssignTimeout()):
            _commutes(h, state, action)


@given(cuts, card_maps())
@every_phase
@settings(max_examples=EXAMPLES, deadline=None)
def test_relabelled_states_are_consistent_and_keep_their_invariants(cut: Cut, g: CardMap) -> None:
    """g·S passes check_consistency; its hash differs unless g fixes S; and the counters, the
    multiset of hand sizes and each team's score are unchanged (R.1.3, R.7.1)."""
    state, image = cut.state, g.map(cut.state)
    check_consistency(image)
    assert (state_hash(image) == state_hash(state)) == (image == state)
    assert (image.seed, image.asks, image.events, image.windows_opened) == (
        state.seed, state.asks, state.events, state.windows_opened
    )  # fmt: skip
    assert sorted(map(len, image.hands)) == sorted(map(len, state.hands))
    assert [len(hand) for hand in image.hands] == [len(hand) for hand in state.hands]
    assert all(image.score(team) == state.score(team) for team in TEAMS)
    assert (image.phase, image.current, image.outcome, image.winner()) == (
        state.phase, state.current, state.outcome, state.winner()
    )  # fmt: skip


def test_a_map_that_fixes_a_state_keeps_its_hash() -> None:
    """The other side of the hash check: swapping two cards of a set that one seat holds both
    of moves nothing in the state, so the state and its hash are unchanged."""
    state = new_game(0)
    a, b = next(
        (a, b) for seat in SEATS for a in state.hands[seat] for b in state.hands[seat]
        if a < b and a // 6 == b // 6
    )  # fmt: skip
    within: list[list[int]] = [list(IDENTITY_WITHIN) for _ in SETS]
    within[a // 6][a % 6], within[a // 6][b % 6] = b % 6, a % 6
    g = CardMap(range(9), within)
    assert g != CardMap.identity()
    assert g.map(state) == state
    assert state_hash(g.map(state)) == state_hash(state)


@given(cuts, card_maps())
@every_phase
@settings(max_examples=EXAMPLES, deadline=None)
def test_views_relabel_under_card_maps(cut: Cut, g: CardMap) -> None:
    """The view of g·S from every seat, with its last event relabelled, is g applied to the
    view of S (R.10.1, R.10.2). project serves the website and the environment alike."""
    last = None if cut.last is None else g.map(cut.last)
    image = g.map(cut.state)
    for seat in SEATS:
        assert project(image, seat, last) == g.map(project(cut.state, seat, cut.last))


@given(cuts, card_maps())
@every_phase
@settings(max_examples=EXAMPLES, deadline=None)
def test_stale_presses_relabel_under_card_maps(cut: Cut, g: CardMap) -> None:
    """R.8.7: a Call press naming set s is stale after the last few records exactly when a
    press naming g(s) is stale after the relabelled records."""
    for start in range(max(0, len(cut.records) - 12), len(cut.records) + 1):
        newer = cut.records[start:]
        mapped = tuple(g.map(r) for r in newer)
        for set_id in SETS:
            assert press_is_stale(mapped, g.set_id(set_id)) is press_is_stale(newer, set_id)


# ---------------------------------------------------------------- whole games


def _relabelled_replay(g: CardMap, game_seed: int, actions: tuple[Action, ...]) -> State:
    """Play ``actions`` from new_game and the relabelled actions from g·new_game, checking
    every step; returns the original final state."""
    state = new_game(game_seed)
    image = g.map(state)
    for action in actions:
        called = _called(state) if isinstance(action, Assign) else None
        state, records = apply(state, action)
        image, mapped = apply(image, g.map(action, set_id=called))
        assert image == g.map(state)
        assert mapped == tuple(g.map(r) for r in records)
    return state


@given(U64, U64, st.booleans(), card_maps())
@example(0, 1, False, REVERSE_RANKS)
@example(0, 1, True, REVERSE_RANKS)
@example(9, 10, False, SHIFT)
@settings(max_examples=GAMES, deadline=None)
def test_whole_games_stay_relabelled_under_card_maps(
    game_seed: int, policy_seed: int, website: bool, g: CardMap
) -> None:
    """A whole game played from g·new_game(seed) with each action relabelled stays relabelled
    to the end and ends the same way, with the same winner (R.7.1, R.8.2)."""
    final = _relabelled_replay(g, game_seed, _actions(game_seed, policy_seed, website))
    image = g.map(final)
    assert (image.outcome, image.winner()) == (final.outcome, final.winner())


# ---------------------------------------------------------------- the tests themselves (§7)


def test_the_identity_passes_trivially() -> None:
    """With g the identity every equation holds, and holds because nothing moved."""
    g = CardMap.identity()
    cut = _cut(0, 1, 72, False)
    assert g.map(cut.state) == cut.state
    for seat in SEATS:
        for action in legal_actions(cut.state, seat):
            _commutes(g, cut.state, action)


def test_the_card_maps_drawn_are_almost_never_the_identity() -> None:
    """The strategy behind these tests seldom draws a map that moves nothing, so the tests are
    not mostly testing nothing: few identities, and most cards moved on average."""
    drawn: list[CardMap] = []

    @given(card_maps())
    @settings(max_examples=200, database=None, derandomize=True)
    def draw(g: CardMap) -> None:
        drawn.append(g)

    draw()
    identities = sum(g == CardMap.identity() for g in drawn)
    moved = sum(sum(g.card(c) != c for c in range(54)) for g in drawn) / (54 * len(drawn))
    assert identities <= len(drawn) // 50
    assert moved > 0.5


@pytest.mark.parametrize("g", [REVERSE_RANKS, SHIFT])
def test_the_named_maps_move_what_they_say(g: CardMap) -> None:
    if g is REVERSE_RANKS:
        assert all(g.card(6 * s + i) == 6 * s + 5 - i for s in range(8) for i in range(6))
        assert all(g.card(48 + i) == 48 + i for i in range(6))
    else:
        assert all(g.card(c) != c for c in range(54))
