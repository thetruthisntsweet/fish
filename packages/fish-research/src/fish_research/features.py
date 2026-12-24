"""What a B3 model may see: the one place its inputs are built (MMA13; docs/features.md).

A game is first reduced to a ``Table``, which holds only what everyone was shown: the numbered
events, whose turn followed each, and the public waits. Inputs are then built from a table, how
many of its events have been seen, and at most one hand. No function that builds inputs is given
a game, a state or a record, so a hidden field cannot reach a model by accident.

- ``corpus_table`` and ``synthetic_table`` read a game: its ``Table`` and, apart from it, the
  hands after each number of events. Hands are the belief head's targets and the seat's own hand.
- ``inputs(table, seen, seat, hand)`` is what ``seat`` knows after ``seen`` events. For a belief
  just after event n, ``seen`` is n + 1; for predicting event n's ask or choice, n. ``hand`` is
  the seat's own, or another that fits what was shown, for leakage. None gives the hand-blind
  head's inputs.
- ``inputs(..., assigning=True)`` is for predicting the assignment of the call that comes next: the
  caller, the set and the wait before the call are shown by then.
- ``without_waits`` and ``hide_waits`` take waits out of a table: every one for B3-no-time, some
  for training and the current-wait gain. ``with_waits`` puts the placebo's in.
- ``legal_asks`` is a mask on a model's output, never an input. ``scored_cards`` is the list of
  cards every belief model is scored on.
"""

from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction

from fish_agents.layer2 import count
from fish_research.synthetic import SyntheticGame
from fish_rules.cards import (
    CARDS,
    HAND_SIZE,
    NUM_SETS,
    SEATS,
    Card,
    Hand,
    Seat,
    SetId,
    Team,
    opponent_team,
    set_of,
    team_of,
    team_seats,
)
from fish_rules.corpus import CorpusGame, PublicWait, public_waits
from fish_rules.deduce.history import SeatMask
from fish_rules.deduce.solve import Deduction, deduce
from fish_rules.engine import replay
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent, Event, Record
from fish_rules.state import CallSource, Phase, State, new_game
from fish_rules.view import PlayerView

type Hands = tuple[Hand, ...]
type Chances = tuple[tuple[Fraction, ...], ...]


@dataclass(frozen=True, slots=True)
class Shown:
    """One numbered event as the table saw it. How a call came about is not kept, except in
    run-out, since only synthetic games have calls made straight from a turn."""

    event: Event
    turn: Seat | None
    """Whose turn follows; None while an after-call choice is due, and once the game is over."""
    wait: PublicWait | None
    """None: no waits were given, or this one is hidden."""


@dataclass(frozen=True, slots=True)
class Table:
    """Everything the table was shown. ``first`` has the first turn."""

    first: Seat
    shown: tuple[Shown, ...]


@dataclass(frozen=True, slots=True)
class Naming:
    """A call whose caller and set are shown and whose assignment is to come."""

    caller: Seat
    set_id: SetId
    waited_ms: int | None


@dataclass(frozen=True, slots=True)
class Public:
    """What everyone knows. ``holders`` is Layer 1's mask of possible seats for each card from the
    public view, ``chances`` Layer 2's probability of each card at each seat."""

    first: Seat
    shown: tuple[Shown, ...]
    turn: Seat | None
    hand_sizes: tuple[int, ...]
    scored_by: tuple[Team | None, ...]
    naming: Naming | None
    holders: tuple[SeatMask, ...]
    chances: Chances | None


@dataclass(frozen=True, slots=True)
class Own:
    """What the seat's hand adds: the hand, and Layers 1 and 2 from its own view."""

    hand: Hand
    holders: tuple[SeatMask, ...]
    chances: Chances | None


@dataclass(frozen=True, slots=True)
class Inputs:
    """A model's inputs. ``own`` is None for the hand-blind head."""

    seat: Seat
    public: Public
    own: Own | None


# ---------------------------------------------------------------- reading a game


def read(
    start: State,
    steps: Iterable[tuple[State, tuple[Record, ...]]],
    waits: Sequence[PublicWait] | None = None,
) -> tuple[Table, tuple[Hands, ...]]:
    """The table and the hands after 0, 1, 2, … events of the game that goes from ``start``
    through ``steps``, as ``replay`` yields them."""
    assert start.current is not None
    shown: list[Shown] = []
    hands: list[Hands] = [start.hands]
    for state, records in steps:
        for event in records:
            if not isinstance(event, AskEvent | CallEvent | ChoiceEvent):
                continue
            if isinstance(event, CallEvent) and event.source is CallSource.TURN:
                event = replace(event, source=CallSource.WINDOW)
            wait = None if waits is None else waits[len(shown)]
            shown.append(Shown(event, state.current, wait))
            hands.append(state.hands)
    return Table(start.current, tuple(shown)), tuple(hands)


def corpus_table(game: CorpusGame) -> tuple[Table, tuple[Hands, ...]]:
    """A corpus game's table, with its public waits, and its hands."""
    steps = replay(game.seed, [step.action for step in game.steps])
    return read(new_game(game.seed), steps, public_waits(game))


