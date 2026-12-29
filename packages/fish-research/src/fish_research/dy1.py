"""DY1: why B1 needs memory to finish (DY1 Finishing Plan §3; docs/dy1.md).

A B1 game ends only when calls end it (R.7.1), and B1 calls a set only when it can prove where
all six cards are (docs/agents.md). A game that reaches 1,000 asks stops unfinished (R.8.2).
This module describes a game's course in terms of what can and cannot end it.

**Each open set's state**, from the true hands:

- ``WHOLE``: one hand holds all six, so its holder can call it.
- ``TEAM_SPLIT``: one team holds all six, in two or three hands.
- ``ACROSS``: both teams hold some.

**The lock.** A position is locked when at least one set is open, every open set is
``TEAM_SPLIT``, and none is ``WHOLE`` or ``ACROSS``. Then every legal ask fails: an asker must
hold a card of the set and ask an opponent (R.3.2), and the opponents hold none. A failed ask
moves no card, so a locked game changes only by calls.

Cards move only by successful asks, and a call only takes a set out of play, so **a locked
game stays locked**: from then on only calls change it, and it finishes only if enough of the
locked sets are proved before 1,000 asks.

**A game's course** (``Course``): the asks and how many succeeded, how many were made locked
and unlocked, when the game locked and what it then needed, the calls (when, whether locked,
which team, how), the asks since the last successful one, what followed each missed ask, and
each open set's state at the end.

**Claim A** (``known_without_memory``, ``proves_without_memory``). With no events, Layer 1 sees
only the seat's hand, the hand sizes and the scored sets (R.2.2), and every card the seat does
not hold may be with any other seat that holds cards. Any two such seats can swap a card and
keep their hand sizes, so a seat knows where an unseen card is only when exactly one other seat
holds cards. So a seat with no memory proves an open set only if it holds the set whole or only
one other seat holds cards; in a locked game in which both teams hold cards neither can happen,
and no call is ever made: the game reaches 1,000 asks.

**Claim B** (``proof_length``). With memory, the failed asks themselves place cards: an ask for
card c says the asker lacks c, and a miss says the target lacks it too. ``proof_length`` is the
fewest of the latest events from which a seat's Layer 1 still proves a set.

**The lock as a chain** (``lock_rate``, ``predicted_finish``). Once locked, suppose each locked
set is proved at the same rate per ask, independently of the others and of how long the game
has been locked. ``lock_rate`` is that rate's estimate (sets proved while locked, over the asks
made locked times the sets then open). A locked game finishes when a team proves the sets it still
needs, or when a team has none left: then it has no cards, asking ends, and the other team must
call the rest, right or wrong (R.6.2). ``predicted_finish`` is the chance of either before 1,000
asks. ``rates_by_age`` measures how the rate really changes with the asks since the lock.

Calls that R.6.2 forces are not proofs. The first version counted them as proofs and left out
that running out of cards ends a game (D178).
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Final, cast

from fish_agents.b1 import b1
from fish_agents.memory import MemorySetting
from fish_agents.play import play_game
from fish_rules.cards import SEATS, Card, Seat, set_cards, team_of
from fish_rules.codec import action_from_data
from fish_rules.deduce.solve import deduce
from fish_rules.engine import apply
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.state import CallSource, Outcome, State, new_game
from fish_rules.view import PlayerView, project

ASK_LIMIT: Final = 1_000
"""R.8.2: a game that reaches this many asks stops unfinished."""

RUNOUT: Final = str(CallSource.RUNOUT)


class SetState(StrEnum):
    """Where an open set's six cards are."""

    WHOLE = "whole"
    TEAM_SPLIT = "team-split"
    ACROSS = "across"


def set_states(state: State) -> dict[int, SetState]:
    """Each open set's state, by set."""
    holder = {card: seat for seat, hand in enumerate(state.hands) for card in hand}
    out: dict[int, SetState] = {}
    for set_id in state.sets_in_play():
        seats = {holder[card] for card in set_cards(set_id)}
        if len(seats) == 1:
            out[set_id] = SetState.WHOLE
        elif len({team_of(seat) for seat in seats}) == 1:
            out[set_id] = SetState.TEAM_SPLIT
        else:
            out[set_id] = SetState.ACROSS
    return out


def locked_hands(state: State) -> bool:
    """Whether every open set is held by one team, split between teammates (and one is open),
    whether or not the game is over."""
    states = set_states(state)
    return bool(states) and all(s is SetState.TEAM_SPLIT for s in states.values())


def locked(state: State) -> bool:
    """Whether the game is locked: not over, and ``locked_hands``. A game that ends with a
    call can leave its last sets split within teams; that is not a lock."""
    return state.outcome is None and locked_hands(state)


