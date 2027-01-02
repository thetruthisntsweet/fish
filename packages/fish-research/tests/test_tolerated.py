"""How strong an evening's effect the main tests stand (fish_research.ss1x.tolerated)."""

import json
from pathlib import Path

import numpy as np
import pytest

from fish_research.ss1.corpus import generate
from fish_research.ss1x import agreement as ag
from fish_research.ss1x import tolerated as to
from fish_research.ss1x.grid import root
from fish_research.ss1x.nights import Calendar
from fish_research.ss1x.ways import DESIGNS, base_settings_of

CALENDAR = Calendar((11, 9, 12, 8), (30, 25, 35, 20, 30), 3)
DESIGN = DESIGNS[5]


def judged(*passes: bool, sizes: tuple[float, ...] = to.SIZES) -> list[to.Judged]:
    return [to.Judged(s, 0.05, 0.95, {}, p) for s, p in zip(sizes, passes, strict=False)]


def test_the_tolerated_size_has_to_be_unbroken() -> None:
    assert to.tolerated(judged(True, True, True, True, True)) == 1.0
    assert to.tolerated(judged(True, True, False, True, True)) == 0.1  # a later pass is no help
    assert to.tolerated(judged(True, False, True, True, True)) == 0.0
    assert to.tolerated(judged(False, True, True, True, True)) is None


def test_the_finer_round_is_between_the_last_pass_and_the_first_failure() -> None:
    assert to.finer(judged(True, True, False, True, False)) == (0.1375, 0.175, 0.2125)
    assert to.finer(judged(True, True, True, True, False)) == (0.625, 0.75, 0.875)
    assert to.finer(judged(True, False, False, False, False)) == (0.025, 0.05, 0.075)
    assert to.finer(judged(True, True, True, True, True)) == ()
    assert to.finer(judged(False, True, True, True, True)) == ()


def test_both_rounds_are_judged_together() -> None:
    first = judged(True, True, False, True, True)
    sizes = to.finer(first)
    assert to.tolerated([*first, *judged(True, True, False, sizes=sizes)]) == 0.175
    assert to.tolerated([*first, *judged(True, False, True, sizes=sizes)]) == 0.1375
    assert to.tolerated([*first, *judged(False, True, True, sizes=sizes)]) == 0.1


def test_a_size_passes_only_if_every_design_and_influence_does() -> None:
    """Estimates of 0 never reject and always cover. One bad design, influence and size."""
    groups = 200
    values = np.zeros((3, groups, len(to.INFLUENCES), 2, 3, 5))
    values[..., [1, 3]] = 1.0
    values[..., [2, 4]] = 20.0
    registered = np.full((3, groups, 3), 0.001)
    fine = to.judge(values, registered, (0.0, 0.1), 0.0588)
    assert [j.passes for j in fine] == [True, True]
    assert fine[0].coverage == 1.0
    values[1, :14, 2, 1, 1, 0] = 50.0  # 7% of one design's groups, for H2a
    bad = to.judge(values, registered, (0.0, 0.1), 0.0588)
    assert [j.passes for j in bad] == [True, False]
    assert bad[1].error == pytest.approx(0.07)
    assert bad[1].by_influence["pairs 3"][0] == pytest.approx(0.07)
    assert bad[1].by_influence["none"][0] == 0
    values[1, 11:14, 2, 1, 1, 0] = 0.0
    assert to.judge(values, registered, (0.0, 0.1), 0.0588)[1].passes  # 5.5%
    values[2, :15, 0, 0, 2, 0] = -50.0  # coverage 92.5%
    assert not to.judge(values, registered, (0.0, 0.1), 0.2)[0].passes


def test_a_corpus_is_tested_as_in_d189s_batch() -> None:
    before = ag.replicate(DESIGN, 3, 1, (ag.Case(),)).values[0]
    plain = generate(base_settings_of(DESIGN), 3, 1, to.ZERO)
    now, actions = to.tested(plain, None)
    np.testing.assert_allclose(now, before)
    np.testing.assert_allclose(to.tested(plain, actions)[0], before)


def test_a_group_has_every_influence_and_size() -> None:
    group = to.replicate(DESIGN, 3, 0, CALENDAR, (0.0, 1.0))
    assert group.values.shape == (len(to.INFLUENCES), 2, 3, 5)
    estimates = group.values[..., 0]
    assert len(np.unique(estimates.round(12))) == estimates.size  # no two cases are the same
    alone = to.replicate(DESIGN, 3, 0, CALENDAR, (1.0,))
    np.testing.assert_array_equal(alone.values[:, 0], group.values[:, 1])
    assert (group.registered > 0).all()


