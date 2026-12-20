"""The engine and the views under the 18 seat maps (A1 Symmetry Plan §2, §4, §5, §7;
docs/symmetry.md).

A seat map keeps teams together (R.1.1) and commutes with the clockwise step within each team
that call priority uses (R.8.1). The seeded draws name actual seats, so a seat map is a
symmetry of whole games only over random seeds. These tests check, exactly:

- every step no seeded draw decides, and the plan's list of which steps those are;
- the laws of the draws: the 18 priority orders, and the run-out caller (R.6.2);
- the engine code around each draw, with the draw's outcome injected: priority when a window
  closes (R.4.3, R.8.1), the run-out caller (R.6.2), and the seed's after-call choice (R.5.2);
- that no other seat map passes: the other 54 team-preserving maps fail the priority check,
  and the 648 that split a team fail the team check.

The chi-square check over many B0 games is in fish-agents (test_symmetry_b0.py), run only on
demand and nightly.
"""

from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager
from dataclasses import dataclass
from itertools import permutations, product
from unittest.mock import patch

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from fish_rules.cards import SEATS, SETS, TEAMS, Seat, set_cards, team_of, team_seats
from fish_rules.engine import IllegalActionError, apply, legal_actions, press_is_stale
from fish_rules.events import (
    Action,
    Ask,
    Assign,
    AssignTimeout,
    ChoiceTimeout,
    CloseWindow,
    Event,
    OpenWindow,
    Record,
    RunoutCallerSelected,
    SeedChose,
    Vote,
)
from fish_rules.playout import random_game, random_website_game
from fish_rules.priority import PriorityOrder, priority_order, runout_caller
from fish_rules.state import PendingChoice, Phase, State, check_consistency, new_game
from fish_rules.symmetry import SEAT_MAPS, SeatMap
from fish_rules.view import latest_event, project

U64 = st.integers(0, 2**64 - 1)

