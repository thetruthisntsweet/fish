"""B1 under relabelling, and where it is not symmetric (A1 Symmetry Plan §6; docs/symmetry.md).

B1 breaks symmetry in two places. Its tie-break draws a position in a list sorted by action
number, and action numbers depend on card numbers and on seats relative to the actor, so with
the same generator a relabelled B1 can pick a different, equally good action: equivariant in
distribution only. And when it assigns a set whose holders it does not all know, it takes
each unknown card's holder from Layer 1's example deal, then the lowest-numbered teammate who
may hold it: a fixed bias, not equivariant even over random seeds. B1 is frozen (b1-v1), so
these are findings, measured by scripts/b1_guesses.py, not bugs to fix.

So these tests check, under card maps and the 18 seat maps, at full, last-8 and no memory:

- the building blocks exactly: certain_calls, hit_chance, certain_asks, known_on_team, and
  assignment where every card's holder on the team is known; elsewhere, that each assigned
  holder is a teammate who may hold the card, or B1 itself when no teammate may;
- the set of best options exactly, built from the building blocks the way decide builds it,
  with decide's answer in it, and the same for would_call (R.8.8);
- decide itself exactly, for any generator, where the best option is unique and B1 is not
  guessing an assignment.

Positions are decisions of B1 seats in games of six B1s, or of three B1s against three B0s.
"""

from dataclasses import dataclass

from hypothesis import given, settings
from hypothesis import strategies as st

from fish_agents.b0 import B0
from fish_agents.b1 import (
    assignment,
    b1,
    certain_asks,
    certain_calls,
    decide,
    hit_chance,
    known_on_team,
    would_call,
)
from fish_agents.base import Agent, PolicyStreams
from fish_agents.memory import FULL, NONE, MemorySetting
from fish_env.env import AGENTS, FishEnv, seat_of
from fish_rules.action_index import decode, encode
from fish_rules.cards import CARDS, SEATS, SETS, Seat, SetId, set_cards, team_of
from fish_rules.deduce.solve import Deduction, deduce
from fish_rules.events import (
    Action,
    Ask,
    Assign,
    Call,
    Choose,
    Declare,
    Event,
    Pass,
    Vote,
)
from fish_rules.rng import SplitMix64
from fish_rules.state import Phase
from fish_rules.symmetry import SEAT_MAPS, CardMap, SeatMap
from fish_rules.view import PlayerView

