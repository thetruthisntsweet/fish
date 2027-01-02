"""The batch for the whole procedure (fish_research.ss1x.whole)."""

import json
from pathlib import Path

import numpy as np
import pytest

from fish_research.confirmatory.evenings import measure
from fish_research.ss1.corpus import generate
from fish_research.ss1x import tolerated as to
from fish_research.ss1x import whole as wh
from fish_research.ss1x.agreement import checks
from fish_research.ss1x.grid import root
from fish_research.ss1x.measuring import MEASURES, training
from fish_research.ss1x.nights import Calendar, Turnout, moved, play
from fish_research.ss1x.ways import base_settings_of

CALENDAR = Calendar((11, 9, 12, 8), (24, 16) * 8, 3)
RULE = wh.Rule(CALENDAR, (0.2, 0.25, 0.25), 0.95)
AT_ONE = np.array([0.14, 0.19, 0.18])
DESIGN = wh.CORNERS[2]


def test_the_cases_are_those_written_down() -> None:
    assert len(wh.CORNERS) == 8
    assert len(wh.JUDGED) == 33
    assert len(wh.CASES) == 39
    assert len({case.name for case in wh.CASES}) == 39
    assert {case.times for case in wh.JUDGED} == {1, 2}
    assert {case.times for case in wh.BEYOND} == {3, 4}
    assert sum(not case.one_effect for case in wh.JUDGED) == 16
    others = (to.BATCH, to.FINER, to.ODDS, "evenings-interval")
    assert root(wh.BATCH) not in {root(b) for b in others}


def shares(size, at_one: np.ndarray) -> list[float]:
    return [
        float(to.share_of(s, at_one[i : i + 1])[0])
        for i, s in enumerate((size.gain, size.leak + size.position))
    ]


def test_sizes_give_the_shares_meant() -> None:
    gain, leakage = shares(wh.sizes((3.0, 1.0, 1.0), 1.0, RULE, AT_ONE), AT_ONE)
    assert (gain, leakage) == pytest.approx((0.6, 0.25))
    gain, leakage = shares(wh.sizes((1.0, 3.0, 1.0), 2.0, RULE, AT_ONE), AT_ONE)
    assert (gain, leakage) == pytest.approx((0.1, 0.375))  # half the held-out group's share
    mixed = wh.sizes((1.0, 3.0, 1.0), 1.0, RULE, AT_ONE)
    alike = wh.sizes((1.0, 1.0, 1.0), 1.0, RULE, AT_ONE)
    assert mixed.leak == pytest.approx(alike.leak)  # the difference has no more than before
    assert mixed.position > 0
    assert alike.position == 0
    none = wh.sizes((0.0, 0.0, 0.0), 1.0, RULE, AT_ONE)
    assert (none.gain, none.leak, none.position) == (0, 0, 0)
    with pytest.raises(ValueError, match="three times"):
        wh.Rule(CALENDAR, (0.4, 0.1, 0.1), 0.95)


@pytest.fixture(scope="module")
def whole() -> list[wh.Study]:
    return [wh.replicate(DESIGN, 3, k, RULE, AT_ONE, full=True) for k in (1, 3)]


def test_a_study_is_measured_only_if_it_claims_something(whole: list[wh.Study]) -> None:
    for k, study in zip((1, 3), whole, strict=True):
        quick = wh.replicate(DESIGN, 3, k, RULE, AT_ONE)
        np.testing.assert_array_equal(quick.values, study.values)
        claimed = wh.claims(study.values.astype(np.float32))
        np.testing.assert_array_equal(quick.met, np.where(claimed, study.met, -1))
        assert set(study.met) <= {0, 1}


def test_the_condition_is_that_of_the_training_games_as_they_are(whole: list[wh.Study]) -> None:
    """Every case by itself, from the upper ends, with nothing remembered between cases."""
    k, study = 3, whole[1]
    people = DESIGN[0]
    settings = base_settings_of(DESIGN).with_(
        players=to.ODDS_PEOPLE + people, cohort_share=people / (to.ODDS_PEOPLE + people),
        cohort_games=40, other_games=320, thousand_games=1,
    )  # fmt: skip
    played = play(settings, 3, k, CALENDAR, Turnout())
    plain = generate(settings, 3, k, to.ZERO, played.tables)
    assert plain.players.cohort.sum() == people
    seen = set()
    for c in (0, 1, 3, 4, 7, 19, 21, 25, 29, 32):
        case = wh.CASES[c]
        ours = wh.sizes(case.pattern, 1.0, RULE, AT_ONE)
        theirs = wh.sizes(case.pattern, case.times, RULE, AT_ONE)
        corpus = moved(plain, played, 3, k, ours, theirs, one_effect=case.one_effect)
        scores, evening = training(corpus, played.evening)
        met = all(
            measure(scores[m], evening).upper <= RULE.tolerated[i] / 2
            for i, m in enumerate(MEASURES)
        )
        assert study.met[c] == met, case.name
        seen.add(met)
        np.testing.assert_allclose(to.tested(corpus, None)[0], study.values[c])
    assert seen == {True, False}


