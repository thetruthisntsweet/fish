"""Fish for any number of seats, sets and cards (``fish_research.mini``; GT2; docs/miniature.md).

- **Fish itself**: whole random games played beside the real engine, comparing at every step the
  hands, the turn, the score, the legal asks and calls, who may be given the turn, and the end;
  website-style limits aside, those are all the rules a miniature has.
- **Real Fish's last set** at 4-4, which is miniature D, beside the real engine too.
- **Two sets of two**, where an empty hand, a run-out and a tie happen at once, move by move.
- **The sizes** against every game of the small shapes listed whole, and docs/size.md's bounds.
"""

import itertools
import math
from collections.abc import Iterable, Iterator
from dataclasses import replace

import pytest

from fish_research.mini import (
    A,
    B,
    C,
    D,
    Mini,
    Stage,
    Table,
    ask,
    asks,
    assignments,
    call,
    choose,
    deals,
    hand,
    layers,
    may_choose,
    points,
    sensible,
    start,
    team,
    winner,
)
from fish_research.size import FISH, Shape, histories
from fish_research.size import deals as how_many_deals
from fish_rules.cards import CARDS, SEATS, TEAMS, team_of
from fish_rules.engine import apply, legal_actions
from fish_rules.events import (
    Action,
    Ask,
    AskEvent,
    Assign,
    Call,
    CallEvent,
    ChoiceEvent,
    CloseWindow,
    Declare,
    OpenWindow,
    Pass,
    Vote,
)
from fish_rules.playout import random_game
from fish_rules.rng import SplitMix64
from fish_rules.state import MAX_ASKS, Outcome, Phase, State, new_game

WHOLE = Mini(FISH, MAX_ASKS)


def same(m: Mini, t: Table, real: State, first: int) -> None:
    """The two engines agree on everything a miniature has. ``first`` as in ``beside``."""
    held = tuple(tuple(card + 6 * first for card in hand(t.place, seat)) for seat in SEATS)
    assert held == real.hands
    assert points(m, t) == (real.score(TEAMS[0]), real.score(TEAMS[1]))
    assert t.asks == real.asks
    if real.phase is Phase.OVER:
        assert t.stage is Stage.OVER
        assert (winner(m, t) is not None) == (real.outcome is Outcome.FINISHED)
    elif real.phase in (Phase.CHOOSE, Phase.VOTE):
        assert real.choice is not None
        assert t.stage is Stage.CHOICE
        assert may_choose(m, t) == real.choice.candidates
    elif real.phase is Phase.RUNOUT:
        assert real.current is not None
        assert t.stage is Stage.RUNOUT
        assert t.side == team(m.shape, real.current)
    elif real.phase is Phase.TURN:
        assert (t.stage, t.turn) == (Stage.TURN, real.current)
        assert real.current is not None
        mine = {
            (a.target, a.card - 6 * first)
            for a in legal_actions(real, real.current)
            if isinstance(a, Ask)
        }
        assert set(asks(m, t)) == mine


def beside(m: Mini, t: Table, real: State, actions: Iterable[Action], first: int = 0) -> Table:
    """Play ``actions`` in both engines. ``first``: the set the miniature's own begin at."""
    same(m, t, real, first)
    for action in actions:
        real, records = apply(real, action)
        for record in records:
            match record:
                case AskEvent():
                    t, hit = ask(m, t, record.target, record.card - 6 * first)
                    assert hit == record.success
                case CallEvent():
                    side = [s for s in SEATS if team_of(s) == team_of(record.caller)]
                    named = record.assignment or next(  # out of time: a wrong call (R.4.3)
                        n for n in itertools.product(side, repeat=6) if n != record.holders
                    )
                    t = call(m, t, record.caller, record.set_id - first, named)
                    assert t.scored[record.set_id - first] == TEAMS.index(record.scored_by)
                case ChoiceEvent():
                    t = choose(m, t, record.seat)
                case _:
                    pass
        same(m, t, real, first)
    return t


@pytest.mark.parametrize("seed", range(12))
def test_whole_games_of_fish_beside_the_real_engine(seed: int) -> None:
    real = new_game(seed)
    owners = {card: seat for seat in SEATS for card in real.hands[seat]}
    assert real.current is not None
    t = start(WHOLE, tuple(owners[card] for card in CARDS), real.current)
    t = beside(WHOLE, t, real, random_game(seed, seed + 100))
    assert t.stage is Stage.OVER


