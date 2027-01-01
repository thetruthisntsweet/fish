"""Confirming only if both repairs agree (fish_research.confirmatory.agreed) and its batch
(fish_research.ss1x.agreement; SS1 Shared Tables Plan, "The proposal revised"; D189)."""

import json
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

from fish_research.confirmatory.agreed import Agreed, effective_people
from fish_research.confirmatory.family import ALPHA, FAMILY, holm
from fish_research.confirmatory.shared import Repair
from fish_research.ss1.corpus import COHORT, generate
from fish_research.ss1.model import scales
from fish_research.ss1.settings import TestSetName
from fish_research.ss1x import agreement as ag
from fish_research.ss1x import ways as wy
from fish_research.ss1x.grid import root

ZERO: dict[TestSetName, tuple[float, float]] = {"cohort": (0.0, 0.0), "thousand": (0.0, 0.0)}
DESIGN = (29, 1.0, 0.1)
WIDE, NARROW = Repair(2.0, 3.0), Repair(1.0, 20.0)


# ---------------------------------------------------------------- the test


def test_each_tail_is_the_larger_of_its_two() -> None:
    made = Agreed.of(1.5, (WIDE, NARROW))
    assert made.upper() == pytest.approx(max(stats.t.sf(0.75, 3), stats.t.sf(1.5, 20)))
    assert made.lower() == pytest.approx(max(stats.t.cdf(0.75, 3), stats.t.cdf(1.5, 20)))
    # One tail is not one minus the other, as it is for a single test.
    assert made.lower() > 1 - made.upper() + 0.05
    assert made.p("H1a") == made.p("H2a") == made.upper()
    assert made.p("H2c") == pytest.approx(2 * made.upper())
    assert Agreed.of(-1.5, (WIDE, NARROW)).p("H2c") == pytest.approx(made.p("H2c"))
    assert Agreed.of(0.0, (WIDE, NARROW)).p("H2c") == 1.0


def test_it_rejects_just_when_both_do_and_the_interval_says_the_same() -> None:
    r = np.random.default_rng(0)
    both = 0
    for _ in range(300):
        pair = tuple(Repair(float(r.uniform(0.5, 2)), float(r.uniform(1, 30))) for _ in range(2))
        made = Agreed.of(float(r.normal(0, 4)), pair)
        apart = [2 * stats.t.sf(abs(made.estimate) / x.se, x.df) <= 0.05 for x in pair]
        assert (made.two_sided() <= 0.05) == all(apart)
        low, high = made.interval(0.95)
        assert (low <= 0 <= high) == (not all(apart))
        both += all(apart)
        edge = made.two_sided(high)
        assert edge == pytest.approx(0.05, abs=1e-9)
        assert low == pytest.approx(
            min(made.estimate - stats.t.ppf(0.975, x.df) * x.se for x in pair)
        )
    assert 50 < both < 250


def test_a_repair_without_a_variance_is_left_out() -> None:
    alone = Agreed.of(3.0, (None, NARROW))
    assert alone.upper() == pytest.approx(stats.t.sf(3, 20))
    assert alone.interval(0.9)[1] == pytest.approx(3 + stats.t.ppf(0.95, 20))
    nothing = Agreed.of(100.0, (None, None))
    assert [nothing.p(h) for h in FAMILY] == [1.0, 1.0, 1.0]
    assert nothing.lower() == 1.0
    assert nothing.interval(0.95) == (float("-inf"), float("inf"))


def test_the_effective_number_of_people() -> None:
    assert effective_people([5] * 29) == pytest.approx(29)
    assert effective_people([10, 0, 0]) == pytest.approx(1)
    assert effective_people([3, 1]) == pytest.approx(16 / 10)
    for bad in ([], [0, 0], [-1, 2]):
        with pytest.raises(ValueError, match="games each person"):
            effective_people(bad)


# ---------------------------------------------------------------- the cases


def test_the_cases_are_those_approved() -> None:
    assert len(ag.JUDGED) == 38
    assert len(ag.CASES) == 39
    assert len({case.name for case in ag.CASES}) == 39
    assert ag.CASES[0].name == "none"
    assert ag.CASES[-1].evening
    names = {case.name for case in ag.JUDGED}
    assert {"table 0.1", "opposite 10", "pairs 10", "pairs 3 + table 1", "pairs 3 + teammates 2",
            "opponents 10 + no habit of one's own"} <= names  # fmt: skip
    assert root(ag.BATCH) not in {root(b) for b in wy.BATCHES}


@pytest.fixture(scope="module")
def plain():
    return generate(wy.base_settings_of(DESIGN), 5, 2, ZERO)


@pytest.mark.parametrize("kind", ["table", "teammates", "opposite", "pairs"])
def test_one_kind_is_as_it_was_simulated_before(plain, kind) -> None:
    mine = ag.under(plain, 5, 2, ag.Case(((kind, 2.0),)))
    before = wy.influenced(plain, 5, 2, kind, 2.0)
    for name in ("obs_gain", "obs_leak", "exposure"):
        np.testing.assert_allclose(getattr(mine, name), getattr(before, name), atol=1e-12)
    assert (mine.r_val, mine.r_val_se) == pytest.approx((before.r_val, before.r_val_se))
    same = ag.under(plain, 5, 2, ag.Case())
    np.testing.assert_array_equal(same.obs_gain, plain.obs_gain)