PROFILE: int = int(settings().max_examples)  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
EXAMPLES: int = min(1_000, max(100, PROFILE // 10))
"""Each example plays a game up to its cut, so the property tests over positions take a tenth
of the profile's examples, between 100 and 1,000: 100 locally and in CI, 1,000 nightly
(docs/testing.md §2)."""

seat_maps = st.sampled_from(SEAT_MAPS).map(SeatMap)
SWAP_AND_ROTATE = SeatMap((5, 3, 4, 2, 0, 1))
"""Swaps the teams and rotates within them: moves every seat."""

CONTROLS: tuple[Action, ...] = (OpenWindow(), CloseWindow(), AssignTimeout(), ChoiceTimeout())


# ---------------------------------------------------------------- which steps a draw decides


def _leaders(choice: PendingChoice, votes: tuple[Seat | None, ...]) -> tuple[Seat, ...]:
    counts = [(sum(vote == seat for vote in votes), seat) for seat in choice.candidates]
    most = max(count for count, _ in counts)
    return tuple(seat for count, seat in counts if count == most)


def decided_by_a_draw(state: State, action: Action, after: State) -> bool:
    """The plan's list (§4) of the steps whose outcome a seeded draw decides:

    - a window closing with two or more declarations: priority picks the caller (R.4.3, R.8.1);
    - an ask, assignment or assignment timeout that starts or continues run-out: the run-out
      caller is drawn (R.6.2); one that ends the game ends it first (R.7.2, R.8.2);
    - the vote's last ballot when it ties, or a choice timeout without a single leader: the
      seed chooses (R.5.2).

    Every other step (a call, a declaration, a pass, the caller's own choice, opening a window,
    any other vote or close) is decided by the action alone."""
    match action:
        case CloseWindow() if state.phase is Phase.WINDOW:
            assert state.window is not None
            return sum(d is not None for d in state.window.declared) >= 2
        case Ask() | Assign() | AssignTimeout():
            return after.phase is Phase.RUNOUT
        case Vote() if state.choice is not None:
            choice = state.choice
            votes = tuple(
                action.chosen if seat == action.seat else vote
                for seat, vote in zip(team_seats(choice.team), choice.votes, strict=True)
            )
            return None not in votes and len(_leaders(choice, votes)) > 1
        case ChoiceTimeout() if state.choice is not None:
            return len(_leaders(state.choice, state.choice.votes)) > 1
        case _:
            return False


def _records_show_a_draw(state: State, action: Action, records: tuple[Record, ...]) -> bool:
    """What the records say: the seed chose, a run-out caller was selected, or a window with
    two or more declarations closed (the declarations other than the caller's are discarded)."""
    if any(isinstance(r, SeedChose | RunoutCallerSelected) for r in records):
        return True
    return (
        isinstance(action, CloseWindow)
        and state.window is not None
        and sum(d is not None for d in state.window.declared) >= 2
    )


# ---------------------------------------------------------------- positions


@dataclass(frozen=True)
class Cut:
    state: State
    last: Event | None
    records: tuple[Record, ...]


def _actions(game_seed: int, policy_seed: int, website: bool) -> tuple[Action, ...]:
    if website:
        return random_website_game(game_seed, policy_seed, 1_000)[0]
    return random_game(game_seed, policy_seed)


def _step(state: State, action: Action) -> tuple[State, tuple[Record, ...]] | None:
    try:
        return apply(state, action)
    except IllegalActionError:
        return None


def _candidates(state: State) -> list[Action]:
    """Every seat action and control action to try in ``state``. In an assignment, of the 729
    assignments only whether one is correct matters to what follows (R.4.4), so the correct
    one, if the caller's team can make it, and one wrong one stand for the rest."""
    controls = list(CONTROLS)
    if state.phase is not Phase.ASSIGN or state.call is None:
        return [*(a for seat in SEATS for a in legal_actions(state, seat)), *controls]
    caller = state.call.caller
    truth = tuple(state.holder(card) for card in set_cards(state.call.set_id))
    listed = legal_actions(state, caller)
    correct = [a for a in listed if isinstance(a, Assign) and a.holders == truth]
    wrong = next(a for a in listed if isinstance(a, Assign) and a.holders != truth)
    return [*correct, wrong, *controls]


def _draw_ahead(state: State) -> bool:
    """Whether some action the game could take now is decided by a draw."""
    for action in _candidates(state):
        step = _step(state, action)
        if step is not None and decided_by_a_draw(state, action, step[0]):
            return True
    return False


def _cut(game_seed: int, policy_seed: int, cut: int, website: bool, to_draw: bool = False) -> Cut:
    """The game after ``cut`` actions, or, with ``to_draw``, at the first state from there on
    where some action would be decided by a draw, if the game reaches one."""
    state = new_game(game_seed)
    last: Event | None = None
    records: list[Record] = []
    for done, action in enumerate(_actions(game_seed, policy_seed, website)):
        if done >= cut and (not to_draw or _draw_ahead(state)):
            break
        state, new = apply(state, action)
        records.extend(new)
        last = latest_event(new, last)
    return Cut(state, last, tuple(records))


cuts = st.builds(_cut, U64, U64, st.integers(0, 1_000), st.booleans())
draw_cuts = st.builds(_cut, U64, U64, st.integers(0, 1_000), st.booleans(), st.just(True))


def every_phase[F: Callable[..., None]](test: F) -> F:
    """Game (0, 1) cut in each phase, as in test_symmetry_engine.py, with SWAP_AND_ROTATE."""
    for cut in (
        _cut(0, 1, 0, False),
        _cut(0, 1, 1, False),
        _cut(0, 1, 71, False),
        _cut(0, 1, 72, False),
        _cut(0, 1, 664, False),
        _cut(0, 1, 1_000, False),
        _cut(0, 1, 5, True),
        _cut(0, 1, 59, True),
    ):
        test = example(cut, SWAP_AND_ROTATE)(test)
    return test


def _called(state: State, action: Action) -> int | None:
    return state.call.set_id if isinstance(action, Assign) and state.call is not None else None


def _seat_actions(state: State) -> list[Action]:
    return [a for seat in SEATS for a in legal_actions(state, seat)]


def _relabel(g: SeatMap, order: PriorityOrder) -> PriorityOrder:
    a, b, c, d, e, f = (g.seat(s) for s in order)
    return (a, b, c, d, e, f)


# ---------------------------------------------------------------- the exact steps (§4)


@given(cuts, seat_maps)
@every_phase
@settings(max_examples=EXAMPLES, deadline=None)
def test_the_plans_list_of_draws_matches_the_records(cut: Cut, g: SeatMap) -> None:
    """A step is on the plan's list of draw-decided steps exactly when its records show a draw:
    the seed's choice (R.5.2), a run-out selection (R.6.2), or priority among two or more
    declarations (R.4.3, R.8.1)."""
    for state in (cut.state, g.map(cut.state)):
        for action in _candidates(state):
            step = _step(state, action)
            if step is not None:
                assert decided_by_a_draw(state, action, step[0]) == _records_show_a_draw(
                    state, action, step[1]
                )


@given(cuts, seat_maps)
@every_phase
@settings(max_examples=EXAMPLES, deadline=None)
def test_legal_actions_relabel_under_seat_maps(cut: Cut, g: SeatMap) -> None:
    """legal_actions(g·S, g(s)) is g applied to legal_actions(S, s), as sets: asks to
    opponents (R.3.2), calls (R.4.1), declarations (R.4.3), assignments to teammates (R.4.4),
    and the choice and vote within the scoring team (R.5.1, R.5.2)."""
    image = g.map(cut.state)
    for seat in SEATS:
        listed = legal_actions(cut.state, seat)
        assert set(legal_actions(image, g.seat(seat))) == {
            g.map(a, set_id=_called(cut.state, a)) for a in listed
        }


def _commutes(g: SeatMap, state: State, action: Action) -> bool:
    """apply(g·S, g·a) is g·apply(S, a) for a step no draw decides; returns False, checking
    nothing, for a step a draw decides. An action refused in S is refused in g·S."""
    before = _step(state, action)
    after = _step(g.map(state), g.map(action, set_id=_called(state, action)))
    if before is None:
        assert after is None
        return True
    if decided_by_a_draw(state, action, before[0]):
        return False
    assert after is not None
    assert after[0] == g.map(before[0])
    assert after[1] == tuple(g.map(r) for r in before[1])
    return True


@given(cuts, seat_maps)
@every_phase
@settings(max_examples=EXAMPLES, deadline=None)
def test_every_step_no_draw_decides_relabels_under_seat_maps(cut: Cut, g: SeatMap) -> None:
    """For every legal seat action and control action whose step no draw decides, applying
    the relabelled action to the relabelled state gives the relabelled next state and records:
    asks (R.3.2, R.3.3), opening a window (R.4.2, R.8.3), declarations and passes (R.4.3), a
    window closing with at most one declaration (R.8.1), calls and assignments (R.4.4, R.4.5),
    the caller's choice and votes without a tie (R.5.1, R.5.2), and the end (R.7.1, R.8.2)."""
    for action in (*_seat_actions(cut.state), *CONTROLS):
        _commutes(g, cut.state, action)


@given(cuts, seat_maps)
@every_phase
@settings(max_examples=EXAMPLES, deadline=None)
def test_relabelled_states_are_consistent_under_seat_maps(cut: Cut, g: SeatMap) -> None:
    """g·S passes check_consistency; the counters are unchanged; hand sizes move with the
    seats (R.2.2); each team's score moves with the teams (R.7.1)."""
    state, image = cut.state, g.map(cut.state)
    check_consistency(image)
    assert (image.asks, image.events, image.windows_opened) == (
        state.asks, state.events, state.windows_opened
    )  # fmt: skip
    assert all(len(image.hands[g.seat(s)]) == len(state.hands[s]) for s in SEATS)
    assert all(image.score(g.team(t)) == state.score(t) for t in TEAMS)
    assert image.current == (None if state.current is None else g.seat(state.current))
    winner = state.winner()
    assert image.winner() == (None if winner is None else g.team(winner))


@given(cuts, seat_maps)
@every_phase
@settings(max_examples=EXAMPLES, deadline=None)
def test_views_relabel_under_seat_maps(cut: Cut, g: SeatMap) -> None:
    """The view of g·S from g(s), with its last event relabelled, is g applied to the view of S
    from s, for every seat (R.10.1, R.10.2). Views make no draws, so this is exact."""
    last = None if cut.last is None else g.map(cut.last)
    image = g.map(cut.state)
    for seat in SEATS:
        assert project(image, g.seat(seat), last) == g.map(project(cut.state, seat, cut.last))


@given(cuts, seat_maps)
@every_phase
@settings(max_examples=EXAMPLES, deadline=None)
def test_stale_presses_do_not_depend_on_seats(cut: Cut, g: SeatMap) -> None:
    """R.8.7: whether a press is stale depends on the set and the newer events, not on who
    made them."""
    for start in range(max(0, len(cut.records) - 12), len(cut.records) + 1):
        newer = cut.records[start:]
        mapped = tuple(g.map(r) for r in newer)
        for set_id in SETS:
            assert press_is_stale(mapped, set_id) is press_is_stale(newer, set_id)


# ---------------------------------------------------------------- the laws of the draws (§5)


def _fixed[T](value: T) -> Callable[..., T]:
    """A stand-in for a function: ignores its arguments and returns ``value``."""

    def stand_in(*_: object) -> T:
        return value

    return stand_in


class _Draws:
    """Stands in for a seeded stream, giving fixed outcomes in order."""

    def __init__(self, outcomes: tuple[int, ...]) -> None:
        self._outcomes = iter(outcomes)

    def below(self, n: int) -> int:
        outcome = next(self._outcomes)
        assert 0 <= outcome < n
        return outcome


def _orders_by_draws() -> dict[tuple[int, int, int], PriorityOrder]:
    """priority_order's order for each outcome of its three draws: below(2), below(3),
    below(3) (R.8.1), from the real code with the stream's outcomes fixed."""
    orders: dict[tuple[int, int, int], PriorityOrder] = {}
    for draws in product(range(2), range(3), range(3)):
        with patch("fish_rules.priority.stream", _fixed(_Draws(draws))):
            orders[draws] = priority_order(0, 0)
    return orders


def _keeps_teams(p: tuple[int, ...]) -> bool:
    return all(team_of(p[a]) == team_of(p[b]) for a in SEATS for b in SEATS
               if team_of(a) == team_of(b))  # fmt: skip


def _permutes(p: tuple[int, ...], orders: set[PriorityOrder]) -> bool:
    return {tuple(p[s] for s in o) for o in orders} == orders


def test_r8_1_the_priority_draws_give_18_orders_that_every_seat_map_permutes() -> None:
    """R.8.1: the 18 outcomes of a window's three draws give 18 distinct orders, so each has
    probability 1/18; every seat map sends that set of orders to itself, so an order and its
    image are equally likely."""
    orders = set(_orders_by_draws().values())
    assert len(orders) == 18
    for p in SEAT_MAPS:
        assert _permutes(p, orders)


def test_r8_1_priority_order_draws_only_those_orders() -> None:
    """The unpatched draws land in the 18 orders, and reach all of them."""
    orders = set(_orders_by_draws().values())
    seen = {priority_order(seed, window) for seed in range(40) for window in range(20)}
    assert seen == orders


def test_r1_1_r8_1_no_other_seat_map_passes() -> None:
    """The negative case, pinning the group from both sides: of the 720 seat maps, the 648
    that split a team fail the team check (R.1.1), the other 54 team-preserving maps fail the
    priority check (R.8.1), and only the 18 pass both. Every reflection of a team is among the
    54."""
    orders = set(_orders_by_draws().values())
    passing = [p for p in permutations(SEATS) if _keeps_teams(p) and _permutes(p, orders)]
    assert sorted(passing) == sorted(SEAT_MAPS)
    keeping = [p for p in permutations(SEATS) if _keeps_teams(p)]
    assert len(keeping) == 72
    reflection = (0, 2, 1, 3, 4, 5)
    assert _keeps_teams(reflection)
    assert not _permutes(reflection, orders)
    with pytest.raises(ValueError, match="18 seat maps"):
        SeatMap(reflection)
    split = (0, 1, 3, 2, 4, 5)
    assert not _keeps_teams(split)


@pytest.mark.parametrize("p", SEAT_MAPS)
def test_r6_2_the_runout_caller_moves_with_the_seats(p: tuple[int, ...]) -> None:
    """R.6.2: the run-out caller is the first member of the team in the window's priority
    order, so the caller from order o for team t, relabelled, is the caller from g·o for g(t).
    Uses runout_caller itself, with the order fixed."""
    g = SeatMap(p)
    for order in set(_orders_by_draws().values()):
        image = _relabel(g, order)
        for team in TEAMS:
            with patch("fish_rules.priority.priority_order", _fixed(order)):
                caller = runout_caller(0, 0, team)
            with patch("fish_rules.priority.priority_order", _fixed(image)):
                assert runout_caller(0, 0, g.team(team)) == g.seat(caller)


# ---------------------------------------------------------------- the code around each draw (§5)


@contextmanager
def _injected(order: PriorityOrder, pick: Callable[[tuple[Seat, ...]], Seat]) -> Generator[None]:
    """Fix every engine draw: the window's priority order, the run-out caller (the first of
    its team in that order), and the seed's choice (``pick`` of the seats, ascending)."""

    def caller(_seed: int, _window: int, team: int) -> Seat:
        return next(seat for seat in order if team_of(seat) == team)

    def tiebreak(_seed: int, _event: int, among: Iterable[Seat]) -> Seat:
        return pick(tuple(sorted(among)))

    with (
        patch("fish_rules.engine.priority_order", _fixed(order)),
        patch("fish_rules.engine.runout_caller", caller),
        patch("fish_rules.engine.tiebreak_seat", tiebreak),
    ):
        yield


def _commutes_with_draws(
    g: SeatMap, state: State, action: Action, order: PriorityOrder, k: int
) -> None:
    """Stepping g·S with g·order, and with g of the seed's choice, gives g of stepping S with
    order and the k-th seat it could choose."""
    chosen: list[tuple[tuple[Seat, ...], Seat]] = []

    def first(among: tuple[Seat, ...]) -> Seat:
        seat = among[k % len(among)]
        chosen.append((among, seat))
        return seat

    def second(among: tuple[Seat, ...]) -> Seat:
        original, seat = chosen.pop(0)
        assert among == tuple(sorted(g.seat(s) for s in original))
        return g.seat(seat)

    with _injected(order, first):
        before = apply(state, action)
    with _injected(_relabel(g, order), second):
        after = apply(g.map(state), g.map(action, set_id=_called(state, action)))
    assert after[0] == g.map(before[0])
    assert after[1] == tuple(g.map(r) for r in before[1])


ORDERS: tuple[PriorityOrder, ...] = tuple(sorted(set(_orders_by_draws().values())))


@given(draw_cuts.filter(lambda cut: _draw_ahead(cut.state)), seat_maps)
@example(_cut(0, 1, 19, True), SWAP_AND_ROTATE)  # a window with two or more declarations
@example(_cut(0, 1, 58, True), SWAP_AND_ROTATE)  # an assignment that continues run-out
@example(_cut(2, 3, 67, True), SWAP_AND_ROTATE)  # an ask that starts run-out
@example(_cut(0, 1, 74, False), SWAP_AND_ROTATE)  # a vote's last ballot that may tie
@example(_cut(0, 1, 72, False), SWAP_AND_ROTATE)  # a choice timeout with the votes tied
@example(_cut(0, 1, 8, True), SWAP_AND_ROTATE)  # a website choice timeout
@settings(max_examples=EXAMPLES, deadline=None)
def test_the_code_around_each_draw_relabels_with_the_draw_injected(cut: Cut, g: SeatMap) -> None:
    """For each step a draw decides, each of the 18 priority orders and each seat the seed
    could choose: stepping g·S with the relabelled outcome gives g of stepping S. This covers
    the code that uses a draw: who calls when a window closes and which declarations are
    discarded (R.4.3, R.8.1), the run-out caller (R.6.2), and settling a tied vote or a choice
    timeout (R.5.2)."""
    state = cut.state
    for action in _candidates(state):
        step = _step(state, action)
        if step is None or not decided_by_a_draw(state, action, step[0]):
            continue
        for order in ORDERS:
            for k in range(3):
                _commutes_with_draws(g, state, action, order, k)
