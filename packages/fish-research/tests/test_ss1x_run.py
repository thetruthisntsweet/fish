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
    for r in a.by_reference.values():
        assert r.declared is not None
        assert r.margin is not None
        assert r.margin >= 0.0140
        assert set(r.p) == set(FAMILY)


def test_batches_differ(settings):
    i = index_of(settings, "expected")
    a = runner.replicate(settings[i], i, "selection", 0)
    b = runner.replicate(settings[i], i, "validation", 0)
    assert a.by_reference["normal"].p != b.by_reference["normal"].p


def test_expected_settings_skip_the_bootstrap(settings):
    i = index_of(settings, "expected")
    r = runner.replicate(settings[i], i, "selection", 0).by_reference["t"]
    assert r.declared is None
    assert r.margin is None


def test_chunks_round_trip_and_resume(settings, tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CHUNK", 2)
    chosen = [settings[index_of(settings, "expected")], settings[index_of(settings, "equivalence")]]
    replications = {"expected": 3, "equivalence": 2}
    assert runner.run(chosen, "selection", replications, tmp_path, workers=1) == 3
    assert runner.run(chosen, "selection", replications, tmp_path, workers=1) == 0
    loaded = runner.load(tmp_path, "selection", 1)
    direct = runner.replicate(chosen[1], 1, "selection", 1).by_reference
    for reference in ("normal", "t"):
        assert len(loaded[reference]) == 2
        got, want = loaded[reference][1], direct[reference]
        assert got.declared == want.declared
        assert got.supported == want.supported
        assert np.allclose(list(got.p.values()), list(want.p.values()), equal_nan=True)
        assert got.margin == pytest.approx(want.margin)
    summary = summarise(chosen, tmp_path, "selection")
    assert summary.replications == {chosen[0].name: 3, chosen[1].name: 2}
    assert "Outcome of the reference rule" in markdown(summary)


def test_interrupted_chunk_is_rerun(settings, tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CHUNK", 2)
    chosen = [dataclasses.replace(settings[index_of(settings, "expected")])]
    path = runner.chunk_path(tmp_path, "selection", 0, 0)
    path.parent.mkdir(parents=True)
    path.with_suffix(".tmp.npz").write_bytes(b"partial")
    assert [t[1] for t in runner.tasks(chosen, "selection", {"expected": 4}, tmp_path)] == [0, 2]
