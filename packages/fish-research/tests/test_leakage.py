"""Tests for fish_research.leakage: docs/leakage.md's results on small decisions with exact
probabilities, and the scores of known ways of asking at real positions (MMA2)."""

import importlib.util
import json
import math
from dataclasses import replace
from fractions import Fraction
from itertools import pairwise
from pathlib import Path
from types import ModuleType

import pytest
from hypothesis import given
from hypothesis import strategies as st

from fish_agents.b0 import B0
from fish_agents.b1 import b1
from fish_agents.base import Agent
from fish_agents.layer2 import Deals, hands_now
from fish_agents.memory import FULL
from fish_agents.play import play_game
from fish_research import leakage
from fish_research.leakage import (
    POLICIES,
    Decision,
    actions_of,
    ask_leakage,
    chasing_asks,
    first_ask_mean,
    first_ask_score,
    hand_count_asks,
    random_asks,
    score_game,
)
from fish_rules.cards import Hand, set_of
from fish_rules.codec import action_from_data
from fish_rules.deduce.history import constraints
from fish_rules.engine import apply, legal_asks
from fish_rules.events import Ask, AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.rng import SplitMix64
from fish_rules.state import State, new_game
from fish_rules.view import latest_event, project

NEAR = 1e-9


def _row(weights: list[int]) -> tuple[Fraction, ...]:
    return tuple(Fraction(w, sum(weights)) for w in weights)


@st.composite
def decisions(draw: st.DrawFn, *, rules_are_true: bool = False, right: bool = False) -> Decision:
    """A decision with 2 to 4 hands and 2 to 4 actions, any legal sets, history (p against q) and
    policy model."""
    hands, actions = draw(st.integers(2, 4)), draw(st.integers(2, 4))
    legal = [
        draw(st.lists(st.booleans(), min_size=actions, max_size=actions).filter(any))
        for _ in range(hands)
    ]

    def policy() -> tuple[tuple[Fraction, ...], ...]:
        return tuple(_row([draw(st.integers(1, 20)) if ok else 0 for ok in may]) for may in legal)

    weights = st.lists(st.integers(1, 20), min_size=hands, max_size=hands)
    rules = _row(draw(weights))
    seen = st.lists(st.integers(0, 20), min_size=hands, max_size=hands).filter(any)
    truth = rules if rules_are_true else _row(draw(seen))
    true = policy()
    return Decision(rules, truth, true, tuple(map(tuple, legal)), true if right else policy())


@given(decisions())
def test_result_1_the_score_is_a_belief_update(d: Decision) -> None:
    for h, row in enumerate(d.model):
        for a, chance in enumerate(row):
            if chance:
                assert d.score(h, a) == pytest.approx(d.update(h, a), abs=NEAR)


@given(decisions(right=True))
def test_result_2_information_plus_mismatch_less_legality(d: Decision) -> None:
    assert d.mean_score == pytest.approx(d.information + d.mismatch - d.legality, abs=NEAR)
    assert min(d.information, d.mismatch, d.legality) >= -NEAR


@given(decisions(rules_are_true=True, right=True))
def test_with_the_rules_distribution_true_it_is_the_ceiling_and_not_negative(d: Decision) -> None:
    assert d.mismatch == pytest.approx(0, abs=NEAR)
    assert d.mean_score == pytest.approx(d.ceiling, abs=NEAR)
    assert d.mean_score >= -NEAR


@given(decisions())
def test_results_3_and_4_the_ceiling_less_the_shortfall(d: Decision) -> None:
    """Any history and any model, right or wrong."""
    assert d.mean_score == pytest.approx(d.ceiling - d.shortfall, abs=NEAR)
    assert min(d.ceiling, d.shortfall) >= -NEAR


@given(decisions(rules_are_true=True))
def test_with_the_rules_distribution_true_a_wrong_model_only_lowers_it(d: Decision) -> None:
    right = Decision(d.rules, d.truth, d.policy, d.legal)
    assert d.mean_score <= right.mean_score + NEAR