def test_the_cases_are_those_approved() -> None:
    assert to.SIZES == (0, 0.1, 0.25, 0.5, 1)
    assert [c.name for c in to.INFLUENCES] == [
        "none", "table 1", "pairs 3", "pairs 3 + teammates 2",
    ]  # fmt: skip
    assert to.GROUPS == 8_000
    assert len(DESIGNS) == 24
    assert len(to.CELLS) == 12
    names = (to.BATCH, to.FINER, to.ODDS, ag.BATCH, "influence-measured")
    assert len({root(n) for n in names}) == len(names)


@pytest.mark.statistical
def test_the_odds_of_leakage_are_what_the_setting_makes_them() -> None:
    """At an average size: the game's share is 0.2, and habits have rho of all but the evening."""
    cell = to.CELLS.index((1.0, 0.05))
    found = np.mean([to.odds_group(cell, k) for k in range(4)], axis=0)
    assert found[1] == pytest.approx(0.2 * 0.95, rel=0.25)
    assert 0 < found[0] < found[1]  # the gain has less of it


def test_the_odds_come_from_training_games_on_many_evenings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Few evenings here, so that it is quick. The nightly test has the figures."""
    monkeypatch.setattr(to, "ODDS_CALENDAR", Calendar((20,), (5,) * 30, 0))
    found = to.odds_group(0, 0)
    assert found.shape == (3,)
    assert ((found >= 0) & (found < 2)).all()
    assert found.max() > 0


def test_a_size_as_a_share() -> None:
    at_one = np.array([0.1, 0.25])
    assert to.share_of(1.0, at_one) == pytest.approx([0.1 / 1.1, 0.2])
    assert to.share_of(0.5, at_one)[1] == pytest.approx(0.125 / 1.125)
    assert to.share_of(0.0, at_one).tolist() == [0, 0]


def test_the_report_takes_the_smallest_share_and_halves_it() -> None:
    at_one = np.full((12, 3), 0.25)
    at_one[7] = [0.1, 0.2, 0.15]
    found = to.report(CALENDAR, 0.0588, judged(True, True, True, True, True), at_one, at_one)
    assert found["tolerated share"] == pytest.approx(
        {"gain": 0.1 / 1.1, "leakage": 0.2 / 1.2, "difference": 0.15 / 1.15}, abs=1e-5
    )
    assert found["the condition asks for at most"] == pytest.approx(
        {"gain": 0.05 / 1.1, "leakage": 0.1 / 1.2, "difference": 0.075 / 1.15}, abs=1e-5
    )
    none = to.report(CALENDAR, 0.0588, judged(False, True, True, True, True), at_one, at_one)
    assert none["tolerated share"] is None
    assert none["the condition asks for at most"] is None
    json.dumps(found)


def test_a_run_goes_on_where_it_stopped_and_refuses_other_evenings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(to, "GROUPS", 2)
    monkeypatch.setattr(to, "CHUNK", 1)
    monkeypatch.setattr(to, "DESIGNS", DESIGNS[:2])
    path = tmp_path / "counts.json"
    path.write_text(json.dumps({"cohort": [11, 9, 12, 8], "others": [30, 25, 35, 20, 30],
                                "shared": 3}))  # fmt: skip
    assert to.read_calendar(path) == CALENDAR
    sizes = (0.0, 1.0)
    made = to.stamp(CALENDAR)
    for design in range(2):
        for start in range(2):
            to.run_chunk(to.BATCH, design, start, 1, CALENDAR, sizes, tmp_path, made)
    assert to.run(to.BATCH, tmp_path, CALENDAR, sizes, 1) == 0
    found = to.load_and_judge(to.BATCH, tmp_path, CALENDAR, sizes, 0.0588)
    assert [j.size for j in found] == [0.0, 1.0]
    other = Calendar((12, 8, 12, 8), (30, 25, 35, 20, 30), 3)
    with pytest.raises(RuntimeError, match="other evenings"):
        to.run(to.BATCH, tmp_path, other, sizes, 1)
    with pytest.raises(RuntimeError, match="other sizes"):
        to.run(to.BATCH, tmp_path, CALENDAR, (0.0, 0.5), 1)
    with pytest.raises(RuntimeError, match="the code changed"):
        to.run_chunk(to.BATCH, 0, 0, 1, CALENDAR, sizes, tmp_path, "other code")
    path.write_text("{}")
    with pytest.raises(ValueError, match="not a file of evening counts"):
        to.read_calendar(path)
