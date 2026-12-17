"""Tests for fish_research.confirmatory.equivalence (subtask 4): RQ1's equivalence rule with
D143's margin formula, never shown for an untestable test or an unavailable bootstrap."""

import math

import pytest

from fish_research.confirmatory.bootstrap import Bootstrap
from fish_research.confirmatory.equivalence import (
    IN_POPULATION_MARGIN,
    MULTIPLIER,
    cohort,
    cohort_margin,
    in_population,
)
from fish_research.confirmatory.twoway import Result

NAN = float("nan")


def _two_way(interval90: tuple[float, float], testable: bool = True) -> Result:
    reason = None if testable else "a single game has observations"
    return Result("one", "normal", 0.0, testable, reason, 0.004, 0.5, NAN,  # type: ignore[arg-type]
                  (NAN, NAN), interval90, None, False, 40, 150)  # fmt: skip


def _boot(interval90: tuple[float, float], available: bool = True) -> Bootstrap:
    reason = None if available else "a resampled ratio is undefined"
    return Bootstrap("one", 0.0, available, reason, 10_000, 1, 0.5, 0.004,  # type: ignore[arg-type]
                     (NAN, NAN), interval90)  # fmt: skip


def test_the_constants_are_d137_s() -> None:
    assert IN_POPULATION_MARGIN == 0.0140
    assert MULTIPLIER == 2.80


@pytest.mark.parametrize(
    ("se150", "margin"), [(0.001, 0.0140), (0.005, 0.0140), (0.006, 0.0168), (0.01, 0.028)]
)
def test_the_cohort_margin_formula(se150: float, margin: float) -> None:
    assert cohort_margin(se150) == pytest.approx(margin)


@pytest.mark.parametrize("bad", [0.0, -0.01, NAN, math.inf])
def test_the_margin_needs_a_positive_finite_se(bad: float) -> None:
    with pytest.raises(ValueError, match="SE150"):
        cohort_margin(bad)


def test_in_population_uses_the_game_level_interval_only() -> None:
    assert in_population(_boot((-0.01, 0.01))).shown
    assert not in_population(_boot((-0.01, 0.015))).shown
    assert not in_population(_boot((-0.014, 0.0))).shown  # strictly inside
    unavailable = in_population(_boot((NAN, NAN), available=False))
    assert not unavailable.shown
    assert "unavailable" in unavailable.reason


def test_the_cohort_needs_both_intervals_inside() -> None:
    margin = cohort_margin(0.008)  # 0.0224
    assert cohort(_two_way((-0.02, 0.02)), _boot((-0.015, 0.015)), margin).shown
    result = cohort(_two_way((-0.02, 0.023)), _boot((-0.015, 0.015)), margin)
    assert not result.shown
    assert "two-way" in result.reason
    result = cohort(_two_way((-0.02, 0.02)), _boot((-0.03, 0.0)), margin)
    assert not result.shown
    assert "game-level" in result.reason
    assert not cohort(_two_way((-0.05, 0.05)), _boot((-0.05, 0.05)), margin).shown


def test_untestable_or_unavailable_never_shows_equivalence() -> None:
    margin = cohort_margin(0.008)
    untestable = cohort(_two_way((NAN, NAN), testable=False), _boot((-0.001, 0.001)), margin)
    assert not untestable.shown
    assert "not testable" in untestable.reason
    unavailable = cohort(_two_way((-0.001, 0.001)), _boot((NAN, NAN), available=False), margin)
    assert not unavailable.shown


def test_a_cohort_margin_below_the_floor_is_refused() -> None:
    with pytest.raises(ValueError, match="at least"):
        cohort(_two_way((-0.001, 0.001)), _boot((-0.001, 0.001)), 0.01)
