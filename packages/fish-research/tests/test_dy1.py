"""DY1's description of a game's course (``fish_research.dy1``; DY1 Finishing Plan §3).

- Each open set's state, and the lock, on constructed positions: a set held whole in one hand
  is never locked (its holder can call it), a set across both teams is never locked, sets
  locked in either team count, scored sets are left out.
- On real B1 games: no ask made while the position is locked ever succeeds (the reason the
  lock is a trap), unfinished games stop at R.8.2's 1,000 asks, and the course's counts add
  up.
- The Wilson interval, the summary, and the script, whose results do not depend on how many
  processes run it.
"""

import importlib.util
import json
import math
from dataclasses import replace
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import cast

import pytest

from fish_agents.b1 import b1
from fish_agents.memory import FULL, NONE, MemorySetting
from fish_agents.play import play_game
from fish_research.dy1 import (
    ASK_LIMIT,
    Call,
    Course,
    SetState,
    course,
    locked,
    play_course,
    set_states,
    summarize,
    wilson,
)
from fish_rules.cards import set_cards
from fish_rules.codec import action_from_data, action_to_data
from fish_rules.engine import apply
from fish_rules.events import Ask, AskEvent
from fish_rules.state import Phase, State, new_game

SCRIPT = Path(__file__).parents[3] / "scripts" / "dy1.py"
SEEDS = (7_000_000, 7_000_001)


@cache
def actions_of(memory: MemorySetting, seed: int) -> list[dict[str, object]]:
    """A B1 game's actions, played once for all the tests that read it."""
    return cast("list[dict[str, object]]", play_game([b1(memory)] * 6, seed)["actions"])


def position(where: dict[int, list[int]], scored: dict[int, int] | None = None) -> State:
    """A position with each set's six cards dealt to the listed seats in turn (set -> seats,
    one per card); sets not listed are scored, by even and odd set alternately, so neither
    team has five, unless ``scored`` says otherwise."""
    hands: list[list[int]] = [[] for _ in range(6)]
    for set_id, seats in where.items():
        for card, seat in zip(set_cards(set_id), seats, strict=True):
            hands[seat].append(card)
    scored_by = [None if s in where else (scored or {}).get(s, s % 2) for s in range(9)]
    return replace(
        new_game(1),
        hands=tuple(tuple(sorted(h)) for h in hands),
        scored_by=tuple(scored_by),
    )


def test_set_states() -> None:
    state = position({0: [0] * 6, 1: [0, 0, 1, 1, 2, 2], 2: [3, 4, 5, 3, 4, 4], 3: [0, 3] * 3})
    assert set_states(state) == {
        0: SetState.WHOLE,
        1: SetState.TEAM_SPLIT,
        2: SetState.TEAM_SPLIT,
        3: SetState.ACROSS,
    }


@pytest.mark.parametrize(
    ("where", "expected"),
    [
        ({1: [0, 0, 1, 1, 2, 2], 2: [3, 4, 5, 3, 4, 4]}, True),  # locked in both teams
        ({1: [3, 3, 4, 4, 5, 5]}, True),  # locked in team 1 only
        ({1: [0, 0, 1, 1, 2, 2], 2: [3] * 6}, False),  # a whole hand can be called
        ({1: [0, 0, 1, 1, 2, 2], 2: [0, 3] * 3}, False),  # a set across both teams
        ({}, False),  # nothing open
    ],
)
def test_the_lock(where: dict[int, list[int]], expected: bool) -> None:
    assert locked(position(where)) is expected


def test_an_ask_that_locks_the_game_was_made_unlocked() -> None:
    """Seat 3 takes the last card of set 2 from team 0, leaving set 2 split within team 1 and
    set 1 within team 0: the ask succeeds unlocked, and the game is locked after it."""
    b = set_cards(2)
    state = replace(
        position({1: [0, 0, 0, 1, 1, 1], 2: [3, 3, 3, 3, 4, 0]}),
        phase=Phase.TURN,
        current=3,
    )
    assert not locked(state)
    c = course(1, [action_to_data(Ask(3, 0, b[5]))], state)
    assert (c.asks, c.asks_locked, c.successes_locked) == (1, 0, 0)
    assert (c.lock_entries, c.locked_at_end, c.since_last_success) == (1, True, 0)
    assert c.end_states == ((1, "team-split"), (2, "team-split"))