weights = st.lists(st.integers(1, 20), min_size=4, max_size=4)


def _public(d: Decision, drawn: list[int]) -> tuple[Fraction, ...]:
    return tuple(Fraction(w) for w in drawn[: len(d.legal[0])])


@given(decisions(), weights)
def test_result_6_no_model_gains_on_play_that_ignores_the_hand(
    d: Decision, drawn: list[int]
) -> None:
    """Whatever the history and whatever the model that sees the hand."""
    w = _public(d, drawn)
    blind = Decision(d.rules, d.truth, d.hand_blind(w), d.legal, d.model)
    assert blind.choice_gain(w) <= NEAR
    right = Decision(d.rules, d.truth, d.hand_blind(w), d.legal)
    assert right.choice_gain(w) == pytest.approx(0, abs=NEAR)


@given(decisions(right=True), weights)
def test_result_6_the_right_model_gains_wherever_the_hand_matters(
    d: Decision, drawn: list[int]
) -> None:
    w = _public(d, drawn)
    same = all(d.policy[h] == row for h, row in enumerate(d.hand_blind(w)) if d.truth[h])
    assert d.choice_gain(w) >= -NEAR
    assert (d.choice_gain(w) <= 1e-12) == same


@given(decisions(right=True), weights, st.data())
def test_the_rules_distribution_plays_no_part_in_the_choice_gain(
    d: Decision, drawn: list[int], data: st.DataObject
) -> None:
    n = len(d.rules)
    other = _row(data.draw(st.lists(st.integers(1, 20), min_size=n, max_size=n)))
    moved = Decision(other, d.truth, d.policy, d.legal)
    assert moved.choice_gain(_public(d, drawn)) == d.choice_gain(_public(d, drawn))


def test_legality_alone_scores_nothing() -> None:
    """§3's example: one bit of mutual information, all of it forced by the rules."""
    d = Decision(
        rules=(Fraction(1, 2), Fraction(1, 2)),
        truth=(Fraction(1, 2), Fraction(1, 2)),
        policy=((Fraction(1), Fraction(0)), (Fraction(0), Fraction(1))),
        legal=((True, False), (False, True)),
    )
    assert (d.information, d.mean_score) == (1, 0)


@pytest.mark.parametrize(
    ("p", "mean"), [(Fraction(1, 2), 0.061), (Fraction(9, 10), -0.222), (Fraction(1, 10), 0.344)]
)
def test_history_can_make_it_negative_with_the_right_policy(p: Fraction, mean: float) -> None:
    """§4's example."""
    d = Decision(
        rules=(Fraction(1, 2), Fraction(1, 2)),
        truth=(p, 1 - p),
        policy=((Fraction(1, 2), Fraction(1, 2)), (Fraction(1), Fraction(0))),
        legal=((True, True), (True, False)),
    )
    assert [round(d.score(*at), 3) for at in ((0, 0), (0, 1), (1, 0))] == [-0.585, 0, 0.415]
    assert d.mean_score == pytest.approx(mean, abs=0.0005)


def test_a_wrong_model_can_find_leakage_where_there_is_none() -> None:
    """§5's example: a fair coin whatever the hand."""
    coin = (Fraction(1, 2), Fraction(1, 2))
    d = Decision(
        rules=coin,
        truth=(Fraction(9, 10), Fraction(1, 10)),
        policy=(coin, coin),
        legal=((True, True), (True, True)),
        model=(coin, (Fraction(9, 10), Fraction(1, 10))),
    )
    assert (d.information, Decision(d.rules, d.truth, d.policy, d.legal).mean_score) == (0, 0)
    assert d.mean_score == pytest.approx(0.052, abs=0.0005)