def synthetic_table(game: SyntheticGame) -> tuple[Table, tuple[Hands, ...]]:
    """A synthetic game's table, without waits, and its hands."""
    return read(new_game(game.seed), replay(game.seed, game.actions))


# ---------------------------------------------------------------- waits


def without_waits(table: Table) -> Table:
    """For B3-no-time: no wait, nor whether a timer ended a choice."""
    return hide_waits(table, range(len(table.shown)))


def hide_waits(table: Table, events: Collection[int]) -> Table:
    """The waits of these events hidden."""
    shown = (replace(s, wait=None) if n in events else s for n, s in enumerate(table.shown))
    return replace(table, shown=tuple(shown))


def with_waits(table: Table, waits: Sequence[PublicWait]) -> Table:
    """One wait for each event, for the placebo."""
    return replace(
        table,
        shown=tuple(replace(s, wait=w) for s, w in zip(table.shown, waits, strict=True)),
    )


# ---------------------------------------------------------------- inputs


def _counts(shown: Sequence[Shown]) -> tuple[tuple[int, ...], tuple[Team | None, ...]]:
    """The hand sizes and who scored each set, from the events alone."""
    sizes = [HAND_SIZE] * len(SEATS)
    scored: list[Team | None] = [None] * NUM_SETS
    for event in (s.event for s in shown):
        if isinstance(event, AskEvent) and event.success:
            sizes[event.asker] += 1
            sizes[event.target] -= 1
        elif isinstance(event, CallEvent):
            scored[event.set_id] = event.scored_by
            for holder in event.holders:
                sizes[holder] -= 1
    return tuple(sizes), tuple(scored)


def _deduce(shown: Sequence[Shown], seat: Seat, hand: Hand | None) -> Deduction:
    """Layer 1 from what was shown and ``hand``; from the public view if that is None."""
    sizes, scored = _counts(shown)
    events = [s.event for s in shown]
    view = PlayerView(
        seat=seat, hand=hand or (), hand_sizes=sizes, scored_by=scored, phase=Phase.TURN,
        current=None, call=None, choice=None, window_open=False, own_declaration=None,
        responded=False, last_event=events[-1] if events else None, outcome=None, winner=None,
        legal=(),
    )  # fmt: skip
    return deduce(view, events, use_hand=hand is not None)


def _chances(deduction: Deduction) -> Chances:
    counted = count(deduction.constraints)
    return tuple(tuple(Fraction(w, counted.total) for w in counted.ways(card)) for card in CARDS)


def inputs(
    table: Table,
    seen: int,
    seat: Seat,
    hand: Hand | None,
    *,
    assigning: bool = False,
    chances: bool = False,
) -> Inputs:
    """What ``seat``, holding ``hand``, knows after ``seen`` events; without a hand, what
    everyone knows. ``chances`` adds Layer 2, which costs far more than the rest. Raises
    ``HistoryError`` if ``hand`` does not fit what was shown."""
    if not 0 <= seen <= len(table.shown):
        raise ValueError(f"the table was shown {len(table.shown)} events, not {seen}")
    shown = table.shown[:seen]
    naming = None
    if assigning:
        call = table.shown[seen] if seen < len(table.shown) else None
        if call is None or not isinstance(call.event, CallEvent) or call.event.caller != seat:
            raise ValueError(f"event {seen} is not a call by seat {seat}")
        waited = None if call.wait is None else call.wait.waited_ms
        naming = Naming(seat, call.event.set_id, waited)
    sizes, scored = _counts(shown)
    outside = _deduce(shown, seat, None)
    public = Public(
        first=table.first,
        shown=shown,
        turn=shown[-1].turn if shown else table.first,
        hand_sizes=sizes,
        scored_by=scored,
        naming=naming,
        holders=outside.holders,
        chances=_chances(outside) if chances else None,
    )
    if hand is None:
        return Inputs(seat, public, None)
    mine = _deduce(shown, seat, hand)
    own = Own(hand, mine.holders, _chances(mine) if chances else None)
    return Inputs(seat, public, own)


# ---------------------------------------------------------------- outside the inputs


def deduced(table: Table, seen: int, seat: Seat, hand: Hand | None) -> Deduction:
    """Layer 1 behind ``inputs`` with the same arguments: its ``constraints`` are what Layer 2
    counts, for whole sets (``fish_research.wholeset``) and for drawing other hands."""
    return _deduce(table.shown[:seen], seat, hand)


def legal_asks(public: Public, seat: Seat, hand: Hand) -> tuple[tuple[Seat, Card], ...]:
    """The asks the rules allow ``seat`` with ``hand`` (R.3.2), to mask a model's output."""
    mine = set(map(set_of, hand))
    cards = [card for card in CARDS if set_of(card) in mine and card not in hand]
    targets = [t for t in team_seats(opponent_team(team_of(seat))) if public.hand_sizes[t]]
    return tuple((target, card) for target in targets for card in cards)


def scored_cards(public: Public, hand: Hand) -> tuple[Card, ...]:
    """The cards every belief model is scored on for a seat holding ``hand``: in play, not in the
    hand, and with no public place."""
    return tuple(
        card for card in CARDS if public.holders[card].bit_count() > 1 and card not in hand
    )
