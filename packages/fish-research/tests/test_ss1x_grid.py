"""Tests for fish_research.ss1x (SS1 extension, subtask 3): the grid has D143's settings, the
effects reach the cohort's truths, the seeds are derived from their names, and the criteria and
the reference rule judge as docs/ss1x.md states."""

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest

from fish_research.confirmatory.family import FAMILY, Hypothesis
from fish_research.ss1.corpus import generate
from fish_research.ss1.settings import Settings
from fish_research.ss1.truth import population_truths
from fish_research.ss1x.criteria import (
    COVERAGE,
    Failure,
    Replication,
    allowance,
    choose,
    judge,
)
from fish_research.ss1x.grid import (
    CELLS,
    INFORMATIVE_DRIFT,
    STRESS_CELL,
    Calibration,
    base_settings,
    calibrate_cell,
    centred_informative,
    drift,
    grid,
    read_calibration,
    root,
    settings_for,
)

CALIBRATION = {cell: Calibration({"H1a": 0.01, "H2a": 0.005, "H2c": 0.004}, 0.02) for cell in CELLS}
DOCS = Path(__file__).resolve().parents[3] / "docs"


def test_the_grid_has_d143_s_settings() -> None:
    settings = list(grid(CALIBRATION))
    kinds = [s.kind for s in settings]
    assert kinds.count("expected") == 195
    assert kinds.count("all-alternative") == 15
    assert kinds.count("equivalence") == 135
    assert kinds.count("stress") == 8
    assert len({s.name for s in settings}) == len(settings)
    expected = [s for s in settings if s.kind == "expected"]
    assert sum(len(s.true_nulls) == 3 for s in expected) == 15
    assert {len(s.true_nulls) for s in expected} == {1, 2, 3}
    assert all(s.bootstrap == (s.kind == "equivalence") for s in settings)


def test_false_nulls_are_one_and_three_mdes() -> None:
    effects = {s.name: s.effects for s in grid(CALIBRATION)}
    assert effects["shape 1.0, rho 0.1: H2a false at 3x"] == {"H1a": 0.0, "H2a": 0.015, "H2c": 0.0}
    assert effects["shape 0.5, rho 0.0: H1a+H2c false at 1x"] == {
        "H1a": 0.01,
        "H2a": 0.0,
        "H2c": 0.004,
    }
    assert effects["shape 1.5, rho 0.2: theta -1.25 delta"]["H1a"] == pytest.approx(-0.025)


def test_effects_reach_the_cohort_s_truths() -> None:
    effects: dict[Hypothesis, float] = {"H1a": 0.01, "H2a": 0.03, "H2c": -0.02}
    exact = settings_for(Settings(noise=False), effects)
    cohort = generate(exact, root("selection"), 0).test_set("cohort")
    assert cohort.truth_rq1 == pytest.approx(0.01)
    assert cohort.truth_rq2 == pytest.approx(0.03)
    assert cohort.truth_h2c == pytest.approx(-0.02)
    assert cohort.ratio_rq1 == pytest.approx(0.01)


def test_every_setting_s_truths_are_its_effects_or_it_says_not() -> None:
    """The check the first informative null got past (D182)."""
    for s in grid(CALIBRATION):
        truths = population_truths(s.settings, root("drift/1"))["cohort"]
        assert s.settings.b2_leak is not None
        found = {"H1a": truths[0], "H2a": truths[1], "H2c": truths[1] - s.settings.b2_leak}
        off = max(abs(found[h] - s.effects[h]) for h in FAMILY)
        assert (off < 1e-12) == s.centred, s.name
        if not s.centred:
            assert off > 0.004


def test_the_centred_informative_settings_are_centred() -> None:
    null, alternative = centred_informative(CALIBRATION)
    assert null.true_nulls == FAMILY
    assert alternative.true_nulls == ()
    for s in (null, alternative):
        assert s.settings.informative == 0.3
        assert s.settings.b2_leak is not None
        truths = population_truths(s.settings, root("drift/1"))["cohort"]
        found = {"H1a": truths[0], "H2a": truths[1], "H2c": truths[1] - s.settings.b2_leak}
        # one root is within about four of its own standard errors
        assert found["H1a"] == pytest.approx(s.effects["H1a"], abs=7e-4)
        assert found["H2a"] == pytest.approx(s.effects["H2a"], abs=3e-4)
        assert found["H2c"] == pytest.approx(s.effects["H2c"], abs=3e-4)


