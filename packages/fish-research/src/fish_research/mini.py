"""Fish for any number of seats, sets and cards (GT2; docs/miniature.md).

``fish_rules`` is fixed at 54 cards, and an exact solution needs far fewer (docs/size.md §6). This
is the same game for any ``Shape``: asks (R.3), calls and their scoring (R.4), the choice after a
call (R.5), run-out (R.6), the end (R.7) and the limit on asks (R.8.2). ``Shape(3, 9, 6, 5)`` is
Fish itself, and the tests play it beside the real engine.

What the real engine settles by votes, windows and priority is left to the caller of this module,
who says which seat calls, which seat takes the turn after a call, and which seat calls in a
run-out.

A **miniature** (``Mini``) is a shape, a limit on asks and who may call: only the player whose turn
it is, or anyone after every event as in Fish. ``layers`` counts how large one is, by listing its
public histories with the deals that fit each.
"""

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from itertools import product
from math import prod
from typing import Final

from fish_research.size import Shape

type Place = tuple[int | None, ...]
"""For each card, the seat holding it, or None once it has left play."""


class Stage(StrEnum):
    TURN = "turn"
    CHOICE = "choice"
    """The team ``side`` says which of its seats holding cards takes the turn (R.5.1)."""
    RUNOUT = "run-out"
    """Only the team ``side`` holds cards, and calls what is left (R.6.2)."""
    OVER = "over"


@dataclass(frozen=True, slots=True)
class Table:
    """A position. ``turn``: whose turn it is, or None in a choice, a run-out or at the end.
    ``scored``: for each set, the team that scored it, or None while it is in play."""

    place: Place
    scored: tuple[int | None, ...]
    turn: int | None
    stage: Stage = Stage.TURN
    side: int | None = None
    asks: int = 0


@dataclass(frozen=True, slots=True)
class Mini:
    """``limit``: the ask that ends an unfinished game. ``anyone``: whether every seat may call
    after every event, or only the player whose turn it is. ``before``: sets already scored for each
    team when the game starts, so that a real game's last sets can be a miniature."""

    shape: Shape
    limit: int
    anyone: bool = False
    before: tuple[int, int] = (0, 0)

    def __post_init__(self) -> None:
        if self.limit < 1:
            raise ValueError("a game has at least one ask")
        if max(self.before) >= self.shape.to_win:
            raise ValueError("a team has already won")


def team(g: Shape, seat: int) -> int:
    """Which team a seat is on: the first ``g.team`` seats are team 0."""
    return seat // g.team


def cards_of(g: Shape, set_id: int) -> range:
    return range(set_id * g.set_size, (set_id + 1) * g.set_size)


def hand(place: Place, seat: int) -> tuple[int, ...]:
    return tuple(card for card, holder in enumerate(place) if holder == seat)


def deals(g: Shape) -> Iterator[Place]:
    """Every deal, once."""
    room = [g.hand] * g.seats
    placed: list[int] = []

    def deal() -> Iterator[Place]:
        if len(placed) == g.sets * g.set_size:
            yield tuple(placed)
            return
        for seat in range(g.seats):
            if room[seat]:
                room[seat] -= 1
                placed.append(seat)
                yield from deal()
                placed.pop()
                room[seat] += 1

    return deal()


def start(m: Mini, place: Place, turn: int) -> Table:
    return Table(place, (None,) * m.shape.sets, turn)


def points(m: Mini, t: Table) -> tuple[int, int]:
    """Sets each team has, those before the miniature began included."""
    return (m.before[0] + t.scored.count(0), m.before[1] + t.scored.count(1))


def winner(m: Mini, t: Table) -> int | None:
    """The team that has won, or None."""
    a, b = points(m, t)
    return 0 if a >= m.shape.to_win else 1 if b >= m.shape.to_win else None


