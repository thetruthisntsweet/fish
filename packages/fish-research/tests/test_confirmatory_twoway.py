"""Tests for fish_research.confirmatory (subtask 1): the observations and the two-way tests of
Research Questions §5.4 (D142, D143). The variance matches SS1's and a direct computation; the
p-values, bound and intervals follow the stated formulas under both references; the degenerate
cases are not testable with p = 1; malformed data raises."""

import math

import numpy as np
import pytest
from scipy import stats

from fish_research.confirmatory.observations import Observations, ObservationsError
from fish_research.confirmatory.twoway import one_sided, parts, two_sided
from fish_research.ss1.intervals import Data, two_way


def _random(rng: np.random.Generator, players: int = 12, games: int = 30, per_game: int = 4):
    """Player observations of ``per_game`` distinct players per game, every player and game
    observed, and one game-level observation per game."""
    game = np.repeat(np.arange(games), per_game)
    player = np.concatenate([rng.choice(players, per_game, replace=False) for _ in range(games)])
    player[:players] = np.arange(players)  # every player appears
    y = rng.normal(0.1, 1.0, len(game))
    d = rng.uniform(0.5, 2.0, len(game))
    game_y = rng.normal(0.0, 0.5, games)
    game_d = rng.uniform(0.2, 1.0, games)
    return y, d, game, player, game_y, game_d


def _obs(y, d, game, player, game_y=(), game_d=()) -> Observations:
    level = [(int(g), float(a), float(b)) for g, a, b in
             zip(range(len(game_y)), game_y, game_d, strict=True)]  # fmt: skip
    return Observations.of(y.tolist(), d.tolist(), game.tolist(), player.tolist(), level)


def test_the_variance_is_ss1_s_when_every_cluster_is_observed() -> None:
    rng = np.random.default_rng(1)
    y, d, game, player, game_y, game_d = _random(rng)
    ss1 = two_way(Data(y, d, game, player, game_y, game_d, games=30, players=12))
    result = one_sided(_obs(y, d, game, player, game_y, game_d))
    assert result.estimate == pytest.approx(ss1.estimate)
    assert result.se == pytest.approx(ss1.se)
    assert result.fallback == ss1.fallback


def test_the_variance_matches_a_direct_computation() -> None:
    rng = np.random.default_rng(2)
    y, d, game, player, _, _ = _random(rng, players=8, games=10, per_game=3)
    obs = _obs(y, d, game, player)
    r = y.sum() / d.sum()
    z = (y - r * d) / d.sum()

    def clustered(keys: np.ndarray) -> float:
        sums: dict[int, float] = {}
        for k, v in zip(keys.tolist(), z.tolist(), strict=True):
            sums[k] = sums.get(k, 0.0) + v
        c = len(sums)
        return c / (c - 1) * sum(s * s for s in sums.values())

    expected = clustered(player) + clustered(game) - clustered(np.arange(len(z)))
    p = parts(obs)
    assert p.total == pytest.approx(expected)


def test_one_sided_follows_the_formulas() -> None:
    rng = np.random.default_rng(3)
    obs = _obs(*_random(rng))
    for reference in ("normal", "t"):
        result = one_sided(obs, reference)
        dist = stats.norm() if reference == "normal" else stats.t(min(obs.players, obs.games) - 1)
        z = result.estimate / result.se
        assert result.testable
        assert result.p == pytest.approx(dist.sf(z))
        assert result.lower == pytest.approx(result.estimate - dist.ppf(0.95) * result.se)
        low, high = result.interval95
        assert (high - low) / 2 == pytest.approx(dist.ppf(0.975) * result.se)
        low, high = result.interval90
        assert (high - low) / 2 == pytest.approx(dist.ppf(0.95) * result.se)
    assert one_sided(obs, "t").df == 11
    assert one_sided(obs, "normal").df is None
    assert one_sided(obs, "t").p > one_sided(obs, "normal").p


def test_two_sided_is_symmetric() -> None:
    rng = np.random.default_rng(4)
    y, d, game, player, *_ = _random(rng)
    up = two_sided(_obs(y, d, game, player))
    down = two_sided(_obs(-y, d, game, player))
    assert up.p == pytest.approx(down.p)
    assert up.p == pytest.approx(2 * stats.norm.sf(abs(up.estimate / up.se)))
    assert math.isnan(up.lower)


def test_only_clusters_with_observations_count() -> None:
    obs = Observations.of([1.0, 2.0, 3.0], [1.0, 1.0, 1.0], ["a", "a", "b"], ["x", "y", "x"],
                          [("c", 0.5, 1.0)])  # fmt: skip
    assert (obs.games, obs.players) == (3, 2)
    assert obs.total == 6.5
    assert obs.denominator == 4.0


def test_a_negative_variance_falls_back_and_says_so() -> None:
    rng = np.random.default_rng(5)
    for _ in range(2_000):
        y = rng.normal(size=6)
        obs = Observations.of(y.tolist(), [1.0] * 6, [0, 0, 1, 1, 2, 2], [0, 1, 1, 2, 2, 0])
        p = parts(obs)
        if p.total < 0 < max(p.player, p.game):
            result = one_sided(obs)
            assert result.fallback
            assert result.se == pytest.approx(math.sqrt(max(p.player, p.game)))
            return
    pytest.fail("no negative variance found")


@pytest.mark.parametrize(
    ("y", "d", "games", "players", "reason"),
    [
        ([1.0, -1.0], [1.0, -1.0], [0, 1], [0, 1], "denominator is zero"),
        ([1.0, 2.0], [1.0, 1.0], [0, 1], [0, 0], "single player"),
        ([1.0, 2.0], [1.0, 1.0], [0, 0], [0, 1], "single game"),
        ([1.0, 1.0, 1.0, 1.0], [1.0] * 4, [0, 0, 1, 1], [0, 1, 0, 1], "standard error is zero"),
    ],
)
def test_degenerate_cases_are_not_testable(y, d, games, players, reason: str) -> None:
    obs = Observations.of(y, d, games, players)
    for test in (one_sided, two_sided):
        result = test(obs)
        assert not result.testable
        assert reason in (result.reason or "")
        assert result.p == 1.0
        assert math.isnan(result.interval90[0])


@pytest.mark.parametrize(
    "bad",
    [
        {"y": [1.0, float("nan")]},
        {"d": [1.0, float("inf")]},
        {"y": [1.0]},
        {"game_level": [(0, 1.0, 1.0), (0, 2.0, 1.0)]},
    ],
)
def test_faults_raise(bad: dict[str, object]) -> None:
    args: dict[str, object] = {"y": [1.0, 2.0], "d": [1.0, 1.0], "games": [0, 1],
                               "players": [0, 1], "game_level": []}  # fmt: skip
    args |= bad
    with pytest.raises(ObservationsError):
        Observations.of(**args)  # type: ignore[arg-type]


def test_the_one_sided_test_holds_its_level_under_the_null() -> None:
    """Independent observations with mean zero: the rejection rate at 0.05 over 2,000 data
    sets is within 0.02 of 0.05 (Monte Carlo SE about 0.005)."""
    rng = np.random.default_rng(6)
    rejections = 0
    for _ in range(2_000):
        _, d, game, player, *_ = _random(rng, players=40, games=60, per_game=4)
        y = rng.normal(0.0, 1.0, len(d))
        rejections += one_sided(_obs(y, d, game, player)).p < 0.05
    assert abs(rejections / 2_000 - 0.05) < 0.02