def last_set() -> State:
    """Real Fish with one set left at 4-4 and one card each: every player is dealt one card of each
    set, so all eight calls before are wrong, and they are made by each side in turn."""
    real = replace(new_game(5), hands=tuple(tuple(c for c in CARDS if c % 6 == s) for s in SEATS))
    for set_id in range(8):
        caller = real.current
        assert caller is not None
        real, _ = apply(real, OpenWindow())
        for seat in SEATS:
            real, _ = apply(real, Declare(seat, set_id) if seat == caller else Pass(seat))
        real, _ = apply(real, CloseWindow())
        real, _ = apply(real, Assign(caller, (caller,) * 6))
        others = [s for s in SEATS if team_of(s) != team_of(caller)]
        for seat in others:
            real, _ = apply(real, Vote(seat, others[0]))
    return real


@pytest.mark.parametrize("seed", range(25))
def test_the_last_set_beside_the_real_engine(seed: int) -> None:
    """Miniature D from the real position: asks, then a call by anyone, right if it can be."""
    real = last_set()
    assert (real.score(TEAMS[0]), real.score(TEAMS[1])) == (4, 4)
    assert real.current is not None
    m = Mini(D, MAX_ASKS, anyone=True, before=(4, 4))
    rng = SplitMix64(seed)

    def actions() -> Iterator[Action]:
        nonlocal real
        for _ in range(60):
            if real.phase is not Phase.TURN:
                break
            quiet = [OpenWindow(), *(Pass(s) for s in SEATS), CloseWindow()]
            assert real.current is not None
            after = real
            for action in quiet:
                after, _ = apply(after, action)
            options = [a for a in legal_actions(after, real.current) if isinstance(a, Ask)]
            for action in (*quiet, rng.choice(options)):
                real, _ = apply(real, action)
                yield action
        holders = tuple(next(s for s in SEATS if c in real.hands[s]) for c in range(48, 54))
        if real.phase is Phase.RUNOUT:
            assert real.current is not None
            caller = real.current
            yield Call(caller, 8)
        else:
            caller = rng.below(6)
            yield OpenWindow()
            yield from (Declare(s, 8) if s == caller else Pass(s) for s in SEATS)
            yield CloseWindow()
        side = [s for s in SEATS if team_of(s) == team_of(caller)]
        right = holders if all(h in side for h in holders) else (caller,) * 6
        yield Assign(caller, right)

    place = tuple(card % 6 for card in range(48, 54))
    t = beside(m, start(m, place, real.current), real, actions(), first=8)
    assert t.stage is Stage.OVER
    assert winner(m, t) is not None


def test_two_sets_of_two_move_by_move() -> None:
    """Cards 0 and 1 are one set, 2 and 3 the other. Seats 0 and 1 play seats 2 and 3."""
    m = Mini(B, 5)
    t = start(m, (0, 2, 1, 3), 0)
    assert asks(m, t) == ((2, 1), (3, 1))  # only the other card of its own set, from an opponent
    missed, hit = ask(m, t, 3, 1)
    assert (hit, missed.turn, missed.place) == (False, 3, t.place)
    taken, hit = ask(m, t, 2, 1)
    assert (hit, taken.turn, taken.place) == (True, 0, (0, 0, 1, 3))
    assert asks(m, taken) == ()  # it holds its whole set, so it can only call
    # Right: seat 0 is out of cards, so only seat 1 can be given the turn.
    called = call(m, taken, 0, 0, (0, 0))
    assert (points(m, called), called.stage, may_choose(m, called)) == ((1, 0), Stage.CHOICE, (1,))
    then = choose(m, called, 1)
    assert asks(m, then) == ((3, 3),)  # seat 2 has no cards, so it cannot be asked
    over, hit = ask(m, then, 3, 3)
    assert (hit, over.stage, over.side) == (True, Stage.RUNOUT, 0)  # one team has every card
    with pytest.raises(ValueError, match="run-out"):
        call(m, over, 2, 1, (2, 2))
    end = call(m, over, 0, 1, (1, 1))
    assert (points(m, end), end.stage, winner(m, end)) == ((2, 0), Stage.OVER, 0)
    # Wrong: the other team scores and chooses. Then a tie, with no winner.
    wrong = call(m, t, 1, 0, (0, 0))
    assert (points(m, wrong), may_choose(m, wrong)) == ((0, 1), (3,))
    tie = call(m, choose(m, wrong, 3), 2, 1, (3, 3))
    assert (points(m, tie), tie.stage, winner(m, tie)) == ((1, 1), Stage.OVER, None)