def test_decisions_that_make_no_sense_are_refused() -> None:
    half, sure, never = (
        (Fraction(1, 2), Fraction(1, 2)),
        (Fraction(1), Fraction(0)),
        (Fraction(0), Fraction(1)),
    )
    both = ((True, True), (True, True))
    for bad in (
        lambda: Decision((Fraction(1, 2), Fraction(1, 3)), half, (half, half), both),
        lambda: Decision(sure, half, (half, half), both),
        lambda: Decision(half, half, (half, half), ((True, False), (True, True))),
        lambda: Decision(half, half, (half, half), both, (sure, half)),
        lambda: Decision(half, half, (never, half), both, ((Fraction(2), Fraction(-1)), half)),
    ):
        with pytest.raises(ValueError, match=r"probabilit|possible"):
            bad()


# Real positions.


def _positions(
    seed: int, agent: Agent | None = None
) -> list[tuple[State, Event | None, tuple[Event, ...]]]:
    """Every ask of a game of six ``agent``s (B0s, by default), before it is made."""
    state, last = new_game(seed), None
    events: list[Event] = []
    found: list[tuple[State, Event | None, tuple[Event, ...]]] = []
    for data in actions_of(play_game([agent or B0()] * 6, seed)):
        action = action_from_data(data)
        if isinstance(action, Ask):
            found.append((state, last, tuple(events)))
        state, records = apply(state, action)
        last = latest_event(records, last)
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
    return found


def test_result_5_the_first_ask() -> None:
    """0.029 bits on average, and each hand's own score by drawing."""
    assert first_ask_mean() == pytest.approx(0.02906, abs=0.00001)
    for seed in range(4):
        state = new_game(seed)
        assert state.current is not None
        hand = state.hands[state.current]
        drawn = ask_leakage(state, None, (), SplitMix64(seed), 2_000)["random"]
        assert drawn == pytest.approx(first_ask_score(hand), abs=0.03)


def test_the_policies_ask_what_the_rules_allow() -> None:
    for state, _, _ in _positions(63):
        assert state.current is not None
        hand = state.hands[state.current]
        cards = {ask.card for ask in legal_asks(state.current, hand, (1,) * 6)}
        for asks in (random_asks(hand), hand_count_asks(hand), chasing_asks(hand, 3)):
            assert set(asks) == cards
            assert math.fsum(asks.values()) == pytest.approx(1)
        assert len(set(random_asks(hand).values())) == 1
    # Two of set 0, one of set 1: set 0 twice as likely, over 4 and 5 missing cards.
    chances = hand_count_asks((0, 1, 6))
    assert [chances[2], chances[7]] == [pytest.approx(2 / 3 / 4), pytest.approx(1 / 3 / 5)]
    chased = chasing_asks((0, 1, 6), 1)
    assert chased[7] == pytest.approx(50 * chased[2])
    assert random_asks((0, 1, 2, 3, 4, 5)) == hand_count_asks((0, 1, 2, 3, 4, 5)) == {}


def test_with_few_deals_left_every_one_is_used() -> None:
    """Against the registered definition written out with the rules engine's own legal asks:
    each deal's asks counted, the mean taken over the deals where the card may be asked for."""
    small = 0
    for state, last, events in _positions(1, b1(FULL)):
        asker = state.current
        assert asker is not None
        if sum(map(len, state.hands)) > 18:
            continue
        c = constraints(project(state, 0, last), events, use_hand=False)
        deals = Deals(c)
        if deals.total > 3_000 or not legal_asks(asker, state.hands[asker], (1,) * 6):
            continue
        small += 1

        def asks(hand: Hand, asker: int = asker) -> list[int]:
            return [ask.card for ask in legal_asks(asker, hand, (0, 0, 0, 1, 1, 1))
                    ] if asker < 3 else [
                    ask.card for ask in legal_asks(asker, hand, (1, 1, 1, 0, 0, 0))]  # fmt: skip

        others = [asks(hands_now(c, deals.nth(i))[asker]) for i in range(deals.total)]
        mine = asks(state.hands[asker])
        expected = 0.0
        for card in mine:
            legal = [1 / len(cards) for cards in others if card in cards]
            expected += math.log2(1 / len(mine) / (math.fsum(legal) / len(legal))) / len(mine)
        exact = ask_leakage(state, last, events, SplitMix64(0), 3_000)
        assert exact["random"] == pytest.approx(expected, abs=NEAR)
        if deals.total > 300:  # and drawing from them comes close
            drawn = ask_leakage(state, last, events, SplitMix64(1), 299)
            for name, bits in exact.items():
                assert drawn[name] == pytest.approx(bits, abs=0.15)
    assert small >= 3


