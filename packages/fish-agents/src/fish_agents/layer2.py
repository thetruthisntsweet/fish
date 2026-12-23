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
Cards that nothing tells apart (the same seats allowed, no part in an open constraint) can be
placed in any order, so ``count`` sets the largest such group aside and places it at the end
with one multinomial coefficient per state instead of card by card (A4). Early in a game, and
whenever little is remembered, that is most of the cards.

Everything is a whole number, so the answers are exact and the same on every machine. The
constraints are Layer 1's own ``Constraints``, before it solves them, so the two layers answer
from the same facts by different methods and check each other.

**At the anchor and now.** The constraints describe the deal just before the first remembered
event. A card in play that has moved since is with the seat it moved to; one that has not is
still with its holder then. Every card that moved or left play since did so in public, so its
holder at the anchor is known too. So each fitting deal at the anchor gives one placement of
the cards now, and two different deals give two different placements: counting deals at the
anchor is counting what the hands may be now, each once. ``Count`` gives both.

**What else the same states give.** ``assignments``: for one set, how many fitting deals put
its six cards with each combination of holders, which the single-card counts cannot say.
``Deals``: the fitting deals numbered from 0, so that a uniformly random one is one uniformly
random number (RQ2's alternative hands).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import factorial
from typing import Final

from fish_rules.cards import CARDS, SEATS, Card, Hand, Seat, SetId, check_set, set_cards, set_of
from fish_rules.deduce.history import Constraints, HistoryError, constraints, seats_in
from fish_rules.events import Event
from fish_rules.rng import SplitMix64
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
    alike: tuple[Card, ...] = ()
    """Interchangeable cards left out of ``steps``: the same seats allowed, no part in any
    constraint still open. They go last, all at once (``_finish``)."""
    alike_seats: tuple[Seat, ...] = ()


def _plan(c: Constraints, last: SetId | None = None, *, group: bool = False) -> _Plan | None:
    """The plan for ``c``, or None if the placed cards alone show that no deal fits. The sets
    go in ascending order, except that ``last``, if given, goes last. With ``group``, the
    largest group of interchangeable cards is set aside as ``alike``."""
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
    alike: list[Card] = []
    if group:
        needed = {card for needs in open_needs.values() for _, pool in needs for card in pool}
        groups: dict[int, list[Card]] = {}
        for cards_of_set in undecided.values():
            for card in cards_of_set:
                if card not in needed:
                    groups.setdefault(c.allowed[card], []).append(card)
        alike = max(groups.values(), key=len, default=[])
        undecided = {s: [x for x in cards if x not in alike] for s, cards in undecided.items()}
    steps: list[_SetStep] = []
    for set_id in sorted(undecided.keys() | open_needs.keys(), key=lambda s: (s == last, s)):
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
    target = sum(n << (_BITS * seat) for seat, n in enumerate(room))
    seats = seats_in(c.allowed[alike[0]]) if alike else ()
    return _Plan(fixed, tuple(steps), target, tuple(alike), seats)


def _finish(plan: _Plan, states: _States) -> _States:
    """For each of ``states``, reached once every other card is placed, the ways to place the
    ``alike`` cards: n of them fill places left n_1, ..., n_k in n! / (n_1! ... n_k!) ways. A
    state is left out if a seat they may not go to still has a place."""
    out: _States = {}
    for state in states:
        left = plan.target - state
        ways = factorial(len(plan.alike))
        for seat in plan.alike_seats:
            places = (left >> (_BITS * seat)) & _FIELD
            ways //= factorial(places)
            left -= places << (_BITS * seat)
        if not left:
            out[state] = ways
    return out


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


def _forward(plan: _Plan | None) -> tuple[_Plan, list[list[_States]], _States]:
    """The plan; for each set, the states before each of its cards and, last, before its end;
    and the states after every set. Raises ``HistoryError`` if there is no plan."""
    if plan is None:
        raise HistoryError("no deal fits everything seen")
    before: list[list[_States]] = []
    states: _States = {0: 1}
    for step in plan.steps:
        layers = [states]
        for moves in step.moves:
            layers.append(_place(layers[-1], moves))
        before.append(layers)
        states = _end_set(layers[-1], step.full)
    return plan, before, states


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
    plan, before, states = _forward(_plan(c, group=True))
    finish = _finish(plan, states)
    total = sum(states[state] * ways for state, ways in finish.items())
    if not total:
        raise HistoryError("no deal fits everything seen")
    anchor = [[0] * len(SEATS) for _ in CARDS]
    for card, seat in plan.fixed.items():
        anchor[card][seat] = total
    # Of the n cards alike, one given card goes to a seat with n_t places left in n_t / n of
    # the ways to place them.
    for seat in plan.alike_seats:
        shift = _BITS * seat
        here = sum(
            states[state] * ways * (((plan.target - state) >> shift) & _FIELD)
            for state, ways in finish.items()
        ) // len(plan.alike)
        for card in plan.alike:
            anchor[card][seat] = here
    # Backward: from each state, the ways to finish; a state missing from ``finish`` has none.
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


def assignments(c: Constraints, set_id: SetId) -> dict[tuple[Seat, ...], int]:
    """For each combination of holders the six cards of ``set_id`` may have now, in card order,
    in how many deals that fit ``c`` they have it. The counts sum to the total; combinations no
    deal gives are left out; empty if the set is out of play. Raises ``HistoryError`` if no
    deal fits.

    The set goes last in the count. How many deals complete a combination then depends only on
    how many of its cards each seat takes: it is the ways the other sets leave exactly that
    much room."""
    check_set(set_id)
    cards = set_cards(set_id)
    plan = _plan(c, last=set_id)
    if plan is None:
        raise HistoryError("no deal fits everything seen")
    open_here = bool(plan.steps) and any(card in plan.steps[-1].cards for card in cards)
    others = plan.steps[:-1] if open_here else plan.steps
    states: _States = {0: 1}
    for step in others:
        for moves in step.moves:
            states = _place(states, moves)
        states = _end_set(states, step.full)
    here = plan.steps[-1] if open_here else _SetStep((), (), 0)
    found: dict[tuple[Seat, ...], int] = {}
    any_fit = False
    for chosen in product(*here.moves):
        met = 0
        left = plan.target
        for _, _, _, one, meets in chosen:
            met |= meets
            left -= one
        # A seat asked to take more than it needs leaves ``left`` negative, or a field above
        # any hand size, so it is no state's key.
        ways = states.get(left, 0) if met == here.full else 0
        if not ways:
            continue
        any_fit = True
        if not c.in_play[cards[0]]:
            continue
        holders = dict(zip(here.cards, (move[0] for move in chosen), strict=True))
        now: list[Seat] = []
        for card in cards:
            moved = c.moved[card]
            now.append(moved if moved is not None else holders.get(card, plan.fixed.get(card, -1)))
        key = tuple(now)
        found[key] = found.get(key, 0) + ways
    if not any_fit:
        raise HistoryError("no deal fits everything seen")
    return found


def hands_now(c: Constraints, deal: Sequence[Hand]) -> tuple[Hand, ...]:
    """The hands now if ``deal`` was the deal at the anchor: each card still in play with the
    seat it moved to, or else with its holder in ``deal``."""
    hands: list[list[Card]] = [[] for _ in SEATS]
    for seat, hand in enumerate(deal):
        for card in hand:
            if c.in_play[card]:
                moved = c.moved[card]
                hands[seat if moved is None else moved].append(card)
    return tuple(tuple(sorted(hand)) for hand in hands)


def uniform_below(rng: SplitMix64, n: int) -> int:
    """A uniform integer in [0, n) for any n >= 1. The method of ``SplitMix64.below`` on as many
    64-bit outputs, first one highest, as n needs; for n up to 2**64 it is ``below``."""
    if n < 1:
        raise ValueError(f"n must be at least 1, got {n}")
    words = max(1, ((n - 1).bit_length() + 63) // 64)
    threshold = ((1 << (64 * words)) - n) % n
    while True:
        x = 0
        for _ in range(words):
            x = x << 64 | rng.next_u64()
        if x >= threshold:
            return x % n


class Deals:
    """The deals at the anchor that fit ``constraints``, numbered 0 to ``total`` - 1.

    Built once with one forward pass; each deal is then read off by walking back from the last
    state, taking at each card the predecessor whose block of numbers holds the one asked for.
    The blocks are as long as the ways to reach each predecessor, so every fitting deal has
    exactly one number."""

    def __init__(self, c: Constraints) -> None:
        """Raises ``HistoryError`` if no deal fits ``c``."""
        self.constraints = c
        self._plan, self._before, states = _forward(_plan(c))
        self.total = states.get(self._plan.target, 0)
        if not self.total:
            raise HistoryError("no deal fits everything seen")

    def nth(self, number: int) -> tuple[Hand, ...]:
        """Deal ``number``: each seat's hand at the anchor."""
        if not 0 <= number < self.total:
            raise IndexError(f"deal {number} of {self.total}")
        hands: list[list[Card]] = [[] for _ in SEATS]
        for card, seat in self._plan.fixed.items():
            hands[seat].append(card)
        state = self._plan.target
        for step, layers in zip(reversed(self._plan.steps), reversed(self._before), strict=True):
            state |= step.full
            for card, moves, states in zip(
                reversed(step.cards), reversed(step.moves), reversed(layers[:-1]), strict=True
            ):
                seat, state, number = _step_back(state, number, moves, states)
                hands[seat].append(card)
        return tuple(tuple(sorted(hand)) for hand in hands)

    def draw(self, rng: SplitMix64) -> tuple[Hand, ...]:
        """A uniformly random fitting deal at the anchor; ``hands_now`` gives the hands now."""
        return self.nth(uniform_below(rng, self.total))


def _step_back(
    state: int, number: int, moves: Sequence[_Move], states: _States
) -> tuple[Seat, int, int]:
    """The seat the last card went to, the state before it and the number left within that
    state's block, for deal ``number`` among those that reach ``state``."""
    for seat, _, _, one, meets in moves:
        if state & meets != meets:
            continue
        # The constraint this card meets may have been met before it, or not.
        for before in (state - one, (state - one) & ~meets) if meets else (state - one,):
            ways = states.get(before, 0)
            if number < ways:
                return seat, before, number
            number -= ways
    raise AssertionError("a counted deal came from somewhere")  # pragma: no cover


def layer2(view: PlayerView, events: Sequence[Event], *, use_hand: bool = True) -> Count:
    """Layer 2 for ``view.seat``, from its view and the events it remembers, as Layer 1's
    ``deduce`` takes them; with ``use_hand`` False, for the public view. Raises
    ``HistoryError`` if the events do not fit the view."""
    return count(constraints(view, events, use_hand=use_hand))