def test_a_call_can_bring_the_run_out() -> None:
    """Seat 1 holds the whole second set, so any call of the first leaves one team with cards."""
    m = Mini(B, 5)
    t = start(m, (0, 2, 1, 1), 0)
    for caller, named, score in ((0, (0, 0), (0, 1)), (2, (2, 2), (1, 0))):  # both wrong
        after = call(m, t, caller, 0, named)
        assert (points(m, after), after.stage, after.side) == (score, Stage.RUNOUT, 0)
        assert may_choose(m, after) == ()


def test_what_is_refused() -> None:
    m = Mini(B, 5)
    t = start(m, (0, 2, 1, 3), 0)
    for target, card in ((1, 1), (2, 0), (2, 3)):  # a teammate, its own card, a set it has none of
        with pytest.raises(ValueError, match="legal ask"):
            ask(m, t, target, card)
    with pytest.raises(ValueError, match="names one of"):
        call(m, t, 0, 0, (0, 2))
    with pytest.raises(ValueError, match="given the turn"):
        choose(m, t, 1)
    with pytest.raises(ValueError, match="no call"):
        call(m, call(m, t, 0, 0, (0, 0)), 0, 1, (0, 0))
    with pytest.raises(ValueError, match="already won"):
        Mini(D, 5, before=(5, 4))
    with pytest.raises(ValueError, match="at least one ask"):
        Mini(D, 0, before=(4, 4))


def test_the_limit_ends_the_game_at_once() -> None:
    m = Mini(B, 1)
    t, hit = ask(m, start(m, (0, 2, 1, 3), 0), 2, 1)
    assert (hit, t.stage, winner(m, t)) == (True, Stage.OVER, None)


def test_sensible_calls() -> None:
    m = Mini(D, 9, before=(4, 4))
    place = (0, 0, 1, 2, 3, 4)
    assert len(sensible(m, place, 0, 0)) == 2**4
    assert all(named[:2] == (0, 0) and 0 not in named[2:] for named in sensible(m, place, 0, 0))
    assert sensible(Mini(A, 9), (0, 0, 1, 1), 1, 0) == ((0, 0, 1, 1),)
    assert [assignments(g) for g in (A, B, C, D)] == [16, 4, 16, 729]


@pytest.mark.parametrize("g", [A, B, C, D])
def test_every_deal_once(g: Shape) -> None:
    every = list(deals(g))
    assert len(every) == len(set(every)) == how_many_deals(g)
    assert all(place.count(seat) == g.hand for place in every for seat in range(g.seats))


@pytest.mark.parametrize(("g", "limit"), [(A, 4), (B, 6), (D, 2)])
def test_the_sizes_against_every_game_listed(g: Shape, limit: int) -> None:
    """Each deal played out on its own, and what the table and each seat saw gathered in sets."""
    m = Mini(g, limit, before=(4, 4) if g is D else (0, 0))
    seen = [(set[object](), set[object](), set[object](), set[object]()) for _ in range(limit)]
    many = [0] * limit

    def play(place: tuple[int | None, ...], t: Table, events: tuple[object, ...]) -> None:
        if t.stage is Stage.OVER:
            return
        public, turns, windows, choices = seen[t.asks]
        public.add(events)
        many[t.asks] += 1
        windows.update((events, s, hand(t.place, s)) for s in range(g.seats))
        if t.turn is not None:
            turns.add((events, hand(t.place, t.turn)))
        for target, card in asks(m, t):
            choices.add((events, hand(t.place, t.turn or 0), target, card))
            now, hit = ask(m, t, target, card)
            play(place, now, (*events, (target, card, hit)))

    for place in deals(g):
        play(place, start(m, place, 0), ())
    sizes = layers(m, 10**6)
    assert [x.histories for x in sizes] == [len(x[0]) for x in seen]
    assert [x.states for x in sizes] == many
    assert [x.turns for x in sizes] == [len(x[1]) for x in seen]
    assert [x.windows for x in sizes] == [len(x[2]) for x in seen]
    assert [x.asks for x in sizes] == [len(x[3]) for x in seen]
    for n, x in enumerate(sizes):
        assert x.histories * g.seats <= histories(n, g).high


def test_the_sizes_stop_where_they_are_told() -> None:
    assert len(layers(Mini(A, 6), 700)) == 3  # 24, 144, 672, and then 2,976 states
    assert math.prod(x.states for x in layers(Mini(A, 2), 10**6)) == 24 * 144