U64 = st.integers(0, 2**64 - 1)
PROFILE: int = int(settings().max_examples)  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
GAMES: int = min(200, max(20, PROFILE // 50))
"""Each example plays B1 up to a decision, with a deduction at every step: 20 locally and in
CI, 200 nightly (docs/testing.md §2)."""

SETTINGS = (FULL, MemorySetting.last_k(8), NONE)
"""Full memory, the website bots' last 8 events (T3.5), and none."""


@st.composite
def card_maps(draw: st.DrawFn) -> CardMap:
    sets = draw(st.permutations(range(9)))
    within = [draw(st.permutations(range(6))) for _ in range(9)]
    return CardMap(sets, within)


maps = st.one_of(card_maps(), st.sampled_from(SEAT_MAPS).map(SeatMap))


# ---------------------------------------------------------------- positions


@dataclass(frozen=True)
class Decision:
    """A B1 seat about to act: its view, the events it remembers, and its deduction."""

    view: PlayerView
    events: tuple[Event, ...]
    deduction: Deduction


def _decision(game_seed: int, setting: MemorySetting, against_b0: bool, cut: int) -> Decision:
    """The ``cut``-th decision of a B1 seat in a game, or its last if the game ends first."""
    bot = b1(setting)
    others: list[Agent] = [B0(), B0(), B0()] if against_b0 else [bot, bot, bot]
    agents: list[Agent] = [bot, bot, bot, *others]
    game = FishEnv()
    game.reset(seed=game_seed)
    streams = PolicyStreams(game_seed)
    found: Decision | None = None
    decisions = 0
    while game.agents:
        for seat in SEATS:
            bot.observe(game.view(AGENTS[seat]))
        agent = game.agent_selection
        if game.terminations[agent] or game.truncations[agent]:
            game.step(None)
            continue
        seat = seat_of(agent)
        view = game.view(agent)
        if agents[seat] is bot:
            memory = bot.memory(seat)
            found = Decision(view, memory.events, memory.deduction)
            if decisions == cut:
                return found
            decisions += 1
        game.step(agents[seat].act(view, streams.for_decision(seat, game.game.events)))
    assert found is not None
    return found


decisions = st.builds(
    _decision, st.integers(0, 2**32), st.sampled_from(SETTINGS), st.booleans(), st.integers(0, 300)
)


def _relabelled(g: CardMap | SeatMap, d: Decision) -> tuple[PlayerView, Deduction]:
    """The relabelled view and deduction; the deduction is checked to be Layer 1's from the
    relabelled view and events (test_symmetry_layer1.py checks this exactly in general)."""
    view = g.map(d.view)
    deduction: Deduction = g.map(d.deduction)
    rebuilt = deduce(view, [g.map(e) for e in d.events])
    assert (rebuilt.holders, rebuilt.anchor) == (deduction.holders, deduction.anchor)
    return view, deduction


def _called(view: PlayerView) -> SetId | None:
    return None if view.call is None else view.call.set_id


def _map(g: CardMap | SeatMap, action: Action, set_id: SetId | None) -> Action:
    return g.map(action, set_id=set_id if isinstance(action, Assign) else None)


def _placed(seat: Seat, set_id: SetId, deduction: Deduction) -> bool:
    """Whether ``seat`` knows every card of the set is with its team: no guess is needed."""
    return known_on_team(seat, set_id, deduction) == len(set_cards(set_id))


# ---------------------------------------------------------------- the building blocks


@given(decisions, maps)
@settings(max_examples=GAMES, deadline=None)
def test_the_building_blocks_relabel(d: Decision, g: CardMap | SeatMap) -> None:
    """certain_calls (R.4.1), hit_chance and certain_asks (R.3.2), and known_on_team give the
    relabelled answer for every seat, card and set; assignment does too for a set whose cards
    are all known to be on the team (R.4.4)."""
    view, deduction = _relabelled(g, d)
    for seat in SEATS:
        assert sorted(certain_calls(g.seat(seat), deduction, view.scored_by)) == sorted(
            g.set_id(s) for s in certain_calls(seat, d.deduction, d.view.scored_by)
        )
        assert certain_asks(g.seat(seat), deduction, view.hand_sizes) == certain_asks(
            seat, d.deduction, d.view.hand_sizes
        )
        for set_id in SETS:
            assert known_on_team(g.seat(seat), g.set_id(set_id), deduction) == known_on_team(
                seat, set_id, d.deduction
            )
        for card in CARDS:
            assert hit_chance(deduction, g.seat(seat), g.card(card)) == hit_chance(
                d.deduction, seat, card
            )
    seat = d.view.seat
    for set_id in SETS:
        if d.view.scored_by[set_id] is None and _placed(seat, set_id, d.deduction):
            expected = g.map(Assign(seat, assignment(seat, set_id, d.deduction)), set_id=set_id)
            assert Assign(g.seat(seat), assignment(g.seat(seat), g.set_id(set_id), deduction)) == (
                expected
            )


@given(decisions)
@settings(max_examples=GAMES, deadline=None)
def test_a_guessed_assignment_names_only_teammates_who_may_hold_the_card(d: Decision) -> None:
    """Where B1 does not know every holder, each card goes to a teammate who may hold it, or
    to B1 itself when no teammate may (the call is then lost anyway, R.4.4)."""
    seat, team = d.view.seat, team_of(d.view.seat)
    for set_id in SETS:
        if d.view.scored_by[set_id] is not None:
            continue
        for card, holder in zip(
            set_cards(set_id), assignment(seat, set_id, d.deduction), strict=True
        ):
            mates = [s for s in d.deduction.possible(card) if team_of(s) == team]
            assert holder in mates if mates else holder == seat


# ---------------------------------------------------------------- the best options


def best_options(view: PlayerView, deduction: Deduction) -> frozenset[Action]:
    """The actions B1 chooses among before its tie-break draw, built from the building blocks
    the way decide builds it: a certain call or declaration (R.4.1, R.4.3); else the asks
    likeliest to succeed (R.3.2); else the forced calls with the most cards known on the team
    (R.6.2, R.9); its assignment (R.4.4); and the teammates with the most certain asks, then
    cards, for the choice or vote (R.5.1, R.5.2)."""
    seat, phase = view.seat, view.phase
    legal = [decode(seat, index, phase) for index in view.legal]
    certain = certain_calls(seat, deduction, view.scored_by)

    def best(scored: list[tuple[Action, tuple[int, int] | object]]) -> frozenset[Action]:
        top = max(score for _, score in scored)  # type: ignore[type-var]
        return frozenset(action for action, score in scored if score == top)

    match phase:
        case Phase.WINDOW:
            declares = frozenset(a for a in legal if isinstance(a, Declare) and a.set_id in certain)
            return declares or frozenset({Pass(seat)})
        case Phase.TURN | Phase.RUNOUT:
            calls = frozenset(a for a in legal if isinstance(a, Call) and a.set_id in certain)
            if calls and phase is Phase.TURN:
                return calls
            asks = [a for a in legal if isinstance(a, Ask)]
            if asks:
                return best([(a, hit_chance(deduction, a.target, a.card)) for a in asks])
            forced = [a for a in legal if isinstance(a, Call)]
            return best([(a, known_on_team(seat, a.set_id, deduction)) for a in forced])
        case Phase.ASSIGN:
            assert view.call is not None
            return frozenset({Assign(seat, assignment(seat, view.call.set_id, deduction))})
        case _:
            nominations = [a for a in legal if isinstance(a, Choose | Vote)]
            return best([
                (a, (certain_asks(a.chosen, deduction, view.hand_sizes), view.hand_sizes[a.chosen]))
                for a in nominations
            ])  # fmt: skip


def _guessing(view: PlayerView, deduction: Deduction) -> bool:
    """B1 is assigning a set whose holders it does not all know on its team."""
    set_id = _called(view)
    return (
        view.phase is Phase.ASSIGN
        and set_id is not None
        and not _placed(view.seat, set_id, deduction)
    )


@given(decisions, maps, U64)
@settings(max_examples=GAMES, deadline=None)
def test_the_best_options_relabel_and_decide_chooses_among_them(
    d: Decision, g: CardMap | SeatMap, rng_seed: int
) -> None:
    """The options B1 chooses among relabel as a set, except a guessed assignment, and decide's
    answer, for any generator, is one of them."""
    view, deduction = _relabelled(g, d)
    options = best_options(d.view, d.deduction)
    chosen = decode(d.view.seat, decide(d.view, d.deduction, SplitMix64(rng_seed)), d.view.phase)
    assert chosen in options
    if not _guessing(d.view, d.deduction):
        assert best_options(view, deduction) == {_map(g, a, _called(d.view)) for a in options}


@given(decisions, maps, U64)
@settings(max_examples=GAMES, deadline=None)
def test_would_call_relabels_and_names_a_certain_call(
    d: Decision, g: CardMap | SeatMap, rng_seed: int
) -> None:
    """R.8.8: on the website B1 presses Call only on a turn, naming a set it is certain of;
    those sets relabel, and with only one the press relabels exactly."""
    view, deduction = _relabelled(g, d)
    pressed = would_call(d.view, d.deduction, SplitMix64(rng_seed))
    certain = certain_calls(d.view.seat, d.deduction, d.view.scored_by)
    if d.view.phase is not Phase.TURN or not certain:
        assert pressed is None
        assert would_call(view, deduction, SplitMix64(rng_seed)) is None
        return
    assert pressed in certain
    if len(certain) == 1:
        assert would_call(view, deduction, SplitMix64(rng_seed)) == g.set_id(certain[0])


@given(decisions, maps, U64)
@settings(max_examples=GAMES, deadline=None)
def test_decide_relabels_exactly_where_the_best_option_is_unique(
    d: Decision, g: CardMap | SeatMap, rng_seed: int
) -> None:
    """Where the best option is unique and B1 is not guessing an assignment, decide on the
    relabelled view and deduction is the relabelled decision, whatever the generator: no draw
    is made, so nothing depends on how actions are numbered."""
    options = best_options(d.view, d.deduction)
    if len(options) != 1 or _guessing(d.view, d.deduction):
        return
    view, deduction = _relabelled(g, d)
    (only,) = options
    expected = encode(_map(g, only, _called(d.view)))
    assert decide(view, deduction, SplitMix64(rng_seed)) == expected
    assert decide(view, deduction, SplitMix64(rng_seed ^ 1)) == expected


def test_a_tie_break_can_differ_under_a_relabelling() -> None:
    """The first finding: with several best options, the same generator can pick options that
    are not each other's image, because the list it draws from is in action-number order.
    Over a uniform tie-break this is equivariant in distribution only. Game 0, three B1s
    against three B0s, B1's 21st decision: a turn with several equally likely asks, and a
    rotation of team 1, the opponents, which reorders them."""
    d = _decision(0, FULL, True, 20)
    assert d.view.phase is Phase.TURN
    assert len(best_options(d.view, d.deduction)) > 1
    g = SeatMap((0, 1, 2, 5, 3, 4))
    view, deduction = _relabelled(g, d)
    a = decode(d.view.seat, decide(d.view, d.deduction, SplitMix64(0)), d.view.phase)
    b = decode(view.seat, decide(view, deduction, SplitMix64(0)), view.phase)
    assert b != _map(g, a, _called(d.view))
    assert b in best_options(view, deduction)


def test_a_guessed_assignment_can_differ_under_a_relabelling() -> None:
    """The second finding: for a set B1 cannot fully place, its assignment comes from Layer 1's
    example deal and then the lowest-numbered teammate who may hold each card, neither of which
    relabels. Nothing is drawn, so this is a fixed bias, not equivariant even over random
    seeds. Game 0, three B1s against three B0s, B1's first decision, set 3, and a rotation of
    team 0 (scripts/b1_guesses.py measures how often B1 assigns this way)."""
    d = _decision(0, FULL, True, 0)
    seat, set_id = d.view.seat, 3
    assert not _placed(seat, set_id, d.deduction)
    g = SeatMap((1, 2, 0, 3, 4, 5))
    _, deduction = _relabelled(g, d)
    relabelled = g.map(Assign(seat, assignment(seat, set_id, d.deduction)), set_id=set_id)
    assert Assign(g.seat(seat), assignment(g.seat(seat), g.set_id(set_id), deduction)) != (
        relabelled
    )