def test_a_player_s_own_habit_taken_away(plain) -> None:
    """What is left of the habits is the others' alone."""
    case = ag.Case((("table", 10.0),), own=False)
    gone, kept = ag.under(plain, 5, 2, case), ag.under(plain, 5, 2, ag.Case(case.influence))
    who = plain.tables.ravel()
    size = plain.counts @ plain.settings.trait_mask
    np.testing.assert_allclose(kept.obs_leak - gone.obs_leak, plain.players.u2[who] * size)
    weighed = (plain.counts * np.abs(plain.settings.gain_weights())) @ plain.settings.trait_mask
    np.testing.assert_allclose(kept.obs_gain - gone.obs_gain, plain.players.u[who] * weighed)


def test_a_mixture_is_the_sum_and_draws_its_parts_apart(plain) -> None:
    mixed = ag.under(plain, 5, 2, ag.Case((("pairs", 3.0), ("table", 1.0))))
    pairs = ag.under(plain, 5, 2, ag.Case((("pairs", 3.0),)))
    table = ag.under(plain, 5, 2, ag.Case((("table", 1.0),)))
    np.testing.assert_allclose(
        mixed.obs_leak - plain.obs_leak,
        (pairs.obs_leak - plain.obs_leak) + (table.obs_leak - plain.obs_leak), atol=1e-12,
    )  # fmt: skip
    # With teammates, the teams come after the pairs' effects in the stream and not before.
    mates = ag.under(plain, 5, 2, ag.Case((("pairs", 3.0), ("teammates", 2.0))))
    alone = ag.under(plain, 5, 2, ag.Case((("teammates", 2.0),)))
    summed = pairs.obs_leak + alone.obs_leak - plain.obs_leak
    assert np.abs(mates.obs_leak - summed).max() > 1e-3


def test_an_evening_is_shared_by_ten_games_of_the_held_out_group(plain) -> None:
    there = ag.under(plain, 5, 2, ag.Case(evening=True))
    each = ((there.obs_leak - plain.obs_leak) / plain.counts.sum(axis=1)).reshape(-1, 6)
    ours = plain.game_split == COHORT
    assert np.abs(each[~ours]).max() < 1e-12
    evenings = each[ours].reshape(-1, 10 * 6)
    assert np.ptp(evenings, axis=1).max() < 1e-9
    assert len(np.unique(evenings[:, 0].round(9))) == 15
    assert evenings[:, 0].std() == pytest.approx(scales(plain.settings).game_rq2, rel=0.6)


# ---------------------------------------------------------------- many at once


def test_a_group_holds_both_repairs_as_they_were() -> None:
    cases = (ag.Case(), ag.Case((("table", 0.5),)))
    mine = ag.replicate(DESIGN, 5, 3, cases)
    before = wy.replicate(DESIGN, 5, 3, ("registered", "leave-out", "model"),
                          (("table", 0.0), ("table", 0.5)))  # fmt: skip
    np.testing.assert_allclose(mine.values[:, :, 0], before.estimate[:, 0], rtol=1e-9)
    np.testing.assert_allclose(mine.registered, before.se[0, 0], rtol=1e-12)
    for way, at in ((1, 1), (2, 3)):
        there = ~before.fallback[:, way].astype(bool)
        assert there.any()
        np.testing.assert_array_equal(np.isfinite(mine.values[:, :, at]), there)
        np.testing.assert_allclose(
            mine.values[:, :, at][there], before.se[:, way][there], rtol=1e-9
        )
        np.testing.assert_allclose(
            mine.values[:, :, at + 1][there], before.df[:, way][there], rtol=1e-9
        )


def made_up(n: int, seed: int = 0) -> np.ndarray:
    r = np.random.default_rng(seed)
    values = np.stack(
        [r.normal(0, 2, (n, 3)), r.uniform(0.5, 2, (n, 3)), r.uniform(1, 20, (n, 3)),
         r.uniform(0.5, 2, (n, 3)), r.uniform(1, 20, (n, 3))], axis=-1,
    )  # fmt: skip
    values[0, 0, 1:3] = np.nan
    values[1, 1, 3:5] = np.nan
    values[2, :, 1:] = np.nan
    return values


def test_many_at_once_are_the_same_as_one_at_a_time() -> None:
    values, effect = made_up(40), np.array([0.5, 1.0, -0.7])
    upper, lower = ag.tails(values, effect)
    p = ag.p_values(values, effect)
    for g, m in np.ndindex(40, 3):
        x = values[g, m]
        pair = [Repair(x[i], x[i + 1]) if np.isfinite(x[i]) else None for i in (1, 3)]
        one = Agreed.of(float(x[0] + effect[m]), pair)
        assert (upper[g, m], lower[g, m]) == pytest.approx((one.upper(), one.lower()))
        assert p[g, m] == pytest.approx(one.p(FAMILY[m]))
    assert (p[2] == 1).all()