def test_the_recorded_drift() -> None:
    settings = settings_for(base_settings(STRESS_CELL, informative=0.3), dict.fromkeys(FAMILY, 0.0))
    few = drift(settings, pools=4)
    assert few["H1a"] == pytest.approx(INFORMATIVE_DRIFT["H1a"], abs=3.5e-4)
    assert few["H2a"] == pytest.approx(INFORMATIVE_DRIFT["H2a"], abs=1.5e-4)
    assert few["H2c"] == few["H2a"]
    plain = drift(settings_for(base_settings(STRESS_CELL), dict.fromkeys(FAMILY, 0.0)), pools=1)
    assert plain == dict.fromkeys(FAMILY, 0.0)


def test_a_negative_effect_is_null_for_a_one_sided_test() -> None:
    by_name = {s.name: s for s in grid(CALIBRATION)}
    below = by_name["shape 1.0, rho 0.1: theta -0.5 delta"]
    assert below.true_nulls == FAMILY
    assert below.zero_effects == ("H2a", "H2c")
    above = by_name["shape 1.0, rho 0.1: theta +0.5 delta"]
    assert above.true_nulls == above.zero_effects == ("H2a", "H2c")
    negative = [s for s in by_name.values() if min(s.effects.values()) < 0]
    assert len(negative) == 60
    assert all(s.kind == "equivalence" and s.true_nulls == FAMILY for s in negative)
    two_sided = replace(below, effects={"H1a": 0.0, "H2a": 0.0, "H2c": -0.01})
    assert two_sided.true_nulls == ("H1a", "H2a")


def test_the_limits_keep_the_checks_they_were_derived_over() -> None:
    settings = [s for s in grid(CALIBRATION) if s.kind in ("expected", "equivalence")]
    assert sum(len(s.zero_effects) + 1 for s in settings if s.zero_effects) == 930


def test_seeds_are_derived_from_the_batch_names() -> None:
    for batch in ("calibration", "selection", "validation"):
        digest = hashlib.sha256(f"fish-ss1x-{batch}".encode()).digest()
        assert root(batch) == int.from_bytes(digest[:8], "big")  # type: ignore[arg-type]
    assert len({root("calibration"), root("selection"), root("validation")}) == 3


def test_calibration_measures_positive_mdes() -> None:
    c = calibrate_cell((1.0, 0.1), corpora=8)
    assert all(c.mde[h] > 0 for h in FAMILY)
    assert c.delta >= 0.0140


def test_the_committed_calibration_covers_every_cell() -> None:
    path = DOCS / "ss1x-calibration.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["corpora"] == 500
    assert int(data["root"]) == root("calibration")
    calibration = read_calibration(path)
    assert set(calibration) == set(CELLS)
    assert all(c.delta >= 0.0140 for c in calibration.values())


def _rep(p: float = 0.5, supported: bool = False, covered: bool = True, **kw) -> Replication:
    return Replication(
        dict.fromkeys(FAMILY, True),
        dict.fromkeys(FAMILY, p),
        dict.fromkeys(FAMILY, supported),
        dict.fromkeys(FAMILY, covered),
        **kw,
    )


def test_the_allowance() -> None:
    assert allowance(4_000) == pytest.approx(0.0569, abs=1e-4)


def test_judging_an_expected_setting() -> None:
    null = next(s for s in grid(CALIBRATION) if s.name.endswith("complete null"))
    good = [_rep()] * 950 + [_rep(p=0.01)] * 50
    assert judge(null, good) == []
    bad = [_rep()] * 900 + [_rep(p=0.01, supported=True)] * 100
    criteria = {f.criterion for f in judge(null, bad)}
    assert {"Type I error of H1a", "family-wise error"} <= criteria
    uncovered = [_rep()] * 920 + [_rep(covered=False)] * 80
    assert any(f.criterion.startswith("coverage") for f in judge(null, uncovered))
    assert COVERAGE == 0.93


def test_judging_false_equivalence() -> None:
    eq = next(s for s in grid(CALIBRATION) if s.name.endswith("theta +1.25 delta"))
    fine = [_rep(declared=False, margin=0.02)] * 1000
    assert judge(eq, fine) == []
    wrong = [_rep(declared=True, margin=0.02)] * 100 + [_rep(declared=False, margin=0.02)] * 900
    assert [f.criterion for f in judge(eq, wrong)] == ["false equivalence"]
    # a declaration against a wide estimated margin is not false
    wide = [_rep(declared=True, margin=0.03)] * 100 + [_rep(declared=False, margin=0.03)] * 900
    assert judge(eq, wide) == []


def test_reported_settings_are_not_judged() -> None:
    stress = next(s for s in grid(CALIBRATION) if s.kind == "stress")
    assert judge(stress, [_rep(p=0.0, supported=True, covered=False)] * 10) == []


def test_the_reference_rule() -> None:
    f = [Failure("x", "family-wise error", 0.07, 0.0569)]
    assert choose({"normal": [], "t": f}) == "normal"
    assert choose({"normal": f, "t": []}) == "t"
    assert choose({"normal": f, "t": f}) == "returns to Dr. Hany"