def known_without_memory(view: PlayerView) -> dict[Card, Seat]:
    """Claim A's lemma: with no events, the unseen cards whose holder a seat knows, and the
    holder. All of them when exactly one other seat holds cards, and none otherwise."""
    others = [seat for seat in SEATS if seat != view.seat and view.hand_sizes[seat]]
    if len(others) != 1:
        return {}
    mine = set(view.hand)
    return {
        card: others[0]
        for set_id, scorer in enumerate(view.scored_by)
        if scorer is None
        for card in set_cards(set_id)
        if card not in mine
    }


def proves(view: PlayerView, events: Sequence[Event], set_id: int) -> bool:
    """Whether the seat's Layer 1, from ``view`` and ``events``, puts all six cards of
    ``set_id`` with its own team, as B1 needs to call it (docs/agents.md)."""
    d = deduce(view, events)
    team = team_of(view.seat)
    for card in set_cards(set_id):
        holder = d.known(card)
        if holder is None or team_of(holder) != team:
            return False
    return True


def proves_without_memory(state: State, last: Event, seat: Seat, set_id: int) -> bool:
    """Whether ``seat``, remembering nothing, proves ``set_id`` in ``state``, where ``last`` is
    the latest event (every view shows it, R.2.2; with none, Layer 1 takes the view as the
    deal)."""
    return proves(project(state, seat, last), (), set_id)


def proof_length(view: PlayerView, events: Sequence[Event], set_id: int) -> int | None:
    """The fewest of the latest ``events`` from which the seat still proves ``set_id``, or
    None if even all of them do not. Knowledge only grows with the events remembered, so the
    fewest is found by bisection."""
    if not proves(view, events, set_id):
        return None
    low, high = 0, len(events)
    while low < high:
        mid = (low + high) // 2
        if proves(view, events[len(events) - mid :] if mid else (), set_id):
            high = mid
        else:
            low = mid + 1
    return low


@dataclass(frozen=True, slots=True)
class Call:
    """A call: after how many asks, whether the position was locked, the caller's team, how
    it was made (R.4.2, R.4.3, R.6.2) and whether it was right."""

    after_asks: int
    locked: bool
    team: int
    source: str
    correct: bool

    @property
    def proof(self) -> bool:
        """Made in a lock and not forced by R.6.2, so B1 had proved it."""
        return self.locked and self.source != RUNOUT


@dataclass(frozen=True, slots=True)
class LockStart:
    """When a game locked: after how many asks, and for each team the sets it still needed to
    win (5 less its score, R.7.1) and the locked sets it held."""

    after_asks: int
    need: tuple[int, int]
    held: tuple[int, int]

    @property
    def waiting(self) -> bool:
        """Both teams hold cards. If one has none, the game ends without another ask (R.6.2)."""
        return min(self.held) > 0


@dataclass(frozen=True, slots=True)
class Course:
    """One game's course; see the module docstring. ``set_asks_locked``: the asks made locked,
    each counted once for every set then open. ``after_miss``: of the asks that came straight
    after a missed ask, how many, how many asked for the same card, and how many of those hit."""

    seed: int
    finished: bool
    asks: int
    hits: int
    asks_locked: int
    asks_unlocked: int
    successes_locked: int
    lock_entries: int
    locked_at_end: bool
    since_last_success: int
    calls: tuple[Call, ...]
    end_states: tuple[tuple[int, str], ...]
    lock: LockStart | None
    set_asks_locked: int
    after_miss: tuple[int, int, int]


def _lock_start(state: State, asks: int) -> LockStart:
    held = [0, 0]
    holder = {card: seat for seat, hand in enumerate(state.hands) for card in hand}
    for set_id in state.sets_in_play():
        held[team_of(holder[set_cards(set_id)[0]])] += 1
    return LockStart(asks, (5 - state.score(0), 5 - state.score(1)), (held[0], held[1]))


