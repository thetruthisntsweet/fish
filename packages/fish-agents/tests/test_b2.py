"""B2, the exact-probability agent (``fish_agents.b2``, b2-v1; T5.3, D158).

- **Its rules, decision by decision.** At positions of random games in every phase, its best
  options are the ones its definition names, worked out here from Layer 2's whole table: the
  asks with the greatest chance, the certain calls, the set and assignment likeliest right.
- **Against the truth.** In its own games every call it chooses is right, an ask with chance 1
  hits, and one with chance 0 is made only when every legal ask has chance 0.
- **Beside B1.** The two agree on calls, windows, the after-call choice and the vote; they can
  differ on asks, for instance when hand sizes differ, and on assignments B1 has to guess.
- **Its distribution** is uniform over the best options, and is what it draws from (D143).
- **Symmetry (A1).** Relabelling cards or seats relabels its best options exactly, in every
  phase, forced calls and guessed assignments included. B1's guesses do not relabel.
- **Frozen games** pin b2-v1.
"""

import dataclasses
from collections import Counter
from fractions import Fraction
from itertools import product

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from fish_agents.b0 import B0
from fish_agents.b1 import IllegalChoiceError, b1, certain_calls
from fish_agents.b1 import decide as b1_decide
from fish_agents.b2 import (
    B2,
    B2_VERSION,
    b2,
    best_options,
    decide,
    distribution,
    likeliest_assignments,
)
from fish_agents.base import Agent, PolicyStreams
from fish_agents.layer2 import assignments, count
from fish_agents.memory import FULL, NONE, MemorySetting, Remembering
from fish_agents.play import play_game
from fish_env.env import AGENTS, FishEnv, seat_of
from fish_rules.action_index import CALL_BASE, DECLARE_BASE, PASS_INDEX, decode, encode
from fish_rules.cards import CARDS, SEATS, Card, Seat, set_cards, team_of
from fish_rules.deduce.solve import Deduction, deduce
from fish_rules.engine import apply
from fish_rules.events import Ask, AskEvent, Assign, Call, CallEvent, ChoiceEvent, Declare, Event
from fish_rules.playout import random_game
from fish_rules.record import replay_record
from fish_rules.rng import SplitMix64
from fish_rules.state import Phase, State, new_game, state_hash
from fish_rules.symmetry import SEAT_MAPS, CardMap, SeatMap
from fish_rules.view import PlayerView, latest_event, project

LAST_8 = MemorySetting.last_k(8)
SETTINGS = {"full": FULL, "last-8": LAST_8, "none": NONE}

U64 = st.integers(0, 2**64 - 1)

