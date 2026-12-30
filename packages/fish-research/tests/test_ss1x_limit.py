"""D148's pooled batches and their derived limit (docs/ss1x.md §7)."""

from pathlib import Path

import numpy as np
import pytest
from scipy import stats

from fish_research.confirmatory.family import FAMILY, holm
from fish_research.ss1.corpus import generate
from fish_research.ss1x import limit as lim
from fish_research.ss1x import run as runner
from fish_research.ss1x.grid import POOLED, grid, read_calibration, root, source
from fish_research.ss1x.report import summarise

DOCS = Path(__file__).resolve().parents[3] / "docs"


@pytest.fixture(scope="module")
def settings():
    return list(grid(read_calibration(DOCS / "ss1x-calibration.json")))


def test_pooled_batches_take_two_fresh_roots() -> None:
    assert POOLED == {"selection-2": 2, "validation-2": 2, "selection-3": 2, "validation-3": 2}
    assert source("selection", 4_500) == (root("selection"), 4_500)
    first, second = source("selection-2", 3_999), source("selection-2", 4_000)
    assert first == (root("selection-2/1"), 3_999)
    assert second == (root("selection-2/2"), 0)
    seen = {root(b) for b in ("calibration", "selection", "validation", "explore")}
    fresh = {root(f"{b}/{i}") for b in POOLED for i in (1, 2)}
    assert len(fresh) == 8
    assert not fresh & seen
    with pytest.raises(ValueError, match="pools"):
        source("validation-2", 8_000)


def test_a_pooled_replication_is_its_roots_corpus(settings) -> None:
    i = next(i for i, s in enumerate(settings) if s.kind == "expected")
    outcome = runner.replicate(settings[i], i, "selection-2", 4_001)
    assert list(outcome.by_variant) == ["option 1"]
    corpus = generate(settings[i].settings, root("selection-2/2"), 1)
    again = generate(settings[i].settings, *source("selection-2", 4_001))
    assert np.array_equal(corpus.obs_gain, again.obs_gain)


def test_a_chunk_may_not_straddle_two_roots(settings, tmp_path) -> None:
    i = next(i for i, s in enumerate(settings) if s.kind == "expected")
    with pytest.raises(ValueError, match="one root"):
        runner.run_chunk(settings[i], i, "selection-2", 3_999, 2, tmp_path)


def test_ranks_reject_exactly_five_percent_and_break_ties() -> None:
    rng = np.random.default_rng(0)
    p = np.concatenate([rng.random(3_000), np.ones(1_000)])  # untestable: p = 1, tied
    u = lim._ranks(p, rng)
    assert (u <= 0.05).sum() == 200
    assert sorted(u) == pytest.approx(np.arange(1, 4_001) / 4_000)
    assert (np.argsort(np.argsort(u))[:3_000] == np.argsort(np.argsort(p[:3_000]))).all()


def test_vectorised_holm_matches_the_familys() -> None:
    rng = np.random.default_rng(1)
    p = rng.random((500, 3)) * 0.1
    for nulls in ([0], [1, 2], [0, 1, 2]):
        got = lim._holm_any(p, nulls)
        for row, any_ in zip(p, got, strict=True):
            adjusted = holm(dict(zip(FAMILY, row.tolist(), strict=True)))
            assert any_ == any(adjusted[FAMILY[m]] <= 0.05 for m in nulls)


def test_identical_checks_need_no_correction() -> None:
    column = np.zeros(4_000, bool)
    column[:200] = True
    limit = lim.calibrate(np.column_stack([column] * 50), "test")
    assert limit.distinct_checks == 1
    # rates move in steps of 1/8,000 (0.05 in z), so allow a few steps of noise
    assert limit.z == pytest.approx(stats.norm.isf(0.05), abs=0.2)


def test_independent_checks_get_the_sidak_correction() -> None:
    rng = np.random.default_rng(2)
    columns = np.zeros((4_000, 20), bool)
    for c in range(20):
        columns[rng.choice(4_000, 200, replace=False), c] = True
    limit = lim.calibrate(columns, "test", draws=1_000)
    sidak = stats.norm.isf(1 - 0.95 ** (1 / 20))
    assert limit.z == pytest.approx(sidak, abs=0.2)
    assert limit.bonferroni > limit.limit


def test_the_committed_limit(settings) -> None:
    committed = lim.read_limit(DOCS / "ss1x-limit.json")
    assert committed.replications == 8_000
    assert committed.level == 0.95
    assert committed.checks == sum(
        len(s.zero_effects) + 1 for s in settings
        if s.kind in ("expected", "equivalence") and s.zero_effects
    )  # fmt: skip
    se = (0.05 * 0.95 / 8_000) ** 0.5
    assert committed.limit == pytest.approx(0.05 + committed.z * se)
    assert 0.05 < committed.limit < committed.bonferroni
    assert "aa2f654" in committed.calibrated_on