def test_the_constructed_positions_hold_every_open_card_once() -> None:
    state = position({1: [0, 0, 1, 1, 2, 2], 2: [3, 4, 5, 3, 4, 4]})
    held = sorted(card for hand in state.hands for card in hand)
    assert held == sorted([*set_cards(1), *set_cards(2)])


@pytest.mark.parametrize("memory", [NONE, MemorySetting.last_k(4)])
def test_no_ask_made_while_locked_succeeds(memory: MemorySetting) -> None:
    """The trap: in a locked position every ask fails, so only calls change it."""
    seen_locked = 0
    for seed in SEEDS:
        state = new_game(seed)
        for data in actions_of(memory, seed):
            before = locked(state)
            state, records = apply(state, action_from_data(data))
            for record in records:
                if isinstance(record, AskEvent) and before:
                    seen_locked += 1
                    assert not record.success
    assert seen_locked > 0


def test_a_courses_counts_add_up() -> None:
    for seed in SEEDS:
        c = course(seed, actions_of(NONE, seed))
        assert c.asks == c.asks_locked + c.asks_unlocked
        assert c.successes_locked == 0
        assert c.finished or c.asks == ASK_LIMIT
        assert c.since_last_success <= c.asks
        assert all(call.correct for call in c.calls)  # B1 calls only what it proves
        assert all(state != "whole" or not c.locked_at_end for _, state in c.end_states)
        if c.locked_at_end:
            assert c.lock_entries >= 1
            assert {state for _, state in c.end_states} == {"team-split"}


def test_a_full_memory_game_finishes() -> None:
    c = play_course(FULL, 7_000_000)
    assert c.finished
    assert c.asks < ASK_LIMIT
    assert c == course(7_000_000, actions_of(FULL, 7_000_000))


def test_wilson() -> None:
    low, high = wilson(14, 20)
    assert math.isclose(low, 0.4810, abs_tol=1e-4)
    assert math.isclose(high, 0.8545, abs_tol=1e-4)
    assert wilson(0, 20)[0] == 0.0
    assert wilson(20, 20)[1] == 1.0
    with pytest.raises(ValueError, match="no trials"):
        wilson(0, 0)


def _course(
    finished: bool, asks: int, locked_asks: int, end: tuple[tuple[int, str], ...]
) -> Course:
    return Course(
        seed=0,
        finished=finished,
        asks=asks,
        asks_locked=locked_asks,
        asks_unlocked=asks - locked_asks,
        successes_locked=0,
        lock_entries=int(locked_asks > 0),
        locked_at_end=not finished and locked_asks > 0,
        since_last_success=locked_asks,
        calls=(Call(asks, False, 0, "turn", True),),
        end_states=end,
    )


def test_summaries() -> None:
    a = _course(True, 100, 0, ())
    b = _course(False, 1_000, 400, ((1, "team-split"), (2, "team-split")))
    c = _course(False, 1_000, 0, ((3, "across"),))
    d = _course(False, 1_000, 10, ((4, "team-split"),))
    s = summarize([a, b, c, d])
    assert (s.games, s.finished) == (4, 1)
    assert s.mean_asks == 775
    assert (s.ever_locked, s.unfinished_locked, s.unfinished_churning) == (2, 2, 1)
    assert s.end_states == {"whole": 0, "team-split": 3, "across": 1}
    assert s.median_since_last_success == 10
    assert summarize([a, b, c]).median_since_last_success == 200
    assert summarize([a]).median_since_last_success is None
    assert (s.calls_locked, s.calls_unlocked, s.wrong_calls) == (0, 4, 0)
    with pytest.raises(ValueError, match="nothing"):
        summarize([])


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("dy1_script", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_script_does_not_depend_on_the_number_of_workers(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    script = load_script()
    one, two = tmp_path / "one.json", tmp_path / "two.json"
    common = ["--games", "2", "--k", "8", "--no-none", "--first-seed", "7000000"]
    assert script.main([*common, "--workers", "1", "--json", str(one)]) == 0
    captured = capsys.readouterr()
    assert "| last-8 | " in captured.out
    assert "| full | 2 of 2 |" in captured.out
    assert "full: 2 of 2 games" in captured.err
    assert script.main([*common, "--no-full", "--workers", "2", "--json", str(two)]) == 0
    first = json.loads(one.read_text(encoding="utf-8"))
    second = json.loads(two.read_text(encoding="utf-8"))
    assert first["courses"]["last-8"] == second["courses"]["last-8"]
    assert first["summaries"]["last-8"] == second["summaries"]["last-8"]
    assert set(second["summaries"]) == {"last-8"}
