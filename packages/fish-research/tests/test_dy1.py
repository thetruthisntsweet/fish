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
import random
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
    LockStart,
    SetState,
    course,
    known_without_memory,
    lock_rate,
    locked,
    locked_hands,
    locked_proof_lengths,
    play_course,
    predicted_finish,
    proof_length,
    proves,
    proves_without_memory,
    rates_by_age,
    set_states,
    summarize,
    wilson,
)
from fish_rules.cards import set_cards
from fish_rules.codec import action_from_data, action_to_data
from fish_rules.deduce.solve import deduce
from fish_rules.engine import apply
from fish_rules.events import Ask, AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.playout import random_game
from fish_rules.state import Phase, State, new_game
from fish_rules.view import latest_event, project

ROOT = Path(__file__).parents[3]
SCRIPT = ROOT / "scripts" / "dy1.py"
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
        # B1 calls only what it proves; a forced run-out call (R.6.2) may be wrong
        assert all(call.correct for call in c.calls if call.source != "runout")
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
        hits=asks // 10,
        asks_locked=locked_asks,
        asks_unlocked=asks - locked_asks,
        successes_locked=0,
        lock_entries=int(locked_asks > 0),
        locked_at_end=not finished and locked_asks > 0,
        since_last_success=locked_asks,
        calls=(Call(asks, False, 0, "turn", True),),
        end_states=end,
        lock=LockStart(asks - locked_asks, (2, 3), (2, 2)) if locked_asks else None,
        set_asks_locked=2 * locked_asks,
        after_miss=(10, 2, 1),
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
    assert (s.hits, s.asks, s.after_miss) == (310, 3_100, (40, 8, 4))
    assert (s.locked_games, s.locked_finished) == (2, 0)
    assert s.rate == 0.0
    assert s.locked_predicted == 0.0
    assert summarize([a, c]).rate is None
    assert summarize([a, c]).locked_predicted is None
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
    assert "| Games that locked / finished |" in captured.out
    assert "| At the lock |" in captured.out
    assert script.main([*common, "--no-full", "--workers", "2", "--json", str(two)]) == 0
    first = json.loads(one.read_text(encoding="utf-8"))
    second = json.loads(two.read_text(encoding="utf-8"))
    assert first["courses"]["last-8"] == second["courses"]["last-8"]
    assert first["summaries"]["last-8"] == second["summaries"]["last-8"]
    assert set(second["summaries"]) == {"last-8"}
    # The saved games, summarized again without playing.
    capsys.readouterr()
    again = tmp_path / "again.json"
    assert script.main(["--from", str(one), "--proofs", "3", "--summary", str(again)]) == 0
    assert "| full | 2 of 2 |" in capsys.readouterr().out
    kept = json.loads(again.read_text(encoding="utf-8"))
    assert kept["summaries"] == first["summaries"]
    assert (kept["games_per_setting"], kept["proof_games_per_setting"]) == (2, 3)


def test_the_script_measures_proofs(capsys: pytest.CaptureFixture[str]) -> None:
    args = ["--games", "0", "--proofs", "1", "--proof-k", "24", "--first-seed", "7000000"]
    assert load_script().main([*args, "--workers", "1"]) == 0
    captured = capsys.readouterr()
    assert "| last-24 |" in captured.out
    assert "| full |" in captured.out
    assert "proofs, full: 1 of 1 games" in captured.err


# ---------------------------------------------------------------- Claim A


def _positions(seeds: range, cuts: tuple[int, ...]) -> list[tuple[State, Event]]:
    """Positions after the first event, with the latest event (a no-memory view still shows
    it, R.2.2)."""
    out: list[tuple[State, Event]] = []
    for seed in seeds:
        state, last = new_game(seed), None
        for i, action in enumerate(random_game(seed, seed + 1)):
            if i in cuts and last is not None:
                out.append((state, last))
            state, records = apply(state, action)
            last = latest_event(records, last)
        if last is not None:
            out.append((state, last))
    return out


LAST = AskEvent(number=0, asker=0, target=3, card=0, success=False)
"""A latest event for constructed positions, so their views are not taken as the deal."""


def test_claim_as_lemma_is_layer_ones_answer_with_no_events() -> None:
    """With no events a seat knows an unseen card's holder exactly when one other seat holds
    cards: the lemma and Layer 1 agree on every card, for every seat, at every cut."""
    agreed = 0
    for state, last in _positions(range(5), (5, 40, 120, 250, 400)):
        if state.outcome is not None:
            continue
        for seat in range(6):
            view = project(state, seat, last)
            d = deduce(view, ())
            lemma = known_without_memory(view)
            for set_id in state.sets_in_play():
                for card in set_cards(set_id):
                    if card not in view.hand:
                        assert d.known(card) == lemma.get(card), (seat, card)
                        agreed += 1
    assert agreed > 0


