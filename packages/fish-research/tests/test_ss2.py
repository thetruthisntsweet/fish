"""Tests for fish_research.ss2 (SS1 extension, subtask 2; D147): the moment estimator recovers
the generator's rho, and the projected SE₁₅₀ matches the spread of the cohort's ratio across
simulated corpora."""

import numpy as np
import pytest

from fish_research.confirmatory.observations import Observations
from fish_research.confirmatory.procedure import from_ss1
from fish_research.confirmatory.twoway import one_sided
from fish_research.ss1.corpus import TRAIN, generate
from fish_research.ss1.settings import DECISIONS, Settings
from fish_research.ss2 import (
    GAMES,
    Components,
    components,
    games_per_player,
    project_se,
)

ROOT = 20261217


def _training(corpus) -> Observations:
    """The training split's RQ2 observations (leakage over actions)."""
    games = np.flatnonzero(corpus.game_split == TRAIN)
    rows = (games[:, None] * 6 + np.arange(6)[None, :]).ravel()
    players = corpus.tables[games].ravel()
    return Observations.of(corpus.obs_leak[rows].tolist(), corpus.obs_actions[rows].tolist(),
                           np.repeat(games, 6).tolist(), players.tolist())  # fmt: skip


def _training_rq1(corpus) -> Observations:
    """The training split's RQ1 observations, with fallback shares and game-level rows."""
    games = np.flatnonzero(corpus.game_split == TRAIN)
    rows = (games[:, None] * 6 + np.arange(6)[None, :]).ravel()
    decisions = corpus.counts[rows] @ DECISIONS
    share = decisions * corpus.game_cards[games].sum() / decisions.sum()
    level = [
        (
            int(g),
            float(corpus.game_gain[g]),
            float(corpus.game_cards[g] - share[6 * i : 6 * i + 6].sum()),
        )
        for i, g in enumerate(games)
    ]
    return Observations.of(corpus.obs_gain[rows].tolist(), share.tolist(),
                           np.repeat(games, 6).tolist(), corpus.tables[games].ravel().tolist(),
                           level)  # fmt: skip


def test_exact_components_by_hand() -> None:
    # two players in two games each, two games: x = y/d - r
    obs = Observations.of([2.0, 0.0, 0.0, 2.0], [1.0, 1.0, 1.0, 1.0], [0, 0, 1, 1], [0, 1, 1, 0])
    c = components(obs)
    assert c.rate == 1.0  # x = 1, -1, -1, 1
    assert c.player == pytest.approx(1.0)  # pairs (1,1) and (-1,-1)
    assert c.game == pytest.approx(-1.0)  # pairs (1,-1) and (-1,1)
    assert c.residual == pytest.approx(1.0 - 1.0 * 0.0)
    assert c.rho == pytest.approx(0.5)  # u 1, v clipped 0, e 1


@pytest.mark.parametrize("rho", [0.0, 0.1, 0.2])
def test_the_estimator_recovers_the_generator_s_rho(rho: float) -> None:
    """RQ2 at the central setting: the mean estimate over 20 training splits is within 0.03."""
    estimates = [components(_training(generate(Settings(rho=rho), ROOT, k))).rho for k in range(20)]
    assert np.mean(estimates) == pytest.approx(rho, abs=0.03)


def test_the_projection_matches_the_cohort_s_spread() -> None:
    """RQ2 at rho 0.1: the SE₁₅₀ projected from each corpus's training split and its cohort's
    counts is within 15% of the standard deviation of the cohort's ratio over 60 corpora
    (measured 1.02 on 16 December)."""
    s = Settings(rho=0.1)
    ratios, projected = [], []
    for k in range(60):
        corpus = generate(s, ROOT, k)
        cohort = from_ss1(corpus.test_set("cohort"), "rq2")
        ratios.append(cohort.total / cohort.denominator)
        projected.append(
            project_se(components(_training(corpus)), games_per_player(cohort), cohort.games)
        )
    assert s.cohort_games == GAMES
    assert np.mean(projected) == pytest.approx(np.std(ratios, ddof=1), rel=0.15)


def test_the_rq1_projection_runs_somewhat_low() -> None:
    """RQ1 at rho 0.1: the projection is 0.75 to 1.05 of the cohort's own mean two-way standard
    error over 30 corpora (measured 0.90 on 16 December; D147 records why it runs low)."""
    s = Settings(rho=0.1)
    projected, two_way = [], []
    for k in range(30):
        corpus = generate(s, ROOT, k)
        cohort = from_ss1(corpus.test_set("cohort"), "rq1", fallback=True)
        projected.append(
            project_se(components(_training_rq1(corpus)), games_per_player(cohort), cohort.games)
        )
        two_way.append(one_sided(cohort).se)
    assert 0.75 < np.mean(projected) / np.mean(two_way) < 1.05


def test_more_repeat_play_means_a_larger_se() -> None:
    c = Components(0.2, 0.0004, 0.0002, 0.003, 20.0, 0.0)
    spread = project_se(c, [10] * 90, 150)  # 90 players, 10 games each
    concentrated = project_se(c, [45] * 20, 150)  # 20 players, 45 games each
    assert concentrated > spread


def test_counts_scale_to_150_games() -> None:
    c = Components(0.2, 0.0004, 0.0002, 0.003, 20.0, 0.0)
    assert project_se(c, [5] * 60, 50) == pytest.approx(project_se(c, [15] * 60, 150))


@pytest.mark.parametrize(("counts", "games"), [([], 10), ([0, 3], 10), ([3], 0), ([61] * 10, 100)])
def test_bad_structures_are_refused(counts: list[int], games: int) -> None:
    with pytest.raises(ValueError, match=r"need|seats"):
        project_se(Components(0.2, 0.0, 0.0, 0.003, 20.0, 0.0), counts, games)
