"""Tests for fish_research.confirmatory.procedure (subtask 5): the whole procedure end to end
on a corpus from SS1's generator. H2c's per-action differences are a stand-in here (RQ2's
leakage less a fixed B2 leakage per action); the SS1 extension supplies a real generator for
them."""

import numpy as np
import pytest

from fish_research.confirmatory.family import FAMILY
from fish_research.confirmatory.observations import Observations
from fish_research.confirmatory.procedure import analyse, from_ss1, two_way_test
from fish_research.confirmatory.twoway import one_sided, two_sided
from fish_research.ss1.corpus import TestSet, generate
from fish_research.ss1.intervals import data, two_way
from fish_research.ss1.settings import Settings

ROOT = 20261216


@pytest.fixture(scope="module")
def corpus_sets() -> tuple[TestSet, TestSet]:
    corpus = generate(Settings(rho=0.05), ROOT, 0)
    return corpus.test_set("cohort"), corpus.test_set("in_population")


def _stand_in_h2c(test: TestSet, b2_per_action: float) -> Observations:
    y = test.obs_leak - b2_per_action * test.obs_actions
    return Observations.of(y.tolist(), test.obs_actions.tolist(), test.obs_game.tolist(),
                           test.obs_player.tolist())  # fmt: skip


def _family(test: TestSet, b2: float) -> dict[str, Observations]:
    return {"H1a": from_ss1(test, "rq1"), "H2a": from_ss1(test, "rq2"),
            "H2c": _stand_in_h2c(test, b2)}  # fmt: skip


@pytest.mark.parametrize("question", ["rq1", "rq2"])
def test_from_ss1_gives_ss1_s_two_way_interval(corpus_sets, question: str) -> None:
    cohort, _ = corpus_sets
    mine = one_sided(from_ss1(cohort, question))  # type: ignore[arg-type]
    ss1 = two_way(data(cohort, question))  # type: ignore[arg-type]
    assert mine.estimate == pytest.approx(ss1.estimate)
    assert mine.se == pytest.approx(ss1.se)


def test_the_whole_procedure_runs_and_reproduces(corpus_sets) -> None:
    cohort, in_pop = corpus_sets
    b2 = float(cohort.obs_leak.sum() / cohort.obs_actions.sum()) - 0.05
    kwargs = {"seed": 7, "se150": 0.004, "resamples": 1_000}
    report = analyse(_family(cohort, b2), _family(in_pop, b2), **kwargs)  # type: ignore[arg-type]
    again = analyse(_family(cohort, b2), _family(in_pop, b2), **kwargs)  # type: ignore[arg-type]
    assert repr(report) == repr(again)  # NaN fields (H2c has no one-sided bound) defeat ==
    assert list(report.decisions) == list(FAMILY)
    assert all(d.companion is not None for d in report.decisions.values())
    assert set(report.in_population) == set(FAMILY)
    assert report.cohort_equivalence is not None
    assert report.cohort_equivalence.margin == pytest.approx(0.0140)
    assert report.in_population_equivalence is not None
    # the generator's gains and leakage are positive at these settings
    assert report.decisions["H1a"].result.estimate > 0
    assert report.decisions["H2a"].result.estimate > 0


def test_the_procedure_runs_d148s_test(corpus_sets) -> None:
    cohort, _ = corpus_sets
    family = _family(cohort, 0.0)
    report = analyse(family, seed=1, resamples=200)  # type: ignore[arg-type]
    assert (report.reference, report.variance, report.dof) == ("t", "CR2", "bell-mccaffrey")
    for h in FAMILY:
        result = report.decisions[h].result
        run = one_sided if h != "H2c" else two_sided
        want = run(family[h], "t", variance="CR2", dof="bell-mccaffrey")
        assert repr(result) == repr(want)
        assert repr(two_way_test(family[h], h)) == repr(result)
        assert result.variance == "CR2"
        assert result.dof == "bell-mccaffrey"
        assert result.df is not None
        assert result.df < min(result.players, result.games) - 1  # fewer than D142's t


def test_d148_is_at_least_as_conservative_as_d142s_references(corpus_sets) -> None:
    cohort, _ = corpus_sets
    family = _family(cohort, 0.0)
    for h in FAMILY:
        run = one_sided if h != "H2c" else two_sided
        new = two_way_test(family[h], h)
        for reference in ("normal", "t"):
            assert new.p >= run(family[h], reference).p  # type: ignore[arg-type]


def test_no_se150_means_no_cohort_equivalence(corpus_sets) -> None:
    cohort, _ = corpus_sets
    report = analyse(_family(cohort, 0.0), seed=1, resamples=200)  # type: ignore[arg-type]
    assert report.cohort_equivalence is None
    assert report.in_population_equivalence is None
    assert report.in_population == {}


def test_an_untestable_hypothesis_flows_through(corpus_sets) -> None:
    cohort, _ = corpus_sets
    family = _family(cohort, 0.0)
    family["H2c"] = Observations.of([1.0, 2.0], [1.0, 1.0], [0, 0], [0, 1])  # one game
    report = analyse(family, seed=1, resamples=200)  # type: ignore[arg-type]
    assert report.decisions["H2c"].verdict == "not testable"
    assert report.decisions["H2c"].holm == 1.0


def test_the_cohort_must_hold_the_whole_family(corpus_sets) -> None:
    cohort, _ = corpus_sets
    family = _family(cohort, 0.0)
    del family["H2c"]
    with pytest.raises(ValueError, match="needs observations"):
        analyse(family, seed=1)  # type: ignore[arg-type]


def test_the_bootstrap_seeds_are_derived_from_the_report_seed(corpus_sets) -> None:
    cohort, _ = corpus_sets
    report = analyse(_family(cohort, 0.0), seed=40, resamples=100)  # type: ignore[arg-type]
    seeds = [d.companion.seed for d in report.decisions.values() if d.companion is not None]
    assert seeds == [41, 42, 43]
    assert np.isfinite(report.decisions["H1a"].result.se)
