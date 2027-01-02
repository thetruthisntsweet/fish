"""The batch for the evening interval (fish_research.ss1x.evening_interval)."""

import json
from pathlib import Path

import numpy as np
import pytest

from fish_research.confirmatory import evenings as ev
from fish_research.ss1x import evening_interval as ei
from fish_research.ss1x import nights as ni
from fish_research.ss1x import tolerated as to
from fish_research.ss1x.grid import root
from fish_research.ss1x.nights import Calendar

OTHERS = (30, 12, 25, 8, 20, 15)
AT_ONE = np.tile([0.14, 0.19, 0.19], (len(to.CELLS), 1))
CALENDAR = Calendar((5, 6), OTHERS, 1)


def made(rate: float, level: float = 0.95) -> np.ndarray:
    """Leads that are too low at ``level`` in ``rate`` of groups, and at no higher level."""
    found = np.zeros((len(ei.SETTINGS), 200, len(ei.SIZES), 3))
    found[:, : round(200 * rate)] = ev.drop(level) + 0.01
    return found


def test_the_level_is_the_first_that_is_right_often_enough() -> None:
    assert ei.level_kept(made(0.035)) == 0.95
    assert ei.level_kept(made(0.04)) == 0.975
    assert ei.level_kept(made(0.04, 0.975)) == 0.99
    assert ei.level_kept(made(0.04, 0.99)) == 0.995
    assert ei.level_kept(made(0.04, 0.995)) is None


def test_each_score_has_to_pass_by_itself() -> None:
    found = made(0.0)
    found[:, :9, :, 2] = ev.drop(0.95) + 0.01  # 4.5% for one of the three, 1.5% over all
    assert ei.level_kept(found) == 0.975


def test_groups_without_an_effect_do_not_count() -> None:
    """Their upper ends are kept in the same place, and would flatter the rate."""
    found = made(0.04)
    found[:, :, 0] = 0
    assert ei.level_kept(found) == 0.975
    found[:, :, 0] = 99
    assert ei.too_low(found, 0.95).max() == pytest.approx(0.04)


def test_the_worst_setting_is_named() -> None:
    found = made(0.0)
    found[7, :30, 2, 1] = 9.0
    worst = ei.report(found, CALENDAR, AT_ONE)
    assert worst["level"] == 0.95
    level = worst["levels"]["0.95"]  # type: ignore[index]
    assert level["worst single setting"] == {
        "rate": 0.15,
        "setting": ei.name_of(ei.SETTINGS[7]),
        "size": 0.25,
        "measure": "leakage",
    }
    json.dumps(worst)


def test_the_settings_are_those_written_down() -> None:
    assert len(ei.SETTINGS) == 48
    assert ei.SIZES == (0, 0.05, 0.25, 1)
    assert len({ei.name_of(s) for s in ei.SETTINGS}) == 48
    assert root(ei.BATCH) not in {root(b) for b in (to.BATCH, to.FINER, to.ODDS)}


def test_games_are_spread_evenly() -> None:
    assert ei.evenly((10, 1, 3)) == (5, 5, 4)
    assert ei.evenly((4, 4)) == (4, 4)
    assert sum(ei.evenly(OTHERS)) == sum(OTHERS)


def test_a_lead_says_whether_the_upper_end_is_too_low(monkeypatch: pytest.MonkeyPatch) -> None:
    """A group's leads against the upper ends worked out directly from the same scores."""
    seen: list[ev.Profile] = []

    class Kept(ev.Profile):
        def __init__(self, t, evening) -> None:
            super().__init__(t, evening)
            seen.append(self)

    monkeypatch.setattr(ei, "Profile", Kept)
    agreed = 0
    for k in range(2):
        seen.clear()
        setting = ei.SETTINGS[13]
        found = ei.replicate(setting, 2, k, OTHERS, AT_ONE[0])
        for (i, m), profile in zip(np.ndindex(found.shape), seen, strict=True):
            if i == 0:
                assert found[i, m] == profile.upper()
                continue
            truth = to.share_of(ei.SIZES[i], AT_ONE[0])[m]
            for level in ei.LEVELS:
                below = profile.upper(level) < truth
                assert below == (found[i, m] > ev.drop(level))
                agreed += below
    assert agreed < 40


def test_each_setting_is_played_as_it_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    """The evenings, who comes, and the share each score is held against."""
    asked: list[float] = []
    plays: list[tuple[Calendar, object]] = []

    class Quick:
        def __init__(self, t: object, evening: object) -> None:
            pass

        def lead(self, share: float) -> float:
            asked.append(share)
            return 0.0

        def upper(self) -> float:
            return 0.0

    def play(settings, base, k, calendar, turnout):
        plays.append((calendar, turnout))
        return real(settings, base, k, calendar, turnout)

    real = ni.play
    monkeypatch.setattr(ei, "Profile", Quick)
    monkeypatch.setattr(ei, "play", play)
    for setting in ei.SETTINGS[:4]:
        asked.clear()
        ei.replicate(setting, 2, 0, OTHERS, AT_ONE[0])
        truths = [to.share_of(size, AT_ONE[0]) for size in (0.05, 0.25, 1.0)]
        assert asked == pytest.approx(np.concatenate(truths).tolist())
    games = [calendar.others for calendar, _ in plays]
    assert games == [OTHERS, OTHERS, ei.evenly(OTHERS), ei.evenly(OTHERS)]
    assert [turnout.uneven for _, turnout in plays] == [0, 1, 0, 1]  # type: ignore[attr-defined]


def test_a_run_goes_on_and_refuses_other_evenings_and_shares(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ei, "GROUPS", 2)
    monkeypatch.setattr(ei, "CHUNK", 1)
    monkeypatch.setattr(ei, "SETTINGS", ei.SETTINGS[:2])
    mark = ei.made_by(CALENDAR, AT_ONE)
    for setting in range(2):
        for start in range(2):
            ei.run_chunk(setting, start, 1, CALENDAR, AT_ONE, tmp_path, mark)
    assert ei.run(tmp_path, CALENDAR, AT_ONE, 1) == 0
    assert ei.load(tmp_path, CALENDAR, AT_ONE).shape == (2, 2, 4, 3)
    with pytest.raises(RuntimeError, match="other evenings"):
        ei.run(tmp_path, Calendar((5, 6), OTHERS[::-1], 1), AT_ONE, 1)
    with pytest.raises(RuntimeError, match="other evenings"):
        ei.run(tmp_path, CALENDAR, AT_ONE * 1.1, 1)


def test_the_shares_are_worked_out_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []

    def fake(workers: object, progress: object) -> tuple[np.ndarray, np.ndarray]:
        calls.append(1)
        return AT_ONE, AT_ONE / 10

    monkeypatch.setattr(to, "odds", fake)
    first = to.saved_odds(tmp_path)
    second = to.saved_odds(tmp_path)
    assert len(calls) == 1
    np.testing.assert_array_equal(first[0], second[0])
    monkeypatch.setattr(to, "fingerprint", lambda module: "other code")
    to.saved_odds(tmp_path)
    assert len(calls) == 2
