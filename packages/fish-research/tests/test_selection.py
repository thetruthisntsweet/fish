"""Tests for fish_research.selection (MMA9; docs/selection.md §4 to §6)."""

import importlib.util
import sys
from math import sqrt
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

from fish_research.features import deduced, inputs, scored_cards, synthetic_table
from fish_research.selection import (
    EARLY,
    LATE,
    Position,
    both_weightings,
    by_stage,
    contrast,
    dropping_cv,
    reaches_late,
    scored,
    shift,
    stage_of,
    worst_correlation,
)
from fish_research.ss1.corpus import TestSet
from fish_research.synthetic import Player, play, read_record
from fish_research.walk import random_askers
from fish_rules.cards import SEATS


def test_the_shift_is_exact_for_any_weights() -> None:
    rng = np.random.default_rng(1)
    x = rng.normal(0.2, 0.06, 500)
    for w in (rng.lognormal(0, 1, 500), (rng.random(500) > 0.3).astype(float), np.exp(9 * x)):
        moved = float(w @ x / w.sum() - x.mean())
        r = float(np.corrcoef(w, x)[0, 1])
        assert moved == pytest.approx(shift(r, float(x.std()), float(w.std() / w.mean())))


def test_dropping_a_share_is_a_weight_of_one_or_zero() -> None:
    keep = np.array([1.0] * 82 + [0.0] * 18)
    assert dropping_cv(0.18) == pytest.approx(keep.std() / keep.mean())
    assert dropping_cv(0) == 0
    with pytest.raises(ValueError, match="share dropped"):
        dropping_cv(1)


def test_the_worst_drop_takes_the_top_of_a_normal_spread() -> None:
    x = np.sort(np.random.default_rng(2).normal(0, 1, 400_000))
    for d in (0.05, 0.18, 0.5):
        kept = x[: round(len(x) * (1 - d))]
        worst = shift(worst_correlation(d), 1.0, dropping_cv(d))
        assert -kept.mean() == pytest.approx(worst, abs=0.01)
    assert worst_correlation(0) == 0
    assert worst_correlation(0.5) == pytest.approx(sqrt(2 / np.pi))


def _test_set(players: list[int], gain: list[float], share: list[float]) -> TestSet:
    n = len(players)
    return TestSet(
        name="cohort", game_cards=np.array([sum(share)]), game_gain=np.zeros(1),
        obs_game=np.zeros(n, dtype=np.int64), obs_player=np.array(players),
        obs_gain=np.array(gain), obs_share=np.array(share), obs_share_fallback=np.array(share) * 2,
        obs_actions=np.array([2.0] * n), obs_leak=np.array(gain) * 3, truth_rq1=0, truth_rq2=0,
    )  # fmt: skip


def test_by_person_counts_each_person_once_however_much_they_play() -> None:
    # person 0 plays three games at 0.4 a card, person 1 one game at 0
    found = both_weightings(_test_set([0, 0, 0, 1], [0.4, 0.4, 0.4, 0.0], [1.0] * 4))
    assert found.by_event == pytest.approx((0.3, 0.45))
    assert found.by_person == pytest.approx((0.2, 0.3))
    halved = both_weightings(_test_set([0, 0, 0, 1], [0.4, 0.4, 0.4, 0.0], [1.0] * 4), True)
    assert halved.by_person == pytest.approx((0.1, 0.3))  # the fallback shares are used
    # a longer game counts for more under both
    longer = both_weightings(_test_set([0, 1], [0.8, 0.0], [2.0, 1.0]))
    assert longer.by_event[0] == longer.by_person[0] == pytest.approx(0.8 / 3)


# Game 0 ends early and gains little; games 1 and 2 go on, and gain the same late as early.
SURVIVORS = [
    Position(0, EARLY, 10, 0.0, 20.0),
    Position(1, EARLY, 10, 2.0, 20.0),
    Position(1, LATE, 5, 1.0, 5.0),
    Position(2, EARLY, 10, 4.0, 20.0),
    Position(2, LATE, 5, 2.0, 5.0),
]


def test_survival_alone_can_make_a_rise() -> None:
    assert reaches_late(SURVIVORS) == {1, 2}
    everyone = contrast(SURVIVORS, [0, 1, 2], seed=3, resamples=500)
    same = contrast(SURVIVORS, [1, 2], seed=3, resamples=500)
    assert everyone.value == pytest.approx(0.3 - 0.2)
    assert same.value == pytest.approx(0)
    assert same.low == same.high == pytest.approx(0)
    assert everyone.low <= everyone.value <= everyone.high


