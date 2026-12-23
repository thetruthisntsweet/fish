"""Layer 2: the deals that fit everything a seat has seen, counted exactly (T5.3, D133).

Layer 1 (``fish_rules.deduce``) says which seats may hold each card. Layer 2 counts: how many
deals fit the same constraints, and in how many of them each card is with each seat. Every
fitting deal weighs the same, so a card's probability of being with a seat is the ratio of the
two counts. This is B2's belief, the rules-only reference of RQ1. It is not a model of play: a
deal under which the asks seen would have been likelier weighs no more than another.

**The count** goes card by card, set by set. After some cards the state is how many of them
each seat has received, with a mask of which of the current set's "held at least one of these"
constraints are met; at the end of a set only the states that meet them all go on. A forward
pass counts the ways to reach each state, a backward pass the ways to finish from it, and their
products give every card's count with every seat. docs/cc1.md proves how few states there are.

Everything is a whole number, so the answers are exact and the same on every machine. The
constraints are Layer 1's own ``Constraints``, before it solves them, so the two layers answer
from the same facts by different methods and check each other.

**At the anchor and now.** The constraints describe the deal just before the first remembered
event. A card in play that has moved since is with the seat it moved to; one that has not is
still with its holder then. ``Count`` gives both.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Final

from fish_rules.cards import CARDS, SEATS, Card, Seat, set_of
from fish_rules.deduce.history import Constraints, HistoryError, constraints, seats_in
from fish_rules.events import Event
from fish_rules.view import PlayerView

_BITS: Final = 6
"""Bits per seat in a packed state: a seat receives at most 54 cards, below 64."""
_FIELD: Final = (1 << _BITS) - 1
_MASK_SHIFT: Final = _BITS * len(SEATS)
_COUNTS: Final = (1 << _MASK_SHIFT) - 1

type _States = dict[int, int]
"""A packed state (cards received per seat, the set's mask above them) -> a number of ways."""

type _Move = tuple[Seat, int, int, int, int]
"""One seat a card may go to: the seat, the shift of its field in a state, the cards it still
needs, one card in its field, and the bit of the constraint the card then meets, or 0."""


@dataclass(frozen=True, slots=True)
class _SetStep:
    """One set's share of the count: its undecided cards, where each may go, and the mask
    that must be full at its end."""

    cards: tuple[Card, ...]
    moves: tuple[tuple[_Move, ...], ...]
    full: int


@dataclass(frozen=True, slots=True)
class _Plan:
    """The count laid out: the cards with one possible seat, already placed, and the rest set
    by set. ``target``: the state in which every seat has the cards it still needs."""

    fixed: Mapping[Card, Seat]
    steps: tuple[_SetStep, ...]
    target: int


def _plan(c: Constraints) -> _Plan | None:
    """The plan for ``c``, or None if the placed cards alone show that no deal fits."""
    room = list(c.sizes)
    fixed: dict[Card, Seat] = {}
    undecided: dict[int, list[Card]] = {}
    for card in CARDS:
        seats = seats_in(c.allowed[card])
        if len(seats) == 1:
            fixed[card] = seats[0]
            room[seats[0]] -= 1
        elif seats:
            undecided.setdefault(set_of(card), []).append(card)
    if min(room) < 0:
        return None
    open_needs: dict[int, list[tuple[Seat, frozenset[Card]]]] = {}
    for need in c.at_least_one:
        if any(fixed.get(card) == need.seat for card in need.cards):
            continue
        open_needs.setdefault(set_of(need.cards[0]), []).append((need.seat, frozenset(need.cards)))
    steps: list[_SetStep] = []
    for set_id in sorted(undecided.keys() | open_needs.keys()):
        cards = tuple(undecided.get(set_id, ()))
        needs = open_needs.get(set_id, [])
        moves: list[tuple[_Move, ...]] = []
        for card in cards:
            options: list[_Move] = []
            for seat in seats_in(c.allowed[card]):
                meets = 0
                for bit, (needy, pool) in enumerate(needs):
                    if needy == seat and card in pool:
                        meets |= 1 << (_MASK_SHIFT + bit)
                if room[seat]:
                    shift = _BITS * seat
                    options.append((seat, shift, room[seat], 1 << shift, meets))
            moves.append(tuple(options))
        steps.append(_SetStep(cards, tuple(moves), ((1 << len(needs)) - 1) << _MASK_SHIFT))
    return _Plan(fixed, tuple(steps), sum(n << (_BITS * seat) for seat, n in enumerate(room)))


def _place(states: _States, moves: Sequence[_Move]) -> _States:
    """The states after one more card, from the states before it. Skipping full seats only
    saves work: counts never fall, so an overfull state could not reach the target anyway. It
    is what keeps the states within docs/cc1.md's bound."""
    after: _States = {}
    for _, shift, room, one, meets in moves:
        for state, ways in states.items():
            if (state >> shift) & _FIELD < room:
                new = (state + one) | meets
                after[new] = after.get(new, 0) + ways
    return after


def _end_set(states: _States, full: int) -> _States:
    """The states that meet every constraint of the set just finished, its mask cleared."""
    if not full:
        return states
    return {state & _COUNTS: ways for state, ways in states.items() if state & full == full}


def count_deals(c: Constraints) -> int:
    """How many deals at the anchor fit ``c``; 0 if none does."""
    plan = _plan(c)
    if plan is None:
        return 0
    states: _States = {0: 1}
    for step in plan.steps:
        for moves in step.moves:
            states = _place(states, moves)
        states = _end_set(states, step.full)
    return states.get(plan.target, 0)


@dataclass(frozen=True, slots=True)
class Count:
    """The exact count for ``constraints``.

    ``total``: how many deals at the anchor fit, always at least 1.
    ``anchor``: for each card and seat, in how many of them the seat holds the card at the
    anchor; all 0 for cards out of play then.
    """

    constraints: Constraints
    total: int
    anchor: tuple[tuple[int, ...], ...]

    def ways(self, card: Card) -> tuple[int, ...]:
        """For each seat, in how many fitting deals it holds ``card`` now. They sum to
        ``total``, or are all 0 if ``card`` is out of play."""
        c = self.constraints
        if not c.in_play[card]:
            return (0,) * len(SEATS)
        moved = c.moved[card]
        if moved is not None:
            return tuple(self.total if seat == moved else 0 for seat in SEATS)
        return self.anchor[card]

    def p(self, card: Card, seat: Seat) -> Fraction:
        """The probability that ``seat`` holds ``card`` now, every fitting deal equally
        likely."""
        return Fraction(self.ways(card)[seat], self.total)


def count(c: Constraints) -> Count:
    """Every card's exact count with every seat under ``c``. Raises ``HistoryError`` if no
    deal fits."""
    plan = _plan(c)
    if plan is None:
        raise HistoryError("no deal fits everything seen")
    # Forward: for each set, the states before each of its cards and, last, before its end.
    before: list[list[_States]] = []
    states: _States = {0: 1}
    for step in plan.steps:
        layers = [states]
        for moves in step.moves:
            layers.append(_place(layers[-1], moves))
        before.append(layers)
        states = _end_set(layers[-1], step.full)
    total = states.get(plan.target, 0)
    if not total:
        raise HistoryError("no deal fits everything seen")
    anchor = [[0] * len(SEATS) for _ in CARDS]
    for card, seat in plan.fixed.items():
        anchor[card][seat] = total
    # Backward: from each state, the ways to finish; a state missing from ``finish`` has none.
    finish: _States = {plan.target: 1}
    for step, layers in zip(reversed(plan.steps), reversed(before), strict=True):
        full = step.full
        finish = {
            state: ways
            for state in layers[-1]
            if state & full == full and (ways := finish.get(state & _COUNTS, 0))
        }
        for card, moves, states in zip(
            reversed(step.cards), reversed(step.moves), reversed(layers[:-1]), strict=True
        ):
            ends: _States = {}
            for seat, shift, room, one, meets in moves:
                here = 0
                for state, ways in states.items():
                    if (state >> shift) & _FIELD < room:
                        rest = finish.get((state + one) | meets, 0)
                        if rest:
                            here += ways * rest
                            ends[state] = ends.get(state, 0) + rest
                anchor[card][seat] = here
            finish = ends
    return Count(c, total, tuple(tuple(row) for row in anchor))


def layer2(view: PlayerView, events: Sequence[Event], *, use_hand: bool = True) -> Count:
    """Layer 2 for ``view.seat``, from its view and the events it remembers, as Layer 1's
    ``deduce`` takes them; with ``use_hand`` False, for the public view. Raises
    ``HistoryError`` if the events do not fit the view."""
    return count(constraints(view, events, use_hand=use_hand))