def course(
    seed: int, actions: Sequence[Mapping[str, object]], start: State | None = None
) -> Course:
    """The course of the game dealt from ``seed`` with ``actions`` (as a record stores them),
    from ``start`` if given (for tests). Each ask is counted as locked or not by the position
    just before it: an ask that locks the game was made unlocked."""
    state = new_game(seed) if start is None else start
    asks = hits = asks_locked = successes_locked = lock_entries = last_success = 0
    set_asks_locked = 0
    follows = [0, 0, 0]
    previous: Event | None = None
    was_locked = locked(state)
    lock = _lock_start(state, 0) if was_locked else None
    lock_entries += was_locked
    calls: list[Call] = []
    for data in actions:
        before = locked(state)
        open_sets = len(state.sets_in_play())
        state, records = apply(state, action_from_data(data))
        for record in records:
            if isinstance(record, AskEvent):
                asks += 1
                hits += record.success
                asks_locked += before
                set_asks_locked += open_sets if before else 0
                if record.success:
                    last_success = asks
                    successes_locked += before
                if isinstance(previous, AskEvent) and not previous.success:
                    same = record.card == previous.card
                    follows[0] += 1
                    follows[1] += same
                    follows[2] += same and record.success
                previous = record
            elif isinstance(record, CallEvent):
                calls.append(
                    Call(asks, before, team_of(record.caller), str(record.source), record.correct)
                )
                previous = record
        now = locked(state)
        if now and not was_locked:
            lock_entries += 1
            lock = lock or _lock_start(state, asks)
        was_locked = now
    return Course(
        seed=seed,
        finished=state.outcome is Outcome.FINISHED,
        asks=asks,
        hits=hits,
        asks_locked=asks_locked,
        asks_unlocked=asks - asks_locked,
        successes_locked=successes_locked,
        lock_entries=lock_entries,
        locked_at_end=state.outcome is not Outcome.FINISHED and locked_hands(state),
        since_last_success=asks - last_success,
        calls=tuple(calls),
        end_states=tuple(sorted((s, str(v)) for s, v in set_states(state).items())),
        lock=lock,
        set_asks_locked=set_asks_locked,
        after_miss=(follows[0], follows[1], follows[2]),
    )


def lock_rate(courses: Sequence[Course]) -> float | None:
    """The rate per open set per ask at which locked sets are proved: proofs made locked over
    ``set_asks_locked``, pooled. None if no ask was made locked."""
    exposure = sum(c.set_asks_locked for c in courses)
    if not exposure:
        return None
    return sum(call.proof for c in courses for call in c.calls) / exposure


def _at_least(n: int, k: int, p: float) -> float:
    """P(Binomial(n, p) >= k)."""
    if k <= 0:
        return 1.0
    return sum(math.comb(n, j) * p**j * (1 - p) ** (n - j) for j in range(k, n + 1))


def predicted_finish(lock: LockStart, rate: float, asks: int | None = None) -> float:
    """Under the chain, the chance a game that locked as ``lock`` describes finishes within
    ``asks`` asks of the lock (all those left, if not given): some team proves the sets it needs, or
    all it holds, each locked set being proved by then with chance 1 - (1 - rate) ** asks,
    independently."""
    left = ASK_LIMIT - lock.after_asks if asks is None else min(asks, ASK_LIMIT - lock.after_asks)
    p = 1 - (1 - rate) ** left
    miss = 1.0
    for need, held in zip(lock.need, lock.held, strict=True):
        miss *= 1 - _at_least(held, min(need, held), p)
    return 1 - miss


AGES: Final = (0, 10, 30, 100, 300, ASK_LIMIT)


@dataclass(frozen=True, slots=True)
class Age:
    """Sets proved between ``after`` and ``upto`` asks into a lock, and the chances to: open sets at
    the lock if ``upto`` is 0, and asks times the sets then open if not."""

    after: int
    upto: int
    proved: int
    chances: int


def rates_by_age(courses: Sequence[Course]) -> tuple[Age, ...]:
    """How often locked sets are proved, by how many asks the game has been locked. The first is
    at the lock itself, before another ask. Only locks with both teams holding cards."""
    proved, chances = [0] * len(AGES), [0] * len(AGES)
    for c in courses:
        if c.lock is None or not c.lock.waiting:
            continue
        ages = [call.after_asks - c.lock.after_asks for call in c.calls if call.proof]
        chances[0] += sum(c.lock.held)
        for i, upto in enumerate(AGES):
            after = AGES[i - 1] if i else -1
            proved[i] += sum(after < age <= upto for age in ages)
            if i:
                chances[i] += sum(
                    sum(c.lock.held) - sum(age < ask for age in ages)
                    for ask in range(after + 1, min(upto, c.asks_locked) + 1)
                )
    return tuple(
        Age(AGES[i - 1] if i else 0, upto, proved[i], chances[i]) for i, upto in enumerate(AGES)
    )


def locked_proof_lengths(memory: MemorySetting, seed: int) -> list[int | None]:
    """Play six B1s with ``memory`` from ``seed``; for each call a B1 chose to make while the
    game was locked, the fewest of the latest events from which the caller still proves the
    set (``proof_length``). Every seat is shown every event (R.2.2), so a seat with last-k
    memory remembers the latest k."""
    record = play_game([b1(memory) for _ in SEATS], seed)
    keep = memory.remembered
    state, last = new_game(seed), None
    events: list[Event] = []
    out: list[int | None] = []
    for data in cast("list[Mapping[str, object]]", record["actions"]):
        before, before_last = state, last
        state, records = apply(state, action_from_data(data))
        for r in records:
            if isinstance(r, CallEvent) and str(r.source) != RUNOUT and locked(before):
                view = project(before, r.caller, before_last)
                seen = events if keep is None else events[-keep:] if keep else []
                out.append(proof_length(view, seen, r.set_id))
            if isinstance(r, AskEvent | CallEvent | ChoiceEvent):
                events.append(r)
                last = r
    return out