def test_stage_figures_are_per_card_over_the_games_named() -> None:
    gain, loss = by_stage(SURVIVORS, [0, 1, 2], EARLY, seed=3, resamples=500)
    assert (gain.value, loss.value) == pytest.approx((0.2, 2.0))
    assert by_stage(SURVIVORS, [0], EARLY, seed=3)[0].value == 0
    assert by_stage(SURVIVORS, [1, 2], LATE, seed=3)[1].value == pytest.approx(1.0)
    with pytest.raises(ValueError, match="score more games"):
        by_stage(SURVIVORS, [0], LATE, seed=3)
    with pytest.raises(ValueError, match="score more games"):
        contrast(SURVIVORS, [0], seed=3)
    assert [stage_of(n) for n in (54, 37, 36, 19, 18, 0)] == [0, 0, 1, 1, 2, 2]


def test_the_cards_are_the_ones_every_model_is_scored_on() -> None:
    table, hands = random_askers(17_100_000_003)
    private = 0
    for seen in range(1, len(table.shown), 40):
        for seat in SEATS:
            hand = hands[seen][seat]
            theirs = scored_cards(inputs(table, seen, seat, None).public, hand)
            assert scored(table, seen, seat, hand) == theirs
            own = deduced(table, seen, seat, hand)
            private += sum(len(own.possible(card)) == 1 for card in theirs)
    assert private > 0  # cards the seat has placed and the table has not still count


def _script(name: str = "selection_shift") -> ModuleType:
    path = Path(__file__).resolve().parents[3] / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # its dataclasses look themselves up
    spec.loader.exec_module(module)
    return module


def test_the_script_reads_games_as_they_were() -> None:
    script = _script()
    late, rows = script.random_positions(60, 3)
    table, hands = script.random_askers(script.RANDOM_FIRST + 3)
    in_play = [sum(map(len, h)) for h in hands[: len(table.shown)]]
    assert late == any(n <= 18 for n in in_play)
    assert rows
    assert {row.game for row in rows} == {3}
    assert all(row.gain >= 0 and row.cards > 0 for row in rows)
    assert late or not reaches_late(rows)
    # late events are all scored, whatever the spacing: with it out of reach, only they and the
    # first position are left
    game = next(n for n in range(20) if script.scored_by_stage(("random askers", n))[1][LATE])
    _, sparse = script.random_positions(10_000, game)
    assert len(reaches_late(sparse)) == 1
    assert sum(row.stage != LATE for row in sparse) <= 1
    for who in ("B1", "random askers"):
        reached, cards = script.scored_by_stage((who, 0))
        assert cards[EARLY] > cards[LATE]
        assert reached or cards[LATE] == 0
    assert script.left_out()[3]["worst"] == pytest.approx(0.0196, abs=0.0003)


@pytest.mark.parametrize("name", ["placebo", "random_reference"])
def test_random_play_is_measured_on_the_cards_rq1_scores(name: str) -> None:
    """D164's figures are per card RQ1 scores, those a player has placed for itself included."""
    script = _script(name)
    askers = "careful, asking at random"
    private = 0
    for number in range(8 if name == "placebo" else 1):
        if name == "placebo":
            every, first = script.EVERY, 1 + number % script.EVERY
            counted = [row.cards for row in script.positions(50, number)]
            game = read_record(play([Player("b0-v1")] * 6, script.FIRST_SEED + number))
            table, hands = synthetic_table(game)
        else:
            every, first = 60, 1
            counted = [row[1] for row in script.positions(every, (askers, number))]
            table, hands = random_askers(script.FIRST_SEEDS[askers])
        theirs: list[int] = []
        for seen in range(first, len(table.shown) + 1, every):
            seat = SEATS[(number + seen) % 6]
            hand = hands[seen][seat]
            cards = scored_cards(inputs(table, seen, seat, None).public, hand)
            theirs.append(len(cards))
            own = deduced(table, seen, seat, hand)
            private += sum(len(own.possible(card)) == 1 for card in cards)
        assert counted == [n for n in theirs if n]
    assert private > 0  # so leaving those cards out would show