def made(groups: int = 200) -> tuple[np.ndarray, np.ndarray]:
    """Estimates of 0 that reject nothing, and conditions that were not worked out."""
    values = np.zeros((groups, 3, 5))
    values[..., [1, 3]], values[..., [2, 4]] = 1.0, 20.0
    return values, np.full(groups, -1)


def test_a_claim_counts_only_where_the_condition_is_met() -> None:
    values, met = made()
    values[:20, 1, 0] = 50.0
    met[:20] = 0
    planned = np.zeros(3)
    assert max(checks(wh.through(values, met), planned).values()) == 0
    met[:8] = 1
    assert checks(wh.through(values, met), planned)["error H2a"] == pytest.approx(0.04)
    met[8] = -1
    with pytest.raises(ValueError, match="was not measured"):
        wh.through(values, met)


def test_the_condition_takes_equivalence_away_too() -> None:
    values, met = made()
    values[:20, 0, 0] = -50.0  # H1a's lower tail: the gain is shown to be below the margin
    met[:20] = 0
    planned = np.zeros(3)
    assert checks(wh.through(values, met), planned)["lower tail H1a"] == 0
    assert wh.either(wh.through(values, met), planned) == 0
    met[:20] = 1
    assert checks(wh.through(values, met), planned)["lower tail H1a"] == pytest.approx(0.1)


def test_what_a_study_may_wrongly_claim() -> None:
    values, _ = made(5)
    values[1, 0, 0] = -50.0  # equivalence alone: H1a is one-sided and does not reject
    values[2, 1, 0] = 50.0
    values[3, 2, 0] = -50.0  # H2c is two-sided
    values[4, 1, 0] = -50.0  # H2a is not
    assert wh.claims(values).tolist() == [False, True, True, True, False]


def test_either_mistake_adds_the_two_up() -> None:
    values, met = made()
    values[:8, 0, 0] = -50.0
    values[4:16, 1, 0] = 50.0
    met[:16] = 1
    kept = wh.through(values, met)
    assert wh.either(kept, np.zeros(3)) == pytest.approx(16 / 200)
    values[:, 0, 0] = 0
    assert wh.either(wh.through(values, met), np.zeros(3)) == pytest.approx(12 / 200)


def test_power_is_with_and_without_the_condition(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(wh, "FULL", 100)
    values, met = made()
    values[:60, 1, 0] = 50.0
    met[:100] = 0
    met[:30] = 1
    met[90:100] = 1
    data = {"values": values[:, None], "met": met[:, None], "registered": np.full((200, 3), 1e-6)}
    found = wh.power(data, 0)
    assert found == {
        "condition met": pytest.approx(0.4),
        "any confirmed without the condition": pytest.approx(0.6),
        "any confirmed": pytest.approx(0.3),
    }
    met[5] = -1
    with pytest.raises(ValueError, match="measured in every case"):
        wh.power(data, 0)


def test_a_run_goes_on_and_is_summed_up(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(wh, "GROUPS", 2)
    monkeypatch.setattr(wh, "CHUNK", 1)
    monkeypatch.setattr(wh, "FULL", 1)
    monkeypatch.setattr(wh, "CORNERS", wh.CORNERS[:1])
    at_one = np.tile(AT_ONE, (len(to.CELLS), 1))
    mark = wh.made_by(RULE, at_one)
    for start in range(2):
        wh.run_chunk(0, start, 1, RULE, at_one, tmp_path, mark)
    assert wh.run(tmp_path, RULE, at_one, 1) == 0
    found = wh.report(tmp_path, RULE, at_one, 0.0588)
    json.dumps(found)
    cases = found["cases"]
    assert isinstance(cases, dict)
    assert sum(case["judged"] for case in cases.values()) == 33
    other = wh.Rule(CALENDAR, (0.2, 0.25, 0.25), 0.975)
    with pytest.raises(RuntimeError, match="another rule"):
        wh.run(tmp_path, other, at_one, 1)
