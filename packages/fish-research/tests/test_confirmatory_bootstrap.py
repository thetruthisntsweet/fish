"""Tests for fish_research.confirmatory.bootstrap (subtask 2): the game-level bootstrap of D142,
reproducible from its seed, with the stated p-values and percentile intervals, and unavailable
when a resampled ratio is undefined (D143)."""

import math

import numpy as np
import pytest

from fish_research.confirmatory.bootstrap import RESAMPLES, game_bootstrap, resampled
from fish_research.confirmatory.observations import Observations


def _obs(rng: np.random.Generator, shift: float, games: int = 40) -> Observations:
    game = np.repeat(np.arange(games), 3)
    player = rng.integers(0, 25, len(game))
    d = rng.uniform(0.5, 2.0, len(game))
    y = rng.normal(shift, 1.0, len(game)) * d
    return Observations.of(y.tolist(), d.tolist(), game.tolist(), player.tolist())


def test_b_is_ten_thousand() -> None:
    assert RESAMPLES == 10_000


def test_it_is_reproducible_from_its_seed() -> None:
    obs = _obs(np.random.default_rng(1), 0.1)
    a = game_bootstrap(obs, "one", seed=7, resamples=2_000)
    b = game_bootstrap(obs, "one", seed=7, resamples=2_000)
    c = game_bootstrap(obs, "one", seed=8, resamples=2_000)
    assert a == b
    assert a.seed == 7
    assert a != c


def test_the_p_values_and_intervals_follow_the_formulas() -> None:
    obs = _obs(np.random.default_rng(2), 0.05)
    top, bottom = resampled(obs, 3_000, 11)
    ratios = top / bottom
    one = game_bootstrap(obs, "one", seed=11, resamples=3_000)
    two = game_bootstrap(obs, "two", seed=11, resamples=3_000)
    below = (1 + np.count_nonzero(ratios <= 0)) / 3_001
    above = (1 + np.count_nonzero(ratios >= 0)) / 3_001
    assert one.p == pytest.approx(below)
    assert two.p == pytest.approx(min(1.0, 2 * min(below, above)))
    assert one.interval95 == pytest.approx(tuple(np.quantile(ratios, [0.025, 0.975])))
    assert one.interval90 == pytest.approx(tuple(np.quantile(ratios, [0.05, 0.95])))
    assert one.estimate == pytest.approx(obs.total / obs.denominator)


def test_a_clear_effect_gives_the_smallest_p() -> None:
    obs = _obs(np.random.default_rng(3), 1.0)
    result = game_bootstrap(obs, "one", seed=1, resamples=999)
    assert result.p == pytest.approx(1 / 1_000)
    assert result.interval95[0] > 0


def test_the_two_sided_p_does_not_depend_on_the_sign() -> None:
    rng = np.random.default_rng(4)
    obs = _obs(rng, 0.2)
    flipped = Observations.of((-obs.y).tolist(), obs.d.tolist(), obs.game.tolist(),
                              obs.player.tolist())  # fmt: skip
    up = game_bootstrap(obs, "two", seed=5, resamples=2_000)
    down = game_bootstrap(flipped, "two", seed=5, resamples=2_000)
    assert up.p == pytest.approx(down.p)


def test_an_undefined_resampled_ratio_makes_it_unavailable() -> None:
    """Games with denominators 1, -2 and 3 (total 2): a resample drawing the first twice and
    the second once has denominator 0."""
    obs = Observations.of([1.0, 1.0, 1.0], [1.0, -2.0, 3.0], [0, 1, 2], [0, 1, 2])
    result = game_bootstrap(obs, "one", seed=1, resamples=200)
    assert not result.available
    assert "undefined" in (result.reason or "")
    assert math.isnan(result.p)
    assert math.isnan(result.interval90[0])


@pytest.mark.parametrize(
    ("obs", "reason"),
    [
        (Observations.of([1.0, -1.0], [1.0, -1.0], [0, 1], [0, 1]), "denominator is zero"),
        (Observations.of([1.0, 2.0], [1.0, 1.0], [0, 0], [0, 1]), "single game"),
    ],
)
def test_degenerate_data_is_unavailable(obs: Observations, reason: str) -> None:
    result = game_bootstrap(obs, "two", seed=1, resamples=100)
    assert not result.available
    assert reason in (result.reason or "")


def test_the_interval_covers_under_the_null() -> None:
    """Independent games, true ratio zero: the 95% interval covers zero in about 95% of 400
    data sets (within 4 points)."""
    rng = np.random.default_rng(6)
    covered = 0
    for k in range(400):
        result = game_bootstrap(_obs(rng, 0.0, games=60), "two", seed=k, resamples=500)
        covered += result.interval95[0] <= 0 <= result.interval95[1]
    assert abs(covered / 400 - 0.95) < 0.04
