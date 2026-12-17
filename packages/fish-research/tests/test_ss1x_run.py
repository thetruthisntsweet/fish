"""The SS1 extension's runner and report (docs/ss1x.md)."""

import dataclasses
from pathlib import Path

import numpy as np
import pytest

from fish_research.confirmatory.family import FAMILY
from fish_research.ss1.corpus import TRAIN, generate
from fish_research.ss1x import run as runner
from fish_research.ss1x.grid import grid, read_calibration, root
from fish_research.ss1x.report import markdown, summarise
from fish_research.ss2 import components

CALIBRATION = Path(__file__).resolve().parents[3] / "docs" / "ss1x-calibration.json"


@pytest.fixture(scope="module")
def settings():
    return list(grid(read_calibration(CALIBRATION)))


def index_of(settings, kind):
    return next(i for i, s in enumerate(settings) if s.kind == kind)


def test_training_rq1_covers_the_training_split(settings):
    corpus = generate(settings[0].settings, root("selection"), 0)
    obs = runner.training_rq1(corpus)
    assert obs.games == int((corpus.game_split == TRAIN).sum())
    assert np.isfinite(components(obs).rate)


def test_replication_is_deterministic(settings):
    i = index_of(settings, "equivalence")
    a = runner.replicate(settings[i], i, "selection", 3)
    b = runner.replicate(settings[i], i, "selection", 3)
    assert repr(a) == repr(b)
    for r in a.by_variant.values():
        assert r.declared is not None
        assert r.margin is not None
        assert r.margin >= 0.0140
        assert set(r.p) == set(FAMILY)


def test_batches_differ(settings):
    i = index_of(settings, "expected")
    a = runner.replicate(settings[i], i, "selection", 0)
    b = runner.replicate(settings[i], i, "validation", 0)
    assert a.by_variant["normal"].p != b.by_variant["normal"].p


def test_expected_settings_skip_the_bootstrap(settings):
    i = index_of(settings, "expected")
    r = runner.replicate(settings[i], i, "selection", 0).by_variant["t"]
    assert r.declared is None
    assert r.margin is None


def test_chunks_round_trip_and_resume(settings, tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CHUNK", 2)
    chosen = [settings[index_of(settings, "expected")], settings[index_of(settings, "equivalence")]]
    replications = {"expected": 3, "equivalence": 2}
    assert runner.run(chosen, "selection", replications, tmp_path, workers=1) == 3
    assert runner.run(chosen, "selection", replications, tmp_path, workers=1) == 0
    loaded = runner.load(tmp_path, "selection", 1)
    direct = runner.replicate(chosen[1], 1, "selection", 1).by_variant
    for reference in ("normal", "t"):
        assert len(loaded[reference]) == 2
        got, want = loaded[reference][1], direct[reference]
        assert got.declared == want.declared
        assert got.supported == want.supported
        assert np.allclose(list(got.p.values()), list(want.p.values()), equal_nan=True)
        assert got.margin == pytest.approx(want.margin)
    summary = summarise(chosen, tmp_path, "selection")
    assert summary.replications == 2  # the fewest in any setting
    assert "Outcome of the reference rule" in markdown(summary)


def test_interrupted_chunk_is_rerun(settings, tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CHUNK", 2)
    chosen = [dataclasses.replace(settings[index_of(settings, "expected")])]
    path = runner.chunk_path(tmp_path, "selection", 0, 0)
    path.parent.mkdir(parents=True)
    path.with_suffix(".tmp.npz").write_bytes(b"partial")
    assert [t[1] for t in runner.tasks(chosen, "selection", {"expected": 4}, tmp_path)] == [0, 2]


def test_selection_and_validation_keep_d142s_pair() -> None:
    for batch in ("selection", "validation"):
        assert [(v.name, v.reference, v.variance, v.dof) for v in runner.variants(batch)] == [
            ("normal", "normal", "CR1", "clusters"),
            ("t", "t", "CR1", "clusters"),
        ]
    with pytest.raises(ValueError, match="no variants"):
        runner.variants("calibration")


def test_explore_runs_the_options_on_its_own_seeds(settings) -> None:
    names = [v.name for v in runner.variants("explore")]
    assert names == ["normal", "t", "option 1", "option 2"]
    assert root("explore") not in {root("selection"), root("validation"), root("calibration")}
    i = index_of(settings, "equivalence")
    explore = runner.replicate(settings[i], i, "explore", 0)
    assert list(explore.by_variant) == names
    plain = runner.replicate(settings[i], i, "selection", 0)
    assert explore.by_variant["t"].p != plain.by_variant["t"].p  # different corpora
    t, one, two = (explore.by_variant[n] for n in ("t", "option 1", "option 2"))
    assert t.margin == one.margin == two.margin  # the margin does not depend on the variant
    assert two.p != t.p  # same variance, fewer degrees of freedom


def test_explore_chunks_name_their_variants(settings, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(runner, "CHUNK", 2)
    chosen = [settings[index_of(settings, "expected")]]
    runner.run(chosen, "explore", {"expected": 2}, tmp_path, workers=1)
    path = runner.chunk_path(tmp_path, "explore", 0, 0)
    with np.load(path) as stored:
        assert list(stored["variants"]) == ["normal", "t", "option 1", "option 2"]
        assert stored["p"].shape == (2, 4, 3)
    (tmp_path / "selection").mkdir()
    path.parent.rename(tmp_path / "selection" / "000")  # explore's chunk where selection's go
    with pytest.raises(ValueError, match="variants"):
        runner.load_arrays(tmp_path, "selection", 0)


def test_chunks_from_before_variants_were_named_load_as_d142(settings, tmp_path) -> None:
    folder = tmp_path / "selection" / "000"
    folder.mkdir(parents=True)
    rng = np.random.default_rng(0)
    np.savez_compressed(folder / "00000.npz", p=rng.random((3, 2, 3)),
                        supported=np.zeros((3, 2, 3)), covered=np.ones((3, 2, 3)),
                        testable=np.ones((3, 2, 3)), declared=np.full((3, 2), -1, np.int8),
                        margin=np.full(3, np.nan))  # fmt: skip
    data = runner.load_arrays(tmp_path, "selection", 0)
    assert data["p"].shape == (3, 2, 3)
    assert set(runner.load(tmp_path, "selection", 0)) == {"normal", "t"}