def test_the_correction_takes_off_what_a_small_sample_adds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Twenty deals at a time, 4,000 times, from a position with 1,476. Uncorrected, a random
    asker's mean score is 0.0135 bits too high; corrected, 0.005."""
    monkeypatch.setattr(leakage, "MIN_HITS", 0)
    state, last, events = _positions(1, b1(FULL))[129]
    exact = ask_leakage(state, last, events, SplitMix64(0), 5_000)["random"]
    small = [ask_leakage(state, last, events, SplitMix64(k), 20)["random"] for k in range(4_000)]
    assert math.fsum(small) / len(small) == pytest.approx(exact, abs=0.009)


def test_an_ask_no_drawn_deal_allows_counts_for_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """One drawn deal cannot allow every ask this hand might make."""
    monkeypatch.setattr(leakage, "MIN_HITS", 0)
    scores = ask_leakage(new_game(0), None, (), SplitMix64(0), 1)
    assert all(math.isfinite(bits) for bits in scores.values())


def test_no_one_to_act() -> None:
    with pytest.raises(ValueError, match="no one"):
        ask_leakage(replace(new_game(0), current=None), None, (), SplitMix64(0))


def test_a_game_is_scored_ask_by_ask() -> None:
    actions = actions_of(play_game([B0()] * 6, 63))
    asks = sum(isinstance(action_from_data(action), Ask) for action in actions)
    every, third = score_game(63, actions, 1, 50), score_game(63, actions, 3, 50)
    assert sum(stage.asks for stage in every) == asks
    assert sum(stage.asks for stage in third) == math.ceil(asks / 3)
    assert score_game(63, actions, 3, 50) == third
    assert set(every[0].bits) == set(POLICIES)


@pytest.fixture
def script() -> ModuleType:
    path = Path(__file__).parents[3] / "scripts" / "random_leakage.py"
    spec = importlib.util.spec_from_file_location("random_leakage", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_script(
    script: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seeds = [script.FIRST_SEED[t] for t in ("B0", "B1", "B2")]
    assert min(b - a for a, b in pairwise(seeds)) >= 100_000
    monkeypatch.setattr(script, "TABLES", {"B0": script.TABLES["B0"]})
    monkeypatch.setattr(script, "ProcessPoolExecutor", _Here)
    out = tmp_path / "out.json"
    assert script.main(["--games", "3", "--every", "9", "--draws", "50", "--json", str(out)]) == 0
    assert "| 3 B0 |" in capsys.readouterr().out
    result = json.loads(out.read_text(encoding="utf-8"))["tables"]["B0"]
    low, high = result["policies"]["random"]["interval"]
    assert low <= result["policies"]["random"]["bits"] <= high


class _Here:
    """Runs the work in this process, where the script's module can be found."""

    def __init__(self, _: int) -> None: ...

    def __enter__(self) -> _Here:
        return self

    def __exit__(self, *_: object) -> None: ...

    map = staticmethod(map)


def test_sets_touched_by_hands() -> None:
    assert first_ask_score(tuple(range(9))) > first_ask_score(tuple(range(0, 54, 6)))
    assert len({set_of(card) for card in range(9)}) == 2