def test_holm_for_many_at_once() -> None:
    p = np.random.default_rng(1).random((300, 3)) * 0.08
    p[0] = [0.02, 0.02, 0.02]
    for row, found in zip(p, ag.supported(p), strict=True):
        want = holm(dict(zip(FAMILY, row.tolist(), strict=True)))
        assert found.tolist() == [want[h] <= ALPHA for h in FAMILY]


def exact(p: np.ndarray) -> np.ndarray:
    """Values whose two repairs agree and give these p (two-sided ones for H2c)."""
    z = stats.t.isf(p, 50)
    z[:, 2] = stats.t.isf(p[:, 2] / 2, 50)
    values = np.ones((len(p), 3, 5))
    values[..., 0], values[..., 2], values[..., 4] = z, 50, 50
    return values


def test_the_checks_by_hand() -> None:
    p = np.array([[0.04, 0.5, 0.5], [0.01, 0.5, 0.5], [0.97, 0.03, 0.5], [0.5, 0.5, 0.02]])
    found = ag.checks(exact(p), planned=np.zeros(3))
    assert found["error H1a"] == 0.5
    assert found["error H2a"] == found["error H2c"] == 0.25
    assert found["lower tail H1a"] == 0.25
    assert found["any false claim, null H1a+H2a+H2c"] == 0.25  # only 0.01 survives Holm of three
    # If the other two are sure to be found, a null is tested at 0.05 by itself.
    assert found["any false claim, null H1a, others large"] == 0.5
    assert found["any false claim, null H2c, others large"] == 0.25
    # One other found leaves two to share it: 0.02 is in and 0.03 is not.
    assert found["any false claim, null H2a+H2c, others large"] == 0.25
    assert found["any false claim, null H1a, others planned"] == 0.25  # no effect at all: as three
    assert len(found) == 4 + 1 + 12
    covered = ag.coverages(exact(p))
    assert covered == {"coverage H1a": 0.75, "coverage H2a": 0.75 + 0.25, "coverage H2c": 0.75}


def test_the_lower_tail_is_not_one_minus_the_upper() -> None:
    """The mistake that a reviewer found in the earlier batches' judging, if used here."""
    values = np.array([[[-2.0, 1.0, 1000.0, 1.0, 1.0]] * 3] * 4)
    lower = ag.tails(values)[1][0, 0]
    assert lower == pytest.approx(stats.t.cdf(-2, 1))
    assert lower > 0.05
    wrong = 1 - ag.tails(values)[0][0, 0]
    assert wrong < 0.03
    assert ag.checks(values, np.zeros(3))["lower tail H1a"] == 0


def test_a_small_run_from_end_to_end(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(ag, "DESIGNS", (DESIGN, (45, 1.5, 0.2)))
    monkeypatch.setattr(ag, "GROUPS", 3)
    monkeypatch.setattr(ag, "CHUNK", 2)
    for design in (0, 1):
        ag.run_chunk(design, 0, 2, tmp_path, ag.code())
        ag.run_chunk(design, 2, 1, tmp_path, ag.code())
    assert ag.run(tmp_path, workers=1) == 0
    data = ag.load(tmp_path, 1)
    assert data["values"].shape == (3, 39, 3, 5)
    found = ag.report(tmp_path, 1.0)
    assert found["passes"] == (found["lowest coverage"] >= 0.93)  # type: ignore[operator]
    assert ag.report(tmp_path, -0.1)["passes"] is False
    assert json.loads(json.dumps(found))["groups"] == 3
    with pytest.raises(RuntimeError, match="changed while"):
        ag.run_chunk(0, 0, 1, tmp_path, "another")
    np.savez(ag.part_path(tmp_path, 0, 2), code=np.array("another"))
    for use in (lambda: ag.run(tmp_path, workers=1), lambda: ag.load(tmp_path, 0)):
        with pytest.raises(RuntimeError, match="other code"):
            use()


def test_the_evening_is_reported_and_not_judged(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(ag, "DESIGNS", (DESIGN,))
    good = exact(np.random.default_rng(3).random((4000, 3)))
    good[:, 2, 0] *= np.random.default_rng(4).choice([-1, 1], 4000)  # either side for H2c
    bad = exact(np.random.default_rng(3).random((4000, 3)) ** 3)

    def batch(which: int) -> dict[str, np.ndarray]:
        values = np.repeat(good[:, None], 39, axis=1)
        values[:, which] = bad
        return {"values": values, "registered": np.ones((4000, 3)), "people": np.ones((4000, 2))}

    for which, passes in ((38, True), (37, False)):
        monkeypatch.setattr(ag, "load", lambda out, d, w=which: batch(w))
        found = ag.report(tmp_path, 0.0625)
        assert found["passes"] is passes
        assert ag.report(tmp_path, 1.0)["passes"] is passes  # coverage alone is enough to fail
    chances = found["confirmed without influence (H1a, H2a, H2c, any, all three)"]
    assert isinstance(chances, list)
    assert 0.5 < chances[0] < 0.9
    needed = found["effect found in 80%, in registered standard errors"]
    assert needed == pytest.approx([2.53, 2.53, 2.85], abs=0.12)