def play_course(memory: MemorySetting, seed: int) -> Course:
    """Play six B1s with ``memory`` from ``seed`` and describe the game's course."""
    record = play_game([b1(memory) for _ in range(6)], seed)
    return course(seed, cast("list[Mapping[str, object]]", record["actions"]))


def wilson(successes: int, trials: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """The Wilson score interval for a proportion (95% by default)."""
    if trials <= 0:
        raise ValueError("no trials")
    p = successes / trials
    centre = (p + z * z / (2 * trials)) / (1 + z * z / trials)
    half = (
        z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / (1 + z * z / trials)
    )
    return max(0.0, centre - half), min(1.0, centre + half)


@dataclass(frozen=True, slots=True)
class Summary:
    """One memory setting's games. ``unfinished_locked`` and ``unfinished_churning``: the
    unfinished games that ended locked and that did not. ``end_states``: over unfinished
    games, how many open sets ended in each state. ``calls_forced``: calls made locked that R.6.2
    forced. ``waiting``: the locks with both teams holding cards. ``locked_predicted`` is over
    these, since a lock with one team out of cards finishes at once. ``ages``: ``rates_by_age``."""

    games: int
    finished: int
    interval: tuple[float, float]
    mean_asks: float
    ever_locked: int
    unfinished_locked: int
    unfinished_churning: int
    asks_locked: int
    asks_unlocked: int
    successes_locked: int
    lock_entries: int
    calls_locked: int
    calls_forced: int
    calls_unlocked: int
    wrong_calls: int
    median_since_last_success: float | None
    end_states: dict[str, int]
    hits: int
    asks: int
    locked_games: int
    locked_finished: int
    waiting_games: int
    waiting_finished: int
    rate: float | None
    locked_predicted: float | None
    after_miss: tuple[int, int, int]
    ages: tuple[Age, ...]


def summarize(courses: Sequence[Course]) -> Summary:
    """Pool one setting's games."""
    if not courses:
        raise ValueError("nothing to summarize")
    unfinished = [c for c in courses if not c.finished]
    since = sorted(c.since_last_success for c in unfinished)
    median = None
    if since:
        mid = len(since) // 2
        median = float(since[mid]) if len(since) % 2 else (since[mid - 1] + since[mid]) / 2
    end_states = {str(s): 0 for s in SetState}
    for c in unfinished:
        for _, s in c.end_states:
            end_states[s] += 1
    finished = sum(c.finished for c in courses)
    calls = [call for c in courses for call in c.calls]
    rate = lock_rate(courses)
    locks = [c for c in courses if c.lock is not None]
    waiting = [c for c in locks if c.lock is not None and c.lock.waiting]
    predicted = None
    if rate is not None:
        predicted = sum(predicted_finish(c.lock, rate) for c in waiting if c.lock is not None)
    follows = [sum(c.after_miss[i] for c in courses) for i in range(3)]
    return Summary(
        games=len(courses),
        finished=finished,
        interval=wilson(finished, len(courses)),
        mean_asks=sum(c.asks for c in courses) / len(courses),
        ever_locked=sum(c.lock_entries > 0 for c in courses),
        unfinished_locked=sum(c.locked_at_end for c in unfinished),
        unfinished_churning=sum(not c.locked_at_end for c in unfinished),
        asks_locked=sum(c.asks_locked for c in courses),
        asks_unlocked=sum(c.asks_unlocked for c in courses),
        successes_locked=sum(c.successes_locked for c in courses),
        lock_entries=sum(c.lock_entries for c in courses),
        calls_locked=sum(call.locked for call in calls),
        calls_forced=sum(call.locked and not call.proof for call in calls),
        calls_unlocked=sum(not call.locked for call in calls),
        wrong_calls=sum(not call.correct for call in calls),
        median_since_last_success=median,
        end_states=end_states,
        hits=sum(c.hits for c in courses),
        asks=sum(c.asks for c in courses),
        locked_games=len(locks),
        locked_finished=sum(c.finished for c in locks),
        waiting_games=len(waiting),
        waiting_finished=sum(c.finished for c in waiting),
        rate=rate,
        locked_predicted=predicted,
        after_miss=(follows[0], follows[1], follows[2]),
        ages=rates_by_age(courses),
    )
