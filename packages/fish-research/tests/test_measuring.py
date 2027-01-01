"""The simulation of the measurement of influence (fish_research.ss1x.measuring)."""

from pathlib import Path

import numpy as np
import pytest

from fish_research.confirmatory.influence import lead
from fish_research.ss1.corpus import TRAIN, generate
from fish_research.ss1.model import others
from fish_research.ss1.settings import Influence, TestSetName
from fish_research.ss1x import measuring as me
from fish_research.ss1x.ways import influenced

ZERO: dict[TestSetName, tuple[float, float]] = {"cohort": (0.0, 0.0), "thousand": (0.0, 0.0)}
SETTING = (1.0, 0.1, 350)


def test_the_settings_have_the_people_and_games_they_say() -> None:
    assert len(me.SETTINGS) == 16
    for setting in me.SETTINGS:
        corpus = generate(me.settings_of(setting), 3, 0, ZERO)
        assert (~corpus.players.cohort).sum() == me.PEOPLE
        assert (corpus.game_split == TRAIN).sum() == setting[2]
        assert not corpus.players.cohort[corpus.tables[corpus.game_split == TRAIN]].any()


@pytest.mark.parametrize("kind", ["table", "teammates", "opponents", "opposite"])
def test_the_teams_are_those_that_the_influence_came_by(kind: Influence) -> None:
    """What the influence added to leakage is the others' habits by these teams, and not by other
    teams, in the training games alone."""
    plain = generate(me.settings_of(SETTING), 3, 1, ZERO)
    corpus = influenced(plain, 3, 1, kind, 0.5)
    (before, _), (after, teams) = (
        me.training(c, me.teams_of(plain, 3, 1, kind)) for c in (plain, corpus)
    )
    added = after["leakage"].y - before["leakage"].y
    chosen = plain.game_split == TRAIN
    tables = plain.tables[chosen]
    size = (plain.counts @ plain.settings.trait_mask).reshape(-1, 6)[chosen]
    want = 0.5 * others(kind, plain.players.u2, tables, teams, None) * size
    np.testing.assert_allclose(added, want, atol=1e-9)
    if kind != "table":
        wrong = 0.5 * others(kind, plain.players.u2, tables, teams[::-1], None) * size
        assert np.abs(added - wrong).max() > 1e-3
    np.testing.assert_allclose(added, after["difference"].y - before["difference"].y, atol=1e-9)
    assert after["gain"].y.shape == (350, 7)
    assert after["gain"].d.sum() == pytest.approx(plain.game_cards[chosen].sum())


def test_a_group_is_the_leads_at_the_ends_of_the_ranges() -> None:
    fits: tuple[me.Fit, ...] = ((*me.NOTHING, "table"), ("teammates", 0.5, "teammates"))
    found = me.replicate(SETTING, 3, 2, fits)
    plain = generate(me.settings_of(SETTING), 3, 2, ZERO)
    corpus = influenced(plain, 3, 2, "teammates", 0.5)
    scores, teams = me.training(corpus, me.teams_of(plain, 3, 2, "teammates"))
    assert found.shape == (2, 3)
    assert found[1, 1] == pytest.approx(lead(scores["leakage"], teams, "teammates", 0.5))


def leads(four: float, pairs: float) -> tuple[np.ndarray, np.ndarray]:
    """Every lead the same: 16 settings, 200 and 40 groups."""
    return (
        np.full((16, 200, len(me.PARTS["four"]), 3), four),
        np.full((16, 40, len(me.PARTS["pairs"]), 3), pairs),
    )


def test_the_level_follows_the_rule() -> None:
    four, pairs = leads(0.0, 0.0)
    assert me.level_kept(four, pairs) == 0.95
    at = me.PARTS["four"].index(("opponents", 0.5, "opponents"))
    wrong = 2.2  # above the drop of 95% (1.92) and below that of 97.5% (2.51)
    four[:, :7, at, 1] = wrong  # 7 of 200: 3.5%
    assert me.level_kept(four, pairs) == 0.95
    four[0, :8, at, 1] = wrong
    assert me.level_kept(four, pairs) == 0.975
    assert me.too_low(four, pairs, 0.95)["opponents"][1] > 0.035
    other = me.PARTS["four"].index((*me.NOTHING, "opponents"))
    four[:, :, other] = 9.0  # passing without influence is no error
    assert me.level_kept(four, pairs) == 0.975
    pairs[:, :, 1, 0] = 9.0
    assert me.level_kept(four, pairs) is None


def test_passing_needs_every_kind_and_both_of_rq2_s_measures() -> None:
    four, pairs = leads(5.0, 5.0)
    assert me.passed_by_all(four, pairs, 0.95).all()
    assert me.passed(four, 0.95, me.QUARTER).all()
    four[0, 0, 2, 0] = 1.0  # opponents, no influence, RQ1
    four[0, 1, 3, 2] = 1.0  # opposite, no influence, one of RQ2's measures
    pairs[0, 2, 0, 1] = 1.0  # pairs, no influence, the other
    found = me.passed_by_all(four, pairs, 0.95)
    assert found.shape == (16, 40, 2)
    assert found[0, :4].tolist() == [[False, True], [True, False], [True, False], [True, True]]
    assert me.passed(four, 0.95, me.NOTHING)[0, 2].all()  # without pairs
    assert me.passed(four, 0.95, me.QUARTER).all()


def test_a_small_run_from_end_to_end(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(me, "SETTINGS", ((1.0, 0.1, 60),))
    monkeypatch.setattr(me, "GROUPS", {"four": 2, "pairs": 1})
    monkeypatch.setattr(me, "CHUNK", {"four": 1, "pairs": 1})
    for part, count in me.GROUPS.items():
        for start in range(count):
            me.run_chunk(part, 0, start, 1, tmp_path, me.code())
    assert me.run(tmp_path, workers=1) == 0  # nothing is missing
    found = me.report(tmp_path)
    assert found["groups"] == {"four": 2, "pairs": 1}
    assert found["code"] == me.code()
    with pytest.raises(RuntimeError, match="changed while"):
        me.run_chunk("four", 0, 0, 1, tmp_path, "another")
    path = me.part_path(tmp_path, "four", 0, 1)
    np.savez(path, code=np.array("another"), leads=me.load(tmp_path, "four")[0][1:])
    with pytest.raises(RuntimeError, match="other code"):
        me.report(tmp_path)