def asks(m: Mini, t: Table) -> tuple[tuple[int, int], ...]:
    """The turn player's asks, as (seat asked, card): an opponent with cards, a card it lacks, in a
    set it holds a card of (R.3.1, R.3.2). They depend only on its own hand and what is public."""
    if t.stage is not Stage.TURN:
        return ()
    g, me = m.shape, t.turn
    assert me is not None
    held = {card // g.set_size for card in hand(t.place, me)}
    targets = [s for s in range(g.seats) if team(g, s) != team(g, me) and s in t.place]
    return tuple(
        (target, card)
        for target in targets
        for set_id in sorted(held)
        for card in cards_of(g, set_id)
        if t.place[card] != me
    )


def _settle(m: Mini, t: Table) -> Table:
    """The run-out, if only one team holds cards."""
    g = m.shape
    holding = {team(g, seat) for seat in t.place if seat is not None}
    if len(holding) == 1:
        return replace(t, turn=None, stage=Stage.RUNOUT, side=holding.pop())
    return t


def ask(m: Mini, t: Table, target: int, card: int) -> tuple[Table, bool]:
    """The position after an ask, and whether it hit. A hit moves the card and keeps the turn; a
    miss gives the turn to the seat asked (R.3). The limit ends the game at once (R.8.2)."""
    if (target, card) not in asks(m, t):
        raise ValueError("not a legal ask")
    hit = t.place[card] == target
    place = (*t.place[:card], t.turn, *t.place[card + 1 :]) if hit else t.place
    t = replace(t, place=place, turn=t.turn if hit else target, asks=t.asks + 1)
    if t.asks >= m.limit:
        return replace(t, turn=None, stage=Stage.OVER), hit
    return _settle(m, t), hit


def call(m: Mini, t: Table, caller: int, set_id: int, named: Sequence[int]) -> Table:
    """The position after ``caller`` calls a set, naming one of its team for each card. Right, it
    scores for the caller's team; wrong in any card, for the other (R.4)."""
    g = m.shape
    side = team(g, caller)
    if t.stage not in (Stage.TURN, Stage.RUNOUT) or t.scored[set_id] is not None:
        raise ValueError("no call of that set now")
    if t.stage is Stage.RUNOUT and side != t.side:
        raise ValueError("only the team holding cards calls in a run-out")
    if len(named) != g.set_size or any(team(g, seat) != side for seat in named):
        raise ValueError("a call names one of the caller's team for each card")
    cards = cards_of(g, set_id)
    won = side if all(t.place[c] == s for c, s in zip(cards, named, strict=True)) else 1 - side
    place = tuple(None if card in cards else holder for card, holder in enumerate(t.place))
    scored = (*t.scored[:set_id], won, *t.scored[set_id + 1 :])
    t = replace(t, place=place, scored=scored, turn=None, stage=Stage.CHOICE, side=won)
    if winner(m, t) is not None or None not in scored:
        return replace(t, stage=Stage.OVER, side=None)
    return _settle(m, t)


def may_choose(m: Mini, t: Table) -> tuple[int, ...]:
    """The seats that can be given the turn: the scoring team's, holding cards (R.5.1)."""
    if t.stage is not Stage.CHOICE:
        return ()
    return tuple(s for s in range(m.shape.seats) if team(m.shape, s) == t.side and s in t.place)


def choose(m: Mini, t: Table, seat: int) -> Table:
    if seat not in may_choose(m, t):
        raise ValueError("that seat cannot be given the turn")
    return replace(t, turn=seat, stage=Stage.TURN, side=None)


def sensible(m: Mini, place: Place, caller: int, set_id: int) -> tuple[tuple[int, ...], ...]:
    """The assignments that agree with the caller's own hand. Any other is sure to be wrong."""
    g = m.shape
    mates = [s for s in range(g.seats) if team(g, s) == team(g, caller) and s != caller]
    return tuple(product(*([caller] if place[c] == caller else mates for c in cards_of(g, set_id))))


# ---------------------------------------------------------------- how large


@dataclass(frozen=True, slots=True)
class Layer:
    """The game before its next ask, when it has had some number of asks and no call.
    ``histories``: public histories. ``states``: those with the deal. ``turns``: information sets
    of the player whose turn it is. ``windows``: those of every seat. ``asks``: the choices of ask
    at ``turns``."""

    histories: int
    states: int
    turns: int
    windows: int
    asks: int


type Fitting = Mapping[Place, Table]
"""The deals that fit a public history, each with the position it has reached."""


def after_ask(m: Mini, fits: Fitting) -> Iterator[tuple[tuple[int, int, bool], dict[Place, Table]]]:
    """Every (seat asked, card, hit) that can come next, with the deals that then fit."""
    out: dict[tuple[int, int, bool], dict[Place, Table]] = {}
    for deal, t in fits.items():
        for target, card in asks(m, t):
            now, hit = ask(m, t, target, card)
            out.setdefault((target, card, hit), {})[deal] = now
    yield from out.items()


def layers(m: Mini, most: int) -> list[Layer]:
    """The size after 0, 1, 2, ... asks with no call made, from any deal and seat 0's turn, up to
    the last ask or until a layer has more than ``most`` states, which is not counted."""
    g = m.shape
    now: list[Fitting] = [{place: start(m, place, 0) for place in deals(g)}]
    out: list[Layer] = []
    while True:
        turns = windows = choices = 0
        for fits in now:
            mine: dict[tuple[int, tuple[int, ...]], int] = {}
            everyone: set[tuple[int, tuple[int, ...]]] = set()
            for t in fits.values():
                if t.turn is not None:
                    mine.setdefault((t.turn, hand(t.place, t.turn)), len(asks(m, t)))
                everyone.update((s, hand(t.place, s)) for s in range(g.seats))
            turns += len(mine)
            choices += sum(mine.values())
            windows += len(everyone)
        out.append(Layer(len(now), sum(map(len, now)), turns, windows, choices))
        if len(out) == m.limit:
            break  # the next ask ends the game
        after: list[Fitting] = []
        states = 0
        for fits in now:
            for _, then in after_ask(m, fits):
                states += len(then)
                after.append(then)
            if states > most:
                return out
        now = after
    return out


A: Final = Shape(team=2, sets=1, set_size=4, to_win=1)
B: Final = Shape(team=2, sets=2, set_size=2, to_win=2)
C: Final = Shape(team=2, sets=2, set_size=4, to_win=2)
D: Final = Shape(team=3, sets=1, set_size=6, to_win=5)
"""Real Fish's last set, with ``before=(4, 4)``."""
E: Final = Shape(team=3, sets=2, set_size=3, to_win=2)
"""With ``before=(1, 1)``, the next call decides the game."""


def assignments(g: Shape) -> int:
    """How many ways a call can name its team."""
    return prod([g.team] * g.set_size)
