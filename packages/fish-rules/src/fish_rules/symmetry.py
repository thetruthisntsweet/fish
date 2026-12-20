"""Relabellings of cards and seats that the rules cannot tell apart (A1; docs/symmetry.md).

Two groups act on games:

- **Card maps** (``CardMap``): a shuffle ``sets`` of the nine sets with a shuffle ``within[s]``
  of the six cards inside each set s, sending card 6s + i to 6·sets[s] + within[s][i]. These
  form the wreath product S6 ≀ S9. No rule names a rank, a suit or a particular set (R.1.3,
  R.3.2, R.4), so each is an exact symmetry of the rules.
- **Seat maps** (``SeatMap``): the 18 seat permutations that keep teams together (R.1.1) and
  commute with the clockwise step within each team, sigma = (0 1 2)(3 4 5), that call priority uses
  (R.8.1): a rotation of each team's seats, optionally followed by the team swap s ↦ s + 3 mod
  6. They form ℤ₃ ≀ ℤ₂, of order 18, and are listed in ``SEAT_MAPS``.

``g.map(x)`` relabels ``x``: a card, set, seat or team (``card``, ``set_id``, ``seat``,
``team``), and any action, record, ``State``, ``PlayerView``, Layer 1 ``Constraints``,
``AtLeastOne`` or ``Deduction``. ``g.map_index`` relabels an action number through ``decode``
and ``encode``, since the numbering orders opponents and teammates by seat number and so is a
convention, not a rule. Every field of every object is either relabelled (its value is a card,
set, seat or team), permuted (it is indexed by one) or left alone (it is a counter, a phase, a
flag); sorted tuples are sorted again after relabelling.

An ``Assign`` names the holders of the called set's cards in card order, and the set is not in
the action, so mapping one needs the set: ``g.map(action, set_id=...)``. Everything else
carries what it needs.

The module relabels field by field and never calls the engine, so an engine bug cannot relabel
itself consistently (an import-linter contract keeps ``fish_rules.engine``, ``priority`` and
``playout`` out of its imports). Standard library only.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final, cast

from fish_rules.action_index import decode, encode
from fish_rules.cards import (
    CARDS_PER_SET,
    NUM_CARDS,
    NUM_SEATS,
    NUM_SETS,
    NUM_TEAMS,
    SEATS_PER_TEAM,
    Card,
    Hand,
    Seat,
    SetId,
    Team,
    team_seats,
)
from fish_rules.deduce.history import AtLeastOne, Constraints, SeatMask
from fish_rules.deduce.solve import Deduction
from fish_rules.events import (
    Action,
    Ask,
    AskEvent,
    Assign,
    AssignTimeout,
    Call,
    CallEvent,
    ChoiceEvent,
    ChoiceTimeout,
    Choose,
    CloseWindow,
    DeclarationDiscarded,
    Declare,
    Declared,
    GameOver,
    OpenWindow,
    Pass,
    Record,
    RunoutCallerSelected,
    SeedChose,
    Vote,
    VoteCast,
    WindowClosed,
    WindowOpened,
)
from fish_rules.state import PendingCall, PendingChoice, Phase, State, Window
from fish_rules.view import PlayerView, PublicCall, PublicChoice

type Permutation = tuple[int, ...]
"""``p[i]`` is the image of ``i``."""

type Relabellable = (
    Action | Record | State | PlayerView | Constraints | AtLeastOne | Deduction | Window
)


def _check_permutation(values: Sequence[int], size: int, what: str) -> Permutation:
    perm = tuple(values)
    if sorted(perm) != list(range(size)) or any(isinstance(v, bool) for v in perm):
        raise ValueError(f"{what} must be a permutation of range({size}), got {perm!r}")
    return perm


def _inverse(perm: Permutation) -> Permutation:
    out = [0] * len(perm)
    for i, image in enumerate(perm):
        out[image] = i
    return tuple(out)


def _then(first: Permutation, second: Permutation) -> Permutation:
    """``first``, then ``second``: i ↦ second[first[i]]."""
    return tuple(second[image] for image in first)


_IDENTITY_SETS: Final = tuple(range(NUM_SETS))
_IDENTITY_WITHIN: Final = tuple(range(CARDS_PER_SET))
_IDENTITY_SEATS: Final = tuple(range(NUM_SEATS))


# ---------------------------------------------------------------- the 18 seat maps (R.1.1, R.8.1)


def _seat_map(team0: int, team1: int, swap: bool) -> Permutation:
    """Rotate team 0's seats by ``team0`` and team 1's by ``team1`` (clockwise steps within each
    team), then swap the teams if ``swap``."""
    rotated = (*((i + team0) % 3 for i in range(3)), *(3 + (i + team1) % 3 for i in range(3)))
    return tuple((s + 3) % NUM_SEATS if swap else s for s in rotated)


SEAT_MAPS: Final[tuple[Permutation, ...]] = (
    (0, 1, 2, 3, 4, 5),
    (0, 1, 2, 4, 5, 3),
    (0, 1, 2, 5, 3, 4),
    (1, 2, 0, 3, 4, 5),
    (1, 2, 0, 4, 5, 3),
    (1, 2, 0, 5, 3, 4),
    (2, 0, 1, 3, 4, 5),
    (2, 0, 1, 4, 5, 3),
    (2, 0, 1, 5, 3, 4),
    (3, 4, 5, 0, 1, 2),
    (3, 4, 5, 1, 2, 0),
    (3, 4, 5, 2, 0, 1),
    (4, 5, 3, 0, 1, 2),
    (4, 5, 3, 1, 2, 0),
    (4, 5, 3, 2, 0, 1),
    (5, 3, 4, 0, 1, 2),
    (5, 3, 4, 1, 2, 0),
    (5, 3, 4, 2, 0, 1),
)
"""The 18 seat maps, each as ``perm[seat]``: listed, not computed; the tests derive them as the
team-preserving permutations that commute with sigma = (0 1 2)(3 4 5) (docs/symmetry.md §2)."""

assert (
    tuple(_seat_map(a, b, swap) for swap in (False, True) for a in range(3) for b in range(3))
    == SEAT_MAPS
)


# ---------------------------------------------------------------- the maps


class _Map:
    """What both kinds of map share: relabelling every object from four functions on cards,
    sets, seats and teams, and a shuffle of the cards within each set."""

    __slots__ = ()

    # Each kind of map supplies these four, and the shuffle within a set.
    def card(self, card: Card) -> Card:  # pragma: no cover - overridden
        raise NotImplementedError

    def set_id(self, set_id: SetId) -> SetId:  # pragma: no cover - overridden
        raise NotImplementedError

    def seat(self, seat: Seat) -> Seat:  # pragma: no cover - overridden
        raise NotImplementedError

    def team(self, team: Team) -> Team:  # pragma: no cover - overridden
        raise NotImplementedError

    def _within(self, set_id: SetId) -> Permutation:  # pragma: no cover - overridden
        raise NotImplementedError

    # ------------------------------------------------------------ helpers

    def hand(self, hand: Sequence[Card]) -> Hand:
        """The cards relabelled, sorted ascending, as hands are kept."""
        return tuple(sorted(self.card(card) for card in hand))

    def mask(self, mask: SeatMask) -> SeatMask:
        """A seat mask with its bits moved by the seat map."""
        out = 0
        for seat in range(NUM_SEATS):
            if mask >> seat & 1:
                out |= 1 << self.seat(seat)
        return out

    def _maybe_seat(self, seat: Seat | None) -> Seat | None:
        return None if seat is None else self.seat(seat)

    def _maybe_team(self, team: Team | None) -> Team | None:
        return None if team is None else self.team(team)

    def _maybe_set(self, set_id: SetId | None) -> SetId | None:
        return None if set_id is None else self.set_id(set_id)

    def _seats(self, seats: Sequence[Seat]) -> tuple[Seat, ...]:
        """Seats relabelled and sorted ascending."""
        return tuple(sorted(self.seat(seat) for seat in seats))

    def _per_seat[T](self, values: Sequence[T], f: Callable[[T], T] = lambda v: v) -> tuple[T, ...]:
        """A tuple indexed by seat, permuted: out[g(s)] = f(values[s])."""
        out: list[T] = list(values)
        for seat, value in enumerate(values):
            out[self.seat(seat)] = f(value)
        return tuple(out)

    def _per_set[T](self, values: Sequence[T], f: Callable[[T], T] = lambda v: v) -> tuple[T, ...]:
        """A tuple indexed by set, permuted: out[g(s)] = f(values[s])."""
        out: list[T] = list(values)
        for set_id, value in enumerate(values):
            out[self.set_id(set_id)] = f(value)
        return tuple(out)

    def _per_card[T](self, values: Sequence[T], f: Callable[[T], T] = lambda v: v) -> tuple[T, ...]:
        """A tuple indexed by card, permuted: out[g(c)] = f(values[c])."""
        out: list[T] = list(values)
        for card, value in enumerate(values):
            out[self.card(card)] = f(value)
        return tuple(out)

    def _per_card_of_set(self, set_id: SetId, values: Sequence[Seat]) -> tuple[Seat, ...]:
        """Six seats, one per card of ``set_id`` in card order (an assignment, a call's
        holders), relabelled and moved to their cards' new places in the image set."""
        if len(values) != CARDS_PER_SET:
            raise ValueError(f"a set has six cards, got {len(values)} holders")
        within = self._within(set_id)
        out: list[Seat] = list(values)
        for i, seat in enumerate(values):
            out[within[i]] = self.seat(seat)
        return tuple(out)

    def _per_member(self, team: Team, values: Sequence[Seat | None]) -> tuple[Seat | None, ...]:
        """One slot per member of ``team`` in seat order (a vote), each value relabelled and
        moved to its member's slot in the image team."""
        old, new = team_seats(team), team_seats(self.team(team))
        out: list[Seat | None] = [None] * SEATS_PER_TEAM
        for slot, member in enumerate(old):
            out[new.index(self.seat(member))] = self._maybe_seat(values[slot])
        return tuple(out)

    # ------------------------------------------------------------ objects

    def map[T: Relabellable](self, obj: T, *, set_id: SetId | None = None) -> T:
        """``obj`` relabelled. ``set_id`` is the called set, needed only for an ``Assign``."""
        return cast(T, self._map(obj, set_id))

    def _map(self, obj: Relabellable, set_id: SetId | None) -> Relabellable:
        match obj:
            case State():
                return self._state(obj)
            case PlayerView():
                return self._view(obj)
            case Constraints():
                return self._constraints(obj)
            case Deduction():
                return Deduction(
                    constraints=self._constraints(obj.constraints),
                    holders=self._per_card(obj.holders, self.mask),
                    anchor=self._per_card(obj.anchor, self.mask),
                    example=self._hands(obj.example),
                )
            case AtLeastOne():
                return AtLeastOne(self.seat(obj.seat), self.hand(obj.cards))
            case Window():
                return self._window(obj)
            case _:
                return self._action_or_record(obj, set_id)

    def _action_or_record(self, obj: Action | Record, set_id: SetId | None) -> Action | Record:
        match obj:
            # actions
            case Ask(seat=seat, target=target, card=card):
                return Ask(self.seat(seat), self.seat(target), self.card(card))
            case Call(seat=seat, set_id=s) | Declare(seat=seat, set_id=s):
                return type(obj)(self.seat(seat), self.set_id(s))
            case Pass(seat=seat):
                return Pass(self.seat(seat))
            case Assign(seat=seat, holders=holders):
                if set_id is None:
                    raise ValueError("mapping an Assign needs the called set: map(..., set_id=)")
                return Assign(self.seat(seat), self._per_card_of_set(set_id, holders))
            case Choose(seat=seat, chosen=chosen) | Vote(seat=seat, chosen=chosen):
                return type(obj)(self.seat(seat), self.seat(chosen))
            case OpenWindow() | CloseWindow() | AssignTimeout() | ChoiceTimeout():
                return obj
            # events
            case AskEvent():
                return AskEvent(obj.number, self.seat(obj.asker), self.seat(obj.target),
                                self.card(obj.card), obj.success)  # fmt: skip
            case CallEvent():
                return CallEvent(
                    number=obj.number,
                    caller=self.seat(obj.caller),
                    set_id=self.set_id(obj.set_id),
                    source=obj.source,
                    assignment=None
                    if obj.assignment is None
                    else self._per_card_of_set(obj.set_id, obj.assignment),
                    holders=self._per_card_of_set(obj.set_id, obj.holders),
                    correct=obj.correct,
                    scored_by=self.team(obj.scored_by),
                )
            case ChoiceEvent():
                return ChoiceEvent(obj.number, self.team(obj.team), self.seat(obj.seat))
            # other records
            case WindowOpened():
                return obj
            case Declared() | DeclarationDiscarded():
                return type(obj)(obj.window, self.seat(obj.seat), self.set_id(obj.set_id))
            case WindowClosed():
                return WindowClosed(obj.index, self._maybe_seat(obj.caller),
                                    self._maybe_set(obj.set_id))  # fmt: skip
            case RunoutCallerSelected():
                return RunoutCallerSelected(obj.window, self.seat(obj.seat))
            case VoteCast():
                return VoteCast(obj.call_event, self.seat(obj.seat), self.seat(obj.chosen))
            case SeedChose():
                return SeedChose(obj.call_event, self._seats(obj.among), self.seat(obj.chosen))
            case GameOver():
                return GameOver(obj.outcome, self._maybe_team(obj.winner))
            case _:  # pyright: ignore[reportUnnecessaryComparison]
                raise TypeError(f"cannot relabel a {type(obj).__name__}")

    def _hands(self, hands: Sequence[Sequence[Card]]) -> tuple[Hand, ...]:
        return self._per_seat([self.hand(hand) for hand in hands])

    def _window(self, window: Window) -> Window:
        return Window(
            index=window.index,
            declared=self._per_seat(window.declared, self._maybe_set),
            responded=self._per_seat(window.responded),
        )

    def _state(self, state: State) -> State:
        call, choice = state.call, state.choice
        return State(
            seed=state.seed,
            hands=self._hands(state.hands),
            scored_by=self._per_set(state.scored_by, self._maybe_team),
            phase=state.phase,
            current=self._maybe_seat(state.current),
            windows_opened=state.windows_opened,
            events=state.events,
            asks=state.asks,
            window=None if state.window is None else self._window(state.window),
            call=None
            if call is None
            else PendingCall(self.seat(call.caller), self.set_id(call.set_id), call.source),
            choice=None
            if choice is None
            else PendingChoice(
                team=self.team(choice.team),
                candidates=self._seats(choice.candidates),
                chooser=self._maybe_seat(choice.chooser),
                votes=self._votes(choice.team, choice.votes),
                call_event=choice.call_event,
            ),
            outcome=state.outcome,
        )

    def _votes(
        self, team: Team, votes: tuple[Seat | None, Seat | None, Seat | None]
    ) -> tuple[Seat | None, Seat | None, Seat | None]:
        a, b, c = self._per_member(team, votes)
        return (a, b, c)

    def _view(self, view: PlayerView) -> PlayerView:
        call, choice = view.call, view.choice
        set_id = None if call is None else call.set_id
        return PlayerView(
            seat=self.seat(view.seat),
            hand=self.hand(view.hand),
            hand_sizes=self._per_seat(view.hand_sizes),
            scored_by=self._per_set(view.scored_by, self._maybe_team),
            phase=view.phase,
            current=self._maybe_seat(view.current),
            call=None
            if call is None
            else PublicCall(self.seat(call.caller), self.set_id(call.set_id)),
            choice=None
            if choice is None
            else PublicChoice(
                team=self.team(choice.team),
                candidates=self._seats(choice.candidates),
                chooser=self._maybe_seat(choice.chooser),
                own_vote=self._maybe_seat(choice.own_vote),
            ),
            window_open=view.window_open,
            own_declaration=self._maybe_set(view.own_declaration),
            responded=view.responded,
            last_event=None if view.last_event is None else self.map(view.last_event),
            outcome=view.outcome,
            winner=self._maybe_team(view.winner),
            legal=tuple(
                sorted(self.map_index(view.seat, index, view.phase, set_id) for index in view.legal)
            ),
        )

    def _constraints(self, c: Constraints) -> Constraints:
        kept = [AtLeastOne(self.seat(a.seat), self.hand(a.cards)) for a in c.at_least_one]
        kept.sort(key=lambda a: (a.seat, a.cards[0] // CARDS_PER_SET))
        return Constraints(
            observer=self._maybe_seat(c.observer),
            start=c.start,
            sizes=self._per_seat(c.sizes),
            allowed=self._per_card(c.allowed, self.mask),
            at_least_one=tuple(kept),
            moved=self._per_card(c.moved, self._maybe_seat),
            in_play=self._per_card(c.in_play),
        )

    def map_index(self, seat: Seat, index: int, phase: Phase, set_id: SetId | None = None) -> int:
        """The number of the relabelled action, for the relabelled seat: ``index`` decoded for
        ``seat`` in ``phase``, relabelled, and encoded again. ``set_id`` is the called set,
        needed for an assignment."""
        action = decode(seat, index, phase)
        if isinstance(action, Assign):
            if set_id is None:
                raise ValueError("an assignment's number needs the called set")
            return encode(self.map(action, set_id=set_id))
        return encode(self.map(action))


@dataclass(frozen=True, slots=True, init=False)
class CardMap(_Map):
    """A card relabelling: set s goes to ``sets[s]``, and card i of set s (in card order) to
    card ``within[s][i]`` of that set. Seats and teams are left alone."""

    sets: Permutation
    within: tuple[Permutation, ...]

    def __init__(self, sets: Sequence[int], within: Sequence[Sequence[int]]) -> None:
        if len(within) != NUM_SETS:
            raise ValueError(f"a card map shuffles the cards of all {NUM_SETS} sets")
        object.__setattr__(self, "sets", _check_permutation(sets, NUM_SETS, "sets"))
        object.__setattr__(
            self,
            "within",
            tuple(
                _check_permutation(w, CARDS_PER_SET, f"within[{s}]") for s, w in enumerate(within)
            ),
        )

    @classmethod
    def identity(cls) -> CardMap:
        return cls(_IDENTITY_SETS, (_IDENTITY_WITHIN,) * NUM_SETS)

    def compose(self, other: CardMap) -> CardMap:
        """``self`` after ``other``: ``self.compose(other).map(x) == self.map(other.map(x))``."""
        return CardMap(
            _then(other.sets, self.sets),
            tuple(_then(other.within[s], self.within[other.sets[s]]) for s in range(NUM_SETS)),
        )

    def inverse(self) -> CardMap:
        inverse_sets = _inverse(self.sets)
        return CardMap(
            inverse_sets, tuple(_inverse(self.within[inverse_sets[s]]) for s in range(NUM_SETS))
        )

    def card(self, card: Card) -> Card:
        if isinstance(card, bool) or not 0 <= card < NUM_CARDS:
            raise ValueError(f"not a card: {card!r}")
        set_id, i = divmod(card, CARDS_PER_SET)
        return CARDS_PER_SET * self.sets[set_id] + self.within[set_id][i]

    def set_id(self, set_id: SetId) -> SetId:
        return self.sets[set_id]

    def seat(self, seat: Seat) -> Seat:
        return seat

    def team(self, team: Team) -> Team:
        return team

    def _within(self, set_id: SetId) -> Permutation:
        return self.within[set_id]


@dataclass(frozen=True, slots=True, init=False)
class SeatMap(_Map):
    """One of the 18 seat relabellings in ``SEAT_MAPS``: seat s goes to ``seats[s]``. Cards and
    sets are left alone."""

    seats: Permutation

    def __init__(self, seats: Sequence[int]) -> None:
        perm = tuple(seats)
        if perm not in SEAT_MAPS:
            raise ValueError(f"{perm!r} is not one of the 18 seat maps (R.1.1, R.8.1)")
        object.__setattr__(self, "seats", perm)

    @classmethod
    def identity(cls) -> SeatMap:
        return cls(_IDENTITY_SEATS)

    def compose(self, other: SeatMap) -> SeatMap:
        """``self`` after ``other``: ``self.compose(other).map(x) == self.map(other.map(x))``."""
        return SeatMap(_then(other.seats, self.seats))

    def inverse(self) -> SeatMap:
        return SeatMap(_inverse(self.seats))

    @property
    def swaps_teams(self) -> bool:
        return self.seats[0] >= SEATS_PER_TEAM

    def card(self, card: Card) -> Card:
        return card

    def set_id(self, set_id: SetId) -> SetId:
        return set_id

    def seat(self, seat: Seat) -> Seat:
        return self.seats[seat]

    def team(self, team: Team) -> Team:
        if isinstance(team, bool) or not 0 <= team < NUM_TEAMS:
            raise ValueError(f"not a team: {team!r}")
        return (NUM_TEAMS - 1 - team) if self.swaps_teams else team

    def _within(self, set_id: SetId) -> Permutation:
        return _IDENTITY_WITHIN