PROFILE: int = int(settings().max_examples)  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
EXAMPLES: int = min(200, max(20, PROFILE // 50))
"""A decision counts the deals, so these take a fiftieth of the profile's examples, between 20
and 200 (docs/testing.md §2)."""

FROZEN = (
    ("full", 0, "self", 1013, 0,
     "6c12e0e19978b41b1af1f03eee975f8791cf5d1c38bcf223a11e4394e3a07f68"),
    ("full", 1, "self", 978, 0,
     "604cd2692ff1e6b35262f7bfd2d7be949e2dd4216b0610ddf557bed2b4394e8a"),
    ("full", 0, "b1", 1069, 0,
     "b3e42493ac36fcbf246ea5d871b8c2d1b329d9d5a9ab1534b771a6efe2d7ad20"),
    ("last-8", 0, "self", 9050, None,
     "890a00fe2e15a5f9f294cbc04313b45e03abfc3eff6a80c0aa77fa10043f67d1"),
    ("none", 1, "b0", 267, 0,
     "17b60083715731ba790d540c3261edf3e2c991ab05ac572dd70a1db42d06ccad"),
)  # fmt: skip
"""b2-v1 games: memory, seed, opponents of the B2s in seats 0-2, number of actions, winning
team (None: 1,000 asks, R.8.2), final state hash. If these change, B2 changed."""


def test_version() -> None:
    assert B2_VERSION == "b2-v1"


@pytest.mark.parametrize(("memory", "seed", "against", "actions", "winner", "final"), FROZEN)
def test_frozen_games(
    memory: str, seed: int, against: str, actions: int, winner: int | None, final: str
) -> None:
    agent: Agent = b2(SETTINGS[memory])
    opponent: Agent = {"self": agent, "b0": B0(), "b1": b1(SETTINGS[memory])}[against]
    record = play_game([agent] * 3 + [opponent] * 3, seed)
    assert len(record["actions"]) == actions  # pyright: ignore[reportArgumentType]
    assert record["winner"] == winner
    assert state_hash(replay_record(record)) == final


def test_b2_with_memory_is_b2_remembering() -> None:
    agent = b2(LAST_8)
    assert isinstance(agent, Remembering)
    assert isinstance(agent.agent, B2)
    assert agent.setting == LAST_8


# ---------------------------------------------------------------- positions of random games


@dataclasses.dataclass(frozen=True)
class Decision:
    """A seat with a choice to make: the true state, its view and the events it remembers."""

    state: State
    view: PlayerView
    events: tuple[Event, ...]

    @property
    def deduction(self) -> Deduction:
        return deduce(self.view, self.events)


def decisions_of(seed: int, keep: int | None, phases: frozenset[Phase]) -> list[Decision]:
    """Every decision in ``phases`` in a random game. Random play calls sets nobody is sure
    of, so its assignments and run-outs have to be guessed."""
    state, last = new_game(seed), None
    events: list[Event] = []
    out: list[Decision] = []
    for action in random_game(seed, seed + 1):
        remembered = events if keep is None else events[-keep:] if keep else []
        if state.phase in phases:
            for seat in SEATS:
                view = project(state, seat, last)
                if view.legal:
                    out.append(Decision(state, view, tuple(remembered)))
        state, records = apply(state, action)
        last = latest_event(records, last)
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
    return out


@st.composite
def decisions(draw: st.DrawFn, *phases: Phase) -> Decision:
    """A decision in one of ``phases`` (any, by default) of a random game."""
    wanted = draw(st.sampled_from(phases or tuple(p for p in Phase if p is not Phase.OVER)))
    found = decisions_of(
        draw(st.integers(0, 2**32)), draw(st.sampled_from([None, 8, 0])), frozenset({wanted})
    )
    assume(found)
    return draw(st.sampled_from(found))


def table(d: Decision) -> dict[tuple[Card, Seat], Fraction]:
    belief = count(d.deduction.constraints)
    return {(card, s): belief.p(card, s) for card in CARDS for s in SEATS}


def team_chances(d: Decision, set_id: int) -> dict[tuple[Seat, ...], Fraction]:
    """For every assignment of ``set_id`` within the seat's team, the chance it is right."""
    first = 3 * team_of(d.view.seat)
    ways = assignments(d.deduction.constraints, set_id)
    total = sum(ways.values())
    return {
        who: Fraction(ways.get(who, 0), total) for who in product(range(first, first + 3), repeat=6)
    }


@given(decisions(Phase.TURN))
@settings(max_examples=EXAMPLES, deadline=None)
def test_on_a_turn_it_calls_a_certain_set_or_makes_the_likeliest_ask(d: Decision) -> None:
    seat, deduction = d.view.seat, d.deduction
    options = best_options(d.view, deduction)
    certain = certain_calls(seat, deduction, d.view.scored_by)
    if certain:
        assert options == tuple(CALL_BASE + s for s in certain)
        return
    p = table(d)
    chances = {
        i: p[ask.card, ask.target]
        for i in d.view.legal
        if isinstance(ask := decode(seat, i, Phase.TURN), Ask)
    }
    top = max(chances.values())
    assert options == tuple(sorted(i for i, chance in chances.items() if chance == top))


def check_forced(d: Decision) -> None:
    """A run-out call is the set, and an assignment the holders, with the greatest chance of
    being right."""
    if d.view.phase is Phase.ASSIGN:
        assert d.view.call is not None
        chances = {
            encode(Assign(d.view.seat, who)): chance
            for who, chance in team_chances(d, d.view.call.set_id).items()
        }
    else:
        chances = {i: max(team_chances(d, i - CALL_BASE).values()) for i in d.view.legal}
    options = best_options(d.view, d.deduction)
    top = max(chances.values())
    assert options == tuple(sorted(i for i, chance in chances.items() if chance == top))


@given(decisions(Phase.RUNOUT, Phase.ASSIGN))
@settings(max_examples=EXAMPLES, deadline=None)
def test_a_forced_call_and_its_assignment_are_the_likeliest_right(d: Decision) -> None:
    check_forced(d)


@given(decisions(Phase.WINDOW, Phase.CHOOSE, Phase.VOTE, Phase.TURN), U64)
@settings(max_examples=EXAMPLES, deadline=None)
def test_beside_b1(d: Decision, rng_seed: int) -> None:
    """Windows, calls on a turn, the after-call choice and the vote are B1's: whatever B1
    does there is among B2's best options, and with one option they do the same."""
    options = best_options(d.view, d.deduction)
    theirs = b1_decide(d.view, d.deduction, SplitMix64(rng_seed))
    if d.view.phase is Phase.TURN and theirs < CALL_BASE:
        assert all(i < CALL_BASE for i in options)
        return
    assert theirs in options
    assert decide(d.view, d.deduction, SplitMix64(rng_seed)) == theirs


@given(decisions(), U64)
@settings(max_examples=EXAMPLES, deadline=None)
def test_the_distribution_is_uniform_over_the_best_options(d: Decision, rng_seed: int) -> None:
    options = best_options(d.view, d.deduction)
    chances = distribution(d.view, d.deduction)
    assert tuple(chances) == options
    assert set(chances.values()) == {Fraction(1, len(options))}
    assert set(options) <= set(d.view.legal)
    drawn = decide(d.view, d.deduction, SplitMix64(rng_seed))
    assert drawn == options[SplitMix64(rng_seed).below(len(options))]


def test_random_games_reach_every_phase_and_real_guesses() -> None:
    """The tests above draw from positions that include each phase, and forced calls and
    assignments whose best chance is below 1."""
    phases = frozenset(p for p in Phase if p is not Phase.OVER)
    seen: Counter[str] = Counter()
    for seed in range(12):
        for d in decisions_of(seed, 8, phases):
            seen[d.view.phase.name] += 1
            if d.view.phase is Phase.RUNOUT and seen["RUNOUT"] <= 5:
                check_forced(d)
            if d.view.phase is Phase.ASSIGN:
                assert d.view.call is not None
                chance, tied = likeliest_assignments(d.view.seat, d.view.call.set_id, d.deduction)
                seen["guess"] += 0 < chance < 1
                seen["lost"] += chance == 0
                seen["tied"] += 1 < len(tied) < 3**6
    for phase in phases:
        assert seen[phase.name] > 0, phase
    for kind in ("guess", "lost", "tied"):
        assert seen[kind] > 0, kind


# ---------------------------------------------------------------- its own games


@pytest.mark.parametrize(("setting", "seed"), [(FULL, 5), (NONE, 1)], ids=str)
def test_every_decision_in_its_games_against_the_truth(setting: MemorySetting, seed: int) -> None:
    """Six B2s with full memory; or, with none, three against B0s, whose games finish."""
    agent = b2(setting)
    others: list[Agent] = [agent] * 3 if setting is FULL else [B0()] * 3
    agents: list[Agent] = [agent] * 3 + others
    game = FishEnv()
    game.reset(seed=seed)
    streams = PolicyStreams(seed)
    seen: Counter[str] = Counter()
    while game.agents:
        for seat in SEATS:
            agent.observe(game.view(AGENTS[seat]))
        name = game.agent_selection
        if game.terminations[name] or game.truncations[name]:
            game.step(None)
            continue
        seat, state = seat_of(name), game.game
        view = game.view(name)
        chosen = agents[seat].act(view, streams.for_decision(seat, state.events))
        if agents[seat] is agent:
            action = decode(seat, chosen, state.phase)
            if isinstance(action, Declare | Call) and state.phase is not Phase.RUNOUT:
                seen["chosen call"] += 1
                holders = [state.holder(card) for card in set_cards(action.set_id)]
                assert all(h is not None and team_of(h) == team_of(seat) for h in holders)
            elif isinstance(action, Ask):
                seen["ask"] += 1
                deduction = agent.memory(seat).deduction
                chance = count(deduction.constraints).p(action.card, action.target)
                hit = state.holder(action.card) == action.target
                assert not (chance == 1 and not hit)
                assert not (chance == 0 and hit)
                seen["certain hit"] += chance == 1
        game.step(chosen)
    assert game.game.phase is Phase.OVER
    assert seen["ask"] > 0
    if setting is FULL:
        assert seen["chosen call"] > 0
        assert seen["certain hit"] > 0


# ---------------------------------------------------------------- particular positions


def _held(hands: dict[Seat, tuple[Card, ...]]) -> State:
    """Sets 1 and 2 left, held as ``hands`` says, with seat 0 to act after an event."""
    return dataclasses.replace(
        _late((12, 0, 0, 0, 0, 0)), hands=tuple(tuple(sorted(hands.get(s, ()))) for s in SEATS)
    )


def _late(sizes: tuple[int, ...]) -> State:
    """Two sets left, 1 and 2, dealt round so that seat s holds ``sizes[s]`` cards, with the
    turn at seat 0 and an event behind it."""
    cards = [*set_cards(1), *set_cards(2)]
    hands: list[tuple[Card, ...]] = []
    for size in sizes:
        hands.append(tuple(sorted(cards[:size])))
        cards = cards[size:]
    return dataclasses.replace(
        new_game(1),
        hands=tuple(hands),
        scored_by=tuple(None if s in (1, 2) else s % 2 for s in range(9)),
        phase=Phase.TURN,
        current=0,
        events=1,
    )


MISS = AskEvent(number=0, asker=1, target=3, card=0, success=False)
"""An event in a set no longer in play, so it says nothing about these cards."""


def test_it_asks_the_seat_with_more_cards_where_b1_is_indifferent() -> None:
    """Seat 0 remembers nothing. The nine cards it cannot see are with seats 1, 3 and 4, who
    hold 1, 6 and 2: an unseen card is with seat 3 with chance 6/9 and seat 4 with 2/9. B1
    weighs the three equally and picks either; B2 asks seat 3."""
    state = _late((3, 1, 0, 6, 2, 0))
    view = project(state, 0, MISS)
    d = Decision(state, view, ())
    p = table(d)
    card = next(c for c in set_cards(1) if c not in view.hand)
    assert (p[card, 3], p[card, 4]) == (Fraction(6, 9), Fraction(2, 9))
    options = best_options(view, d.deduction)
    targets = {ask.target for i in options if isinstance(ask := decode(0, i, Phase.TURN), Ask)}
    assert targets == {3}
    b1_asks = [
        decode(0, b1_decide(view, d.deduction, SplitMix64(seed)), Phase.TURN) for seed in range(40)
    ]
    b1_targets = {ask.target for ask in b1_asks if isinstance(ask, Ask)}
    assert b1_targets == {3, 4}


def test_a_set_wholly_in_hand_is_called_before_any_ask() -> None:
    state = _late((7, 1, 0, 2, 2, 0))
    view = project(state, 0, MISS)
    assert any(i < CALL_BASE for i in view.legal)
    assert best_options(view, deduce(view, ())) == (CALL_BASE + 1,)
    window = dataclasses.replace(
        view, phase=Phase.WINDOW, legal=(DECLARE_BASE + 1, DECLARE_BASE + 2, PASS_INDEX)
    )
    assert best_options(window, deduce(view, ())) == (DECLARE_BASE + 1,)


def test_the_chance_counts_the_deals_where_the_other_team_has_a_card() -> None:
    """Seat 0 holds five of set 2's cards. The seven it cannot see are one with seat 1 and six
    with seat 3, so its team has the sixth in one deal of seven: that is the chance, though in
    every deal where the team has the whole set the assignment is right."""
    state = _held(
        {0: set_cards(2)[:5], 1: (set_cards(1)[0],), 3: (set_cards(2)[5], *set_cards(1)[1:])}
    )
    view = project(state, 0, MISS)
    chance, tied = likeliest_assignments(0, 2, deduce(view, ()))
    assert chance == Fraction(1, 7)
    assert tied == ((0, 0, 0, 0, 0, 1),)


def test_an_assignment_that_cannot_be_right_is_drawn_from_all_the_teams() -> None:
    """Seat 0's team cannot hold the whole of set 2 if seat 3 is known to hold all of it."""
    state = _late((3, 3, 0, 6, 0, 0))
    view = project(state, 1, MISS)
    deduction = deduce(view, ())
    chance, tied = likeliest_assignments(3, 1, deduction)  # set 1 is with seats 0 and 1
    assert chance == 0
    assert len(tied) == 3**6
    assert all(team_of(s) == 1 for who in tied for s in who)


def test_it_never_plays_an_illegal_action() -> None:
    state = _late((3, 1, 0, 6, 2, 0))
    view = project(state, 0, MISS)
    deduction = deduce(view, ())
    with pytest.raises(IllegalChoiceError, match="nothing to choose from"):
        best_options(dataclasses.replace(view, legal=()), deduction)
    window = dataclasses.replace(view, phase=Phase.WINDOW, legal=())
    with pytest.raises(IllegalChoiceError, match="not all legal"):
        best_options(window, deduction)
    over = dataclasses.replace(view, phase=Phase.OVER)
    with pytest.raises(IllegalChoiceError, match="no decision"):
        best_options(over, deduction)
    assigning = dataclasses.replace(view, phase=Phase.ASSIGN)
    with pytest.raises(IllegalChoiceError, match="not this seat's"):
        best_options(assigning, deduction)
    passing = dataclasses.replace(window, legal=(DECLARE_BASE + 1, PASS_INDEX))
    assert best_options(passing, deduction) == (PASS_INDEX,)


# ---------------------------------------------------------------- symmetry (A1)


@st.composite
def card_maps(draw: st.DrawFn) -> CardMap:
    sets = draw(st.permutations(range(9)))
    return CardMap(sets, [draw(st.permutations(range(6))) for _ in range(9)])


maps = st.one_of(card_maps(), st.sampled_from(SEAT_MAPS).map(SeatMap))


@given(decisions(), maps)
@settings(max_examples=EXAMPLES * 2, deadline=None)
def test_the_best_options_relabel_in_every_phase(d: Decision, g: CardMap | SeatMap) -> None:
    view = d.view
    set_id = None if view.call is None else view.call.set_id
    image = g.map(view)
    options = best_options(image, deduce(image, [g.map(e) for e in d.events]))
    mine = best_options(view, d.deduction)
    assert options == tuple(sorted(g.map_index(view.seat, i, view.phase, set_id) for i in mine))