def test_pooled_batches_are_judged_on_the_derived_limit(settings, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(runner, "CHUNK", 2)
    chosen = [s for s in settings if s.kind == "expected"][:1]
    runner.run(chosen, "selection-2", {"expected": 2}, tmp_path, workers=1)
    with pytest.raises(ValueError, match="derived limit"):
        summarise(chosen, tmp_path, "selection-2")
    with pytest.raises(ValueError, match="allowance"):
        summarise(chosen, tmp_path, "explore", 0.0575)
    strict = summarise(chosen, tmp_path, "selection-2", -1.0)  # every error rate fails
    assert strict.outcome == "returns to Dr. Hany"
    loose = summarise(chosen, tmp_path, "selection-2", 1.0)
    assert loose.variants == ("option 1",)
    coverage_failed = any(f.criterion.startswith("coverage") for f in loose.failures["option 1"])
    assert loose.outcome == ("returns to Dr. Hany" if coverage_failed else "option 1 confirmed")


def test_validation_2_reports_the_shape_1_5_cells_without_judging_them(
    settings, tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(runner, "CHUNK", 2)
    marginal = next(s for s in settings if s.kind == "expected" and s.cell == (1.5, 0.2))
    other = next(s for s in settings if s.kind == "expected" and s.cell == (1.0, 0.2))
    for batch in ("validation-2", "selection-2"):
        runner.run([marginal], batch, {"expected": 2}, tmp_path, workers=1)
        summary = summarise([marginal], tmp_path, batch, -1.0)  # every error rate fails
        if batch == "validation-2":
            assert summary.failures["option 1"] == []
            assert summary.noted["option 1"]
            assert summary.outcome == "option 1 confirmed"
        else:
            assert summary.noted["option 1"] == []  # selection batch 2 judged every cell
            assert summary.outcome == "returns to Dr. Hany"
    both = tmp_path / "both"
    runner.run([marginal, other], "validation-2", {"expected": 2}, both, workers=1)
    summary = summarise([marginal, other], both, "validation-2", -1.0)
    assert {f.setting for f in summary.failures["option 1"]} == {other.name}
    assert summary.outcome == "returns to Dr. Hany"


def test_d150_batches_run_option_3_on_fresh_roots() -> None:
    names = {b: [v.name for v in runner.variants(b)] for b in ("explore-2", "selection-3")}
    assert names == {"explore-2": ["option 1", "option 3"], "selection-3": ["option 3"]}
    assert [v.name for v in runner.variants("validation-3")] == ["option 3"]
    (three,) = runner.D150
    assert (three.reference, three.variance, three.dof) == ("t", "CR2", "imbens-kolesar")
    used = {root(b) for b in ("calibration", "selection", "validation", "explore")}
    used |= {root(f"{b}/{i}") for b in ("selection-2", "validation-2") for i in (1, 2)}
    new = {root("explore-2")} | {root(f"{b}/{i}") for b in ("selection-3", "validation-3")
                                 for i in (1, 2)}  # fmt: skip
    assert len(new) == 5
    assert not new & used
    assert lim.FILES["selection-3"] == lim.FILES["validation-3"] == "ss1x-limit-3.json"
    assert lim.FILES["selection-2"] == "ss1x-limit.json"


def test_option_3_is_confirmed_by_its_own_batches(settings, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(runner, "CHUNK", 2)
    chosen = [s for s in settings if s.kind == "expected"][:1]
    runner.run(chosen, "selection-3", {"expected": 2}, tmp_path, workers=1)
    strict = summarise(chosen, tmp_path, "selection-3", -1.0)
    assert strict.variants == ("option 3",)
    assert strict.outcome == "returns to Dr. Hany"
    loose = summarise(chosen, tmp_path, "selection-3", 1.0)
    coverage_failed = any(f.criterion.startswith("coverage") for f in loose.failures["option 3"])
    assert loose.outcome == ("returns to Dr. Hany" if coverage_failed else "option 3 confirmed")


def test_the_limit_can_be_calibrated_on_option_3(settings, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(runner, "CHUNK", 4)
    chosen = [s for s in settings if s.kind == "expected" and s.zero_effects][:2]
    runner.run(chosen, "explore-2", {"expected": 4}, tmp_path, workers=1)
    one, names = lim.null_indicators(chosen, tmp_path, "explore-2", "option 1")
    three, _ = lim.null_indicators(chosen, tmp_path, "explore-2", "option 3")
    assert one.shape == three.shape == (4, len(names))
