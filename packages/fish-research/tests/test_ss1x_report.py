"""The vectorised judging agrees with ``criteria.judge``, and the report reads per cell."""

from pathlib import Path

import numpy as np
import pytest

from fish_research.confirmatory.family import FAMILY
from fish_research.ss1x import run as runner
from fish_research.ss1x.criteria import Replication, failed, judge, measures
from fish_research.ss1x.grid import grid, read_calibration
from fish_research.ss1x.report import markdown, summarise

CALIBRATION = Path(__file__).resolve().parents[3] / "docs" / "ss1x-calibration.json"


@pytest.fixture(scope="module")
def settings():
    return list(grid(read_calibration(CALIBRATION)))


def fake(n: int, variants: int, seed: int) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    shape = (n, variants, 3)
    margin = rng.uniform(0.005, 0.03, n)
    margin[rng.random(n) < 0.1] = np.nan
    return {
        "p": rng.random(shape) * 0.3,
        "supported": (rng.random(shape) < 0.07).astype(float),
        "covered": (rng.random(shape) < 0.94).astype(float),
        "testable": (rng.random(shape) < 0.97).astype(float),
        "declared": rng.integers(-1, 2, (n, variants)).astype(np.int8),
        "margin": margin,
    }


def records(data: dict[str, np.ndarray], j: int) -> list[Replication]:
    out = []
    for i in range(data["p"].shape[0]):
        d = int(data["declared"][i, j])
        m = float(data["margin"][i])
        out.append(Replication(
            testable={h: bool(data["testable"][i, j, k]) for k, h in enumerate(FAMILY)},
            p={h: float(data["p"][i, j, k]) for k, h in enumerate(FAMILY)},
            supported={h: bool(data["supported"][i, j, k]) for k, h in enumerate(FAMILY)},
            covered={h: bool(data["covered"][i, j, k]) for k, h in enumerate(FAMILY)},
            declared=None if d < 0 else bool(d),
            margin=None if np.isnan(m) else m,
        ))  # fmt: skip
    return out


@pytest.mark.parametrize("seed", range(3))
def test_measures_and_failed_agree_with_judge(settings, seed: int) -> None:
    data = fake(400, 2, seed)
    for setting in settings:
        for j in range(2):
            want = judge(setting, records(data, j))
            got = failed(setting, measures(setting, data, j), 400)
            assert [(f.setting, f.criterion) for f in got] == [
                (f.setting, f.criterion) for f in want
            ]
            assert [f.value for f in got] == pytest.approx([f.value for f in want])
            assert [f.limit for f in got] == pytest.approx([f.limit for f in want])


def test_explore_report_compares_every_variant(settings, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(runner, "CHUNK", 2)
    cell = (1.5, 0.2)
    chosen = [s for s in settings if s.cell == cell and s.kind in ("expected", "equivalence")][:2]
    runner.run(chosen, "explore", {"expected": 2, "equivalence": 2}, tmp_path, workers=1)
    summary = summarise(chosen, tmp_path, "explore")
    assert summary.outcome is None  # the reference rule is the selection batch's
    assert summary.variants == ("normal", "t", "option 1", "option 2")
    assert summary.replications == 2
    for v in summary.variants:
        assert set(summary.worst[v]["coverage of H2c"]) == {cell}
    text = markdown(summary)
    assert "| shape / rho | normal | t | option 1 | option 2 |" in text
    assert "Outcome of the reference rule" not in text