def test_claim_as_lemma_when_one_other_seat_holds_cards() -> None:
    state = replace(position({1: [0, 0, 0, 4, 4, 4], 2: [4] * 6}), events=1)
    view = project(state, 0, LAST)
    assert known_without_memory(view) == dict.fromkeys([*set_cards(1)[3:], *set_cards(2)], 4)
    assert proves_without_memory(state, LAST, 0, 2) is False  # with an opponent: not its team's
    assert proves_without_memory(state, LAST, 4, 2) is True  # held whole


def test_claim_a_no_memory_game_that_locks_never_finishes() -> None:
    """Every no-memory game that locked never finished and made no call once locked, and at
    the lock no seat, remembering nothing, proves any open set."""
    checked = 0
    for seed in SEEDS:
        c = course(seed, actions_of(NONE, seed))
        if c.lock is None:
            continue  # this one churned to the end
        checked += 1
        assert not c.finished
        assert not any(call.locked for call in c.calls)
        state, last = new_game(seed), None
        for data in actions_of(NONE, seed):
            state, records = apply(state, action_from_data(data))
            last = latest_event(records, last)
            if locked(state):
                break
        assert last is not None
        for seat in range(6):
            for set_id in state.sets_in_play():
                assert not proves_without_memory(state, last, seat, set_id)
    assert checked > 0


def test_a_locked_game_stays_locked() -> None:
    """Cards move only by hits, and a locked game has none, so it stays locked until it ends."""
    for memory in (NONE, MemorySetting.last_k(4)):
        for seed in SEEDS:
            state, was = new_game(seed), False
            for data in actions_of(memory, seed):
                state, _ = apply(state, action_from_data(data))
                if was:
                    assert locked_hands(state)
                was = was or locked(state)


# ---------------------------------------------------------------- Claim B


def test_proof_length_is_the_fewest_latest_events() -> None:
    """For the calls made locked in a few full-memory games: the caller proves the set from
    that many of the latest events, and not from one fewer."""
    found = 0
    for seed in range(7_000_000, 7_000_004):
        state, last = new_game(seed), None
        events: list[Event] = []
        for data in actions_of(FULL, seed):
            before, before_last = state, last
            state, records = apply(state, action_from_data(data))
            for r in records:
                if isinstance(r, CallEvent) and r.source != "runout" and locked(before):
                    view = project(before, r.caller, before_last)
                    n = proof_length(view, events, r.set_id)
                    assert n is not None
                    assert proves(view, events[len(events) - n :] if n else (), r.set_id)
                    assert n == 0 or not proves(view, events[len(events) - n + 1 :], r.set_id)
                    found += 1
                if isinstance(r, AskEvent | CallEvent | ChoiceEvent):
                    events.append(r)
                    last = r
    assert found > 0
    assert locked_proof_lengths(FULL, 7_000_001) == [18]  # the one call made locked in these


def test_no_proof_from_nothing() -> None:
    state = replace(position({1: [0, 0, 0, 1, 1, 1], 2: [3, 3, 3, 4, 4, 4]}), events=1)
    assert proof_length(project(state, 0, LAST), (), 1) is None


# ---------------------------------------------------------------- the chain


def test_predicted_finish_closed_forms() -> None:
    lock = LockStart(after_asks=999, need=(1, 3), held=(1, 2))
    # One ask left: team 0 needs its one set, or both of team 1's are proved and it is out of cards.
    assert math.isclose(predicted_finish(lock, 0.3), 1 - 0.7 * (1 - 0.09))
    assert predicted_finish(lock, 0.0) == 0.0
    # One set each and two needed: a team whose set is proved is out of cards (R.6.2).
    assert math.isclose(predicted_finish(LockStart(999, (2, 2), (1, 1)), 0.3), 1 - 0.7**2)
    assert predicted_finish(LockStart(0, (0, 5), (0, 3)), 0.0) == 1.0  # nothing needed
    ran_out = LockStart(0, (2, 1), (2, 0))
    assert not ran_out.waiting
    assert predicted_finish(ran_out, 0.0) == 1.0  # it ends without another ask
    assert LockStart(0, (2, 2), (2, 1)).waiting
    # Need two of two, or the other team's one: within one ask, and within none.
    assert math.isclose(
        predicted_finish(LockStart(0, (2, 2), (2, 1)), 0.3, 1), 1 - (1 - 0.09) * 0.7
    )
    assert predicted_finish(LockStart(0, (2, 2), (2, 1)), 0.3, 0) == 0.0
    assert predicted_finish(lock, 0.3, 50) == predicted_finish(lock, 0.3)  # no more than are left


