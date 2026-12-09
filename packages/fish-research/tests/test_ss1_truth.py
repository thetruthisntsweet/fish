"""What SS1's intervals should cover (SS1 Simulation Plan, item 1)."""

import numpy as np
import pytest

from fish_research.ss1.corpus import generate
from fish_research.ss1.model import Players
from fish_research.ss1.settings import RATES, Settings
from fish_research.ss1.truth import expected_terms, in_population_truth, population_truths

ROOT = 20261208


def test_population_truths_are_exact_when_traits_are_independent_of_play() -> None:
    settings = Settings(rho=0.2, carry=0.3, mix=0.5, cohort_shift=1 / 3)
    truths = population_truths(settings, ROOT)
    assert truths["cohort"] == (settings.cohort_mu(), settings.leak)
    assert truths["thousand"] == (settings.mu, settings.leak)


def test_a_proportional_shift_raises_the_cohorts_truth_by_its_size() -> None:
    settings = Settings(cohort_shift=1 / 3)
    assert settings.cohort_mu() == pytest.approx(settings.mu * 4 / 3)
    # Only asks shift; asks carry more than all the gain (calls carry a negative share), so
    # shifting them alone raises the cohort's gain by more than the proportional shift.
    by_kind = settings.with_(shift_by_kind=True)
    assert by_kind.cohort_mu() > settings.mu * 4 / 3


def test_a_by_kind_shift_raises_the_truth_by_asks_share_of_the_gain() -> None:
    """The cohort's truth under an asks-only shift is mu * (1 + shift * asks' share)."""
    for kind_factor in ((1.2, -0.5, 0.3), (1.0, 11.0, 11.0)):
        settings = Settings(kind_factor=kind_factor, cohort_shift=1 / 3, shift_by_kind=True)
        expected = settings.mu * (1 + settings.asks_share() / 3)
        assert settings.cohort_mu() == pytest.approx(expected)
    assert Settings().asks_share() == pytest.approx(4512 / 4450.8)  # 101.4%


def test_informative_participation_moves_the_population_truth() -> None:
    """Heavy players carry more weight in the statistic, so a trait that rises with activity
    raises the truth itself, not only the variance (item 2)."""
    settings = Settings(rho=0.1, informative=0.5)
    truths = population_truths(settings, ROOT)
    assert truths["cohort"][0] > settings.mu
    assert truths["thousand"][0] > settings.mu
    assert truths["cohort"][1] > settings.leak
    assert population_truths(settings, ROOT) == truths
    lower = population_truths(settings.with_(informative=-0.5), ROOT)
    assert lower["cohort"][0] < settings.mu


def test_the_in_population_truth_holds_these_players_traits() -> None:
    settings = Settings(rho=0.2)
    corpus = generate(settings, ROOT, 0)
    rq1, rq2 = corpus.truths["in_population"]
    assert rq1 != settings.mu
    assert rq2 != settings.leak
    # Without traits it is the population's.
    plain = generate(settings.with_(rho=0.0), ROOT, 0)
    assert plain.truths["in_population"] == pytest.approx((settings.mu, settings.leak))


def test_the_in_population_truth_tracks_the_test_sets_own_ratio() -> None:
    """Across corpora, the test set's statistic scatters around its own players' truth, not
    the population's: the errors from the in-population truth are smaller."""
    settings = Settings(rho=0.2, participation=1.5)
    own, population = [], []
    for k in range(30):
        corpus = generate(settings, ROOT, k)
        test = corpus.test_set("in_population")
        own.append(test.ratio_rq1 - test.truth_rq1)
        population.append(test.ratio_rq1 - settings.mu)
    assert np.mean(np.square(own)) < np.mean(np.square(population))


def test_fresh_players_use_their_own_tables() -> None:
    settings = Settings(rho=0.2, fresh_players=True)
    corpus = generate(settings, ROOT, 0)
    tables = corpus.tables[corpus.game_split == 2]
    truth = in_population_truth(settings, corpus.players, tables, np.random.default_rng(0))
    assert truth == corpus.truths["in_population"]


def test_expected_terms_by_hand() -> None:
    settings = Settings(carry=0.5, trait_kinds=("ask",))
    u = np.arange(6.0)
    u2 = np.ones(6)
    rates = np.tile(RATES, (6, 1))
    tables = np.arange(6).reshape(1, 6)
    gain, actions, leak = expected_terms(settings, u, u2, rates, tables)
    ask_size = float(RATES[:3] @ np.abs(settings.gain_weights()[:3]))
    before = np.roll(u, 1)
    assert gain == pytest.approx(float((u + 0.5 * before).sum()) * ask_size)
    assert actions == pytest.approx(6 * RATES.sum())
    assert leak == pytest.approx(6 * RATES[:3].sum())


def test_players_carry_their_weights() -> None:
    corpus = generate(Settings(participation=0.5), ROOT, 0)
    assert isinstance(corpus.players, Players)
    np.testing.assert_allclose(corpus.players.weights, np.exp(0.5 * corpus.players.z))
