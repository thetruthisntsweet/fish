"""Tests for fish_research.ss1x (SS1 extension, subtask 3): the grid has D143's settings, the
effects reach the cohort's truths, the seeds are derived from their names, and the criteria and
the reference rule judge as docs/ss1x.md states."""

import hashlib
import json
from pathlib import Path

import pytest

from fish_research.confirmatory.family import FAMILY, Hypothesis
from fish_research.ss1.corpus import generate
from fish_research.ss1.settings import Settings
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
    Calibration,
    calibrate_cell,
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
