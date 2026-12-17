"""Tests for the SS1 extension's generator (subtask 1; D142, D143): each confirmatory
hypothesis's effect can be set on its own, H2c's paired observations exist when B2's leakage
is set, the cohort's player share can differ from the training split's, and every default
leaves a corpus exactly as it was before (fingerprints taken from the code before the change)."""

import math

import numpy as np
import pytest

from fish_research.confirmatory.procedure import from_ss1
from fish_research.ss1.corpus import Corpus, generate
from fish_research.ss1.settings import Settings

ROOT = 20261216

BEFORE: dict[str, list[tuple[float, ...]]] = {
    "central": [
        (12600.0, 1196358.7564068364, 606542.7973524074, 2911479029.512415),
        (12600.0, 56727.51800304948, 28386.53670968292, 283152.9138205081),
        (2100.0, 137347.1124517291, 84690.19907015479, 1019147281.6236012),
        (113400.0, 284369.0, 142161.3763227513, 2124719.0),
        (300.0, 0.0, 0.0, 0.0),
        (300.0, 0.0, 0.0, 0.0),
        (2100.0, 62984592.45726201, 31613130.629635263, 2056127720601.8694),
    ],
    "heavy": [
        (12600.0, 1287598.7986467776, 657291.954844917, 3056964409.1273556),
        (12600.0, 56134.821596713235, 28030.709399516232, 278695.30513914034),
        (2100.0, 137347.1124517291, 84690.19907015479, 1019147281.6236012),
        (113400.0, 284369.0, 142161.3763227513, 2124719.0),
        (300.0, 0.07749377408044861, 0.06614514896961222, 0.14769934785378652),
        (300.0, 0.05519700741057915, -0.003932234308475793, 0.0418918304826803),
        (2100.0, 62984592.45726201, 31613130.629635263, 2056127720601.8694),
    ],
    "informative": [
        (12600.0, 2012938.6807875007, 1020609.1928167369, 3421901338.4154625),
        (12600.0, 57686.29551283847, 28805.403944841353, 294037.28247360757),
        (2100.0, 137347.1124517291, 84690.19907015479, 1019147281.6236012),
        (113400.0, 284369.0, 142161.3763227513, 2124719.0),
        (300.0, 0.025558628056759666, 0.06059930452937262, 0.32484507546893615),
        (300.0, 0.03557986396532336, -0.020990549375344256, 0.08759623844788658),
        (2100.0, 62984592.45726201, 31613130.629635263, 2056127720601.8694),
    ],
}
SETTINGS = {
    "central": Settings(),
    "heavy": Settings(rho=0.05, participation=1.5),
    "informative": Settings(rho=0.1, informative=0.3, carry=0.2),
}


def _fingerprint(c: Corpus) -> list[tuple[float, ...]]:
    """Size, sum, position-weighted sum and sum of squares of each array. Compared at a
    relative tolerance, since numpy's maths differs in the last bit between CPUs (CI's
    runners and an M-series Mac do not match this workspace byte for byte)."""
    out = []
    for a in (c.obs_gain, c.obs_leak, c.game_gain, c.counts, c.players.u, c.players.u2,
              c.game_cards):  # fmt: skip
        x = np.asarray(a, dtype=float).ravel()
        w = np.arange(1, x.size + 1) / x.size
        out.append((float(x.size), float(x.sum()), float((x * w).sum()), float((x * x).sum())))
    return out


def _same(c: Corpus, name: str) -> bool:
    got, want = _fingerprint(c), BEFORE[name]
    return all(
        g[0] == w[0]
        and all(
            math.isclose(u, v, rel_tol=1e-9, abs_tol=1e-9)
            for u, v in zip(g[1:], w[1:], strict=True)
        )
        for g, w in zip(got, want, strict=True)
    )


@pytest.mark.parametrize("name", list(SETTINGS))
def test_defaults_reproduce_the_corpora_from_before(name: str) -> None:
    assert _same(generate(SETTINGS[name], ROOT, 3), name)


@pytest.mark.parametrize("name", list(SETTINGS))
def test_explicit_defaults_change_nothing(name: str) -> None:
    s = SETTINGS[name]
    explicit = s.with_(cohort_leak=s.leak, cohort_rho=s.rho)
    assert _same(generate(explicit, ROOT, 3), name)


def test_b2_leakage_adds_observations_without_moving_the_others() -> None:
    corpus = generate(Settings(b2_leak=0.15), ROOT, 3)
    assert _same(corpus, "central")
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