def test_a_forced_call_is_not_a_proof() -> None:
    """A lock that begins with one team out of cards: R.6.2 forces the calls, so they say nothing of
    how fast sets are proved."""
    waited = replace(
        _course(True, 110, 10, ()),
        calls=(
            Call(100, True, 0, "window", True),
            Call(110, True, 0, "window", True),
            Call(110, True, 1, "runout", False),
        ),
        lock=LockStart(100, (3, 2), (2, 2)),
        set_asks_locked=30,
    )
    at_once = replace(
        _course(True, 100, 0, ()),
        calls=(Call(100, True, 0, "runout", True), Call(100, True, 0, "runout", False)),
        lock=LockStart(100, (2, 1), (2, 0)),
        lock_entries=1,
    )
    assert lock_rate([waited, at_once]) == 2 / 30
    s = summarize([waited, at_once])
    assert (s.calls_locked, s.calls_forced) == (5, 3)
    assert (s.locked_games, s.waiting_games, s.waiting_finished) == (2, 1, 1)
    assert s.locked_predicted is not None
    assert s.locked_predicted < 1 + 1e-9  # the lock that ended at once is not in it
    # One of four sets at the lock; then one more, in ten asks with three sets open.
    assert [(a.after, a.upto, a.proved, a.chances) for a in s.ages[:3]] == [
        (0, 0, 1, 4), (0, 10, 1, 30), (10, 30, 0, 0),
    ]  # fmt: skip


def test_the_ages_share_out_every_proof_and_chance() -> None:
    games = _simulate(0.01, 300, 2)
    ages = rates_by_age(games)
    assert sum(a.proved for a in ages) == sum(call.proof for g in games for call in g.calls)
    assert sum(a.chances for a in ages[1:]) == sum(g.set_asks_locked for g in games)


def test_the_kept_locks_are_the_published_ones() -> None:
    """docs/dy1-locks.json, which scripts/lock_chain.py checks, against docs/dy1-summary.json; and
    in every lock one team holds the sets it needs and the other does not (docs/dy1.md §9)."""
    kept = json.loads((ROOT / "docs/dy1-locks.json").read_text(encoding="utf-8"))
    published = json.loads((ROOT / "docs/dy1-summary.json").read_text(encoding="utf-8"))
    assert kept.keys() == published["summaries"].keys()
    for memory, m in kept.items():
        s = published["summaries"][memory]
        assert m["proved"] == s["calls_locked"] - s["calls_forced"]
        assert math.isclose(m["proved"] / m["chances"], s["rate"])
        locks = [
            (LockStart(after, tuple(need), tuple(held)), finished)
            for _, after, need, held, finished, _, _ in m["locks"]
        ]
        waiting = [(k, finished) for k, finished in locks if k.waiting]
        assert len(locks) == s["locked_games"]
        assert len(waiting) == s["waiting_games"]
        assert sum(finished for _, finished in waiting) == s["waiting_finished"]
        assert all(finished for k, finished in locks if not k.waiting)
        predicted = sum(predicted_finish(k, s["rate"]) for k, _ in waiting)
        assert math.isclose(predicted, s["locked_predicted"], abs_tol=1e-9)
        for k, _ in locks:
            assert sum(h >= n for n, h in zip(k.need, k.held, strict=True)) == 1


def _simulate(rate: float, games: int, seed: int) -> list[Course]:
    """Games of the chain itself: locked at a random ask, each open set proved per ask with
    chance ``rate``, until some team has its sets or none
    left, or 1,000 asks."""
    rng = random.Random(seed)
    out: list[Course] = []
    for _ in range(games):
        start = rng.randrange(100, 900)
        need = (rng.randint(1, 3), rng.randint(1, 3))
        held = [rng.randint(1, 4), rng.randint(1, 4)]
        lock = LockStart(start, need, (held[0], held[1]))
        proved = [0, 0]
        calls: list[Call] = []
        exposure = 0
        asks = start
        finished = False
        while asks < ASK_LIMIT and not finished:
            exposure += held[0] + held[1]
            asks += 1
            for team in (0, 1):
                for _ in range(held[team]):
                    if rng.random() < rate:
                        held[team] -= 1
                        proved[team] += 1
                        calls.append(Call(asks, True, team, "window", True))
                if proved[team] >= need[team] or not held[team]:
                    finished = True
                    break
        out.append(
            Course(
                0,
                finished,
                asks,
                0,
                asks - start,
                start,
                0,
                1,
                not finished,
                0,
                tuple(calls),
                (),
                lock,
                exposure,
                (0, 0, 0),
            )
        )
    return out


def test_the_chain_recovers_its_rate_and_predicts_its_finishes() -> None:
    """On games of the chain itself, the rate estimate is the rate, and the predicted number
    of finished games is the number that finished, within chance."""
    for rate in (0.0005, 0.002):
        games = _simulate(rate, 2_000, 1)
        estimate = lock_rate(games)
        assert estimate is not None
        assert abs(estimate - rate) < 0.15 * rate
        predicted = sum(predicted_finish(g.lock, rate) for g in games if g.lock is not None)
        finished = sum(g.finished for g in games)
        assert abs(finished - predicted) < 4 * math.sqrt(predicted * (1 - predicted / 2_000)) + 1
