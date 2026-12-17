"""Tests for the SS1 extension's generator (subtask 1; D142, D143): each confirmatory
hypothesis's effect can be set on its own, H2c's paired observations exist when B2's leakage
is set, the cohort's player share can differ from the training split's, and every default
leaves a corpus exactly as it was before (digests taken before the change)."""

import hashlib

import numpy as np
import pytest

from fish_research.confirmatory.procedure import from_ss1
from fish_research.ss1.corpus import Corpus, generate
from fish_research.ss1.settings import Settings

ROOT = 20261216

BEFORE = {
    "central": "23bfe8f56a1354c3496a5a42de651f0c649fcacf9d380729d544ef44f0353623",
    "heavy": "88eef325b684204c27b80ff52af0eb4fbc232c685adc48757703ef895d103779",
    "informative": "afa33b416e3cff17dce77d2e1c0282ba967d7c5bc9cb2d8a17c819751085e22b",
}
SETTINGS = {
    "central": Settings(),
    "heavy": Settings(rho=0.05, participation=1.5),
    "informative": Settings(rho=0.1, informative=0.3, carry=0.2),
}


def _digest(c: Corpus) -> str:
    h = hashlib.sha256()
    for a in (c.obs_gain, c.obs_leak, c.game_gain, c.counts, c.players.u, c.players.u2,
              c.game_cards):  # fmt: skip
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


@pytest.mark.parametrize("name", list(SETTINGS))
def test_defaults_reproduce_the_corpora_from_before(name: str) -> None:
    assert _digest(generate(SETTINGS[name], ROOT, 3)) == BEFORE[name]


@pytest.mark.parametrize("name", list(SETTINGS))
def test_explicit_defaults_change_nothing(name: str) -> None:
    s = SETTINGS[name]
    explicit = s.with_(cohort_leak=s.leak, cohort_rho=s.rho)
    assert _digest(generate(explicit, ROOT, 3)) == BEFORE[name]


def test_b2_leakage_adds_observations_without_moving_the_others() -> None:
    corpus = generate(Settings(b2_leak=0.15), ROOT, 3)
    assert _digest(corpus) == BEFORE["central"]
    assert corpus.obs_b2 is not None
    assert corpus.obs_b2.shape == corpus.obs_leak.shape


def test_h1a_s_effect_is_the_cohort_s_gain() -> None:
    exact = Settings(noise=False, cohort_shift=-1.0)
    cohort = generate(exact, ROOT, 0).test_set("cohort")
    assert cohort.truth_rq1 == 0.0
    assert cohort.ratio_rq1 == pytest.approx(0.0, abs=1e-12)
    in_pop = generate(exact, ROOT, 0).test_set("in_population")
    assert in_pop.ratio_rq1 == pytest.approx(exact.mu)


def test_h2a_s_effect_is_the_cohort_s_leakage() -> None:
    exact = Settings(noise=False, cohort_leak=0.0)
    corpus = generate(exact, ROOT, 0)
    cohort, in_pop = corpus.test_set("cohort"), corpus.test_set("in_population")
    assert cohort.truth_rq2 == 0.0
    assert cohort.ratio_rq2 == pytest.approx(0.0, abs=1e-12)
    assert in_pop.ratio_rq2 == pytest.approx(exact.leak)


def test_h2c_is_the_paired_difference() -> None:
    exact = Settings(noise=False, cohort_leak=0.25, b2_leak=0.2)
    cohort = generate(exact, ROOT, 0).test_set("cohort")
    assert cohort.truth_h2c == pytest.approx(0.05)
    obs = from_ss1(cohort, "h2c")
    assert obs.total / obs.denominator == pytest.approx(0.05)


def test_b2_shares_the_human_s_game_effect() -> None:
    """B2 plays from the same positions: its deviations per action move with the human's."""
    s = Settings(rho=0.0, b2_leak=0.2, game_share=0.6)
    cohort = generate(s, ROOT, 1).test_set("cohort")
    assert cohort.obs_b2 is not None
    human = cohort.obs_leak / cohort.obs_actions - s.leak
    b2 = cohort.obs_b2 / cohort.obs_actions - 0.2
    assert np.corrcoef(human, b2)[0, 1] > 0.3


def test_h2c_needs_b2() -> None:
    cohort = generate(Settings(), ROOT, 0).test_set("cohort")
    assert cohort.obs_b2 is None
    assert cohort.truth_h2c is None
    with pytest.raises(ValueError, match="no B2"):
        from_ss1(cohort, "h2c")


def test_a_cohort_with_twice_the_player_share() -> None:
    base = generate(Settings(rho=0.1), ROOT, 2)
    stress = generate(Settings(rho=0.1, cohort_rho=0.2), ROOT, 2)
    cohort = base.players.cohort
    assert np.array_equal(base.players.u[~cohort], stress.players.u[~cohort])
    ratio = stress.players.u[cohort] / base.players.u[cohort]
    odds = lambda r: r / (1 - r)  # noqa: E731
    assert np.allclose(ratio, np.sqrt(odds(0.2) / odds(0.1)))


@pytest.mark.parametrize("bad", [{"cohort_rho": 1.0}, {"cohort_rho": -0.1}, {"b2_noise": -1.0}])
def test_bad_extension_settings_are_refused(bad: dict[str, float]) -> None:
    with pytest.raises(ValueError, match="must be"):
        Settings(**bad)  # type: ignore[arg-type]
