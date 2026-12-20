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

**A game's course** (``Course``): the asks, how many were made locked and unlocked, how often
the game entered the lock, the calls (when, whether locked, which team, how), the asks since
the last successful one, and each open set's state at the end.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Final, cast

from fish_agents.b1 import b1
from fish_agents.memory import MemorySetting
from fish_agents.play import play_game
from fish_rules.cards import set_cards, team_of
from fish_rules.codec import action_from_data
from fish_rules.engine import apply
from fish_rules.events import AskEvent, CallEvent
from fish_rules.state import Outcome, State, new_game

ASK_LIMIT: Final = 1_000
"""R.8.2: a game that reaches this many asks stops unfinished."""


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


def locked(state: State) -> bool:
    """Whether every open set is held by one team, split between teammates (and one is open)."""
    states = set_states(state)
    return bool(states) and all(s is SetState.TEAM_SPLIT for s in states.values())


@dataclass(frozen=True, slots=True)
class Call:
    """A call: after how many asks, whether the position was locked, the caller's team, how
    it was made (R.4.2, R.4.3, R.6.2) and whether it was right."""

    after_asks: int
    locked: bool
    team: int
    source: str
    correct: bool


@dataclass(frozen=True, slots=True)
class Course:
    """One game's course; see the module docstring."""

    seed: int
    finished: bool
    asks: int
    asks_locked: int
    asks_unlocked: int
    successes_locked: int
    lock_entries: int
    locked_at_end: bool
    since_last_success: int
    calls: tuple[Call, ...]
    end_states: tuple[tuple[int, str], ...]


def course(
    seed: int, actions: Sequence[Mapping[str, object]], start: State | None = None
) -> Course:
    """The course of the game dealt from ``seed`` with ``actions`` (as a record stores them),
    from ``start`` if given (for tests). Each ask is counted as locked or not by the position
    just before it: an ask that locks the game was made unlocked."""
    state = new_game(seed) if start is None else start
    asks = asks_locked = successes_locked = lock_entries = last_success = 0
    was_locked = locked(state)
    lock_entries += was_locked
    calls: list[Call] = []
    for data in actions:
        before = locked(state)
        state, records = apply(state, action_from_data(data))
        for record in records:
            if isinstance(record, AskEvent):
                asks += 1
                asks_locked += before
                if record.success:
                    last_success = asks
                    successes_locked += before
            elif isinstance(record, CallEvent):
                calls.append(
                    Call(asks, before, team_of(record.caller), str(record.source), record.correct)
                )
        now = locked(state)
        lock_entries += now and not was_locked
        was_locked = now
    return Course(
        seed=seed,
        finished=state.outcome is Outcome.FINISHED,
        asks=asks,
        asks_locked=asks_locked,
        asks_unlocked=asks - asks_locked,
        successes_locked=successes_locked,
        lock_entries=lock_entries,
        locked_at_end=was_locked,
        since_last_success=asks - last_success,
        calls=tuple(calls),
        end_states=tuple(sorted((s, str(v)) for s, v in set_states(state).items())),
    )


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
    games, how many open sets ended in each state."""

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
    calls_unlocked: int
    wrong_calls: int
    median_since_last_success: float | None
    end_states: dict[str, int]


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
        calls_unlocked=sum(not call.locked for call in calls),
        wrong_calls=sum(not call.correct for call in calls),
        median_since_last_success=median,
        end_states=end_states,
    )
