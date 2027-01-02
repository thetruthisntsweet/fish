"""The main tests in the whole procedure: both repairs have to agree (D189, D190;
docs/confirmatory.md, 10)."""

import itertools
from collections.abc import Hashable

import numpy as np
import pytest
from scipy import stats

from fish_research.confirmatory import procedure, shared
from fish_research.confirmatory.agreed import REPAIRS, agreed_test
from fish_research.confirmatory.family import FAMILY, H2aChecks, Hypothesis
from fish_research.confirmatory.observations import Observations, ObservationsError
from fish_research.confirmatory.procedure import Seating, analyse, from_ss1, two_way_test
from fish_research.ss1.corpus import TestSet, generate
from fish_research.ss1.settings import TestSetName
from fish_research.ss1x import agreement as ag
from fish_research.ss1x import ways as wy
from fish_research.ss1x.grid import root

ZERO: dict[TestSetName, tuple[float, float]] = {"cohort": (0.0, 0.0), "thousand": (0.0, 0.0)}
DESIGN = (29, 1.0, 0.1)
type Seats = dict[Hashable, list[Hashable]]


def family(test: TestSet) -> dict[Hypothesis, Observations]:
    return {"H1a": from_ss1(test, "rq1"), "H2a": from_ss1(test, "rq2"),
            "H2c": from_ss1(test, "h2c")}  # fmt: skip


def rosters(test: TestSet) -> Seats:
    found: Seats = {}
    for game, player in zip(test.obs_game.tolist(), test.obs_player.tolist(), strict=True):
        found.setdefault(game, []).append(player)
    return found


@pytest.fixture(scope="module")
def groups() -> list[TestSet]:
    base = root("tables-try")
    return [
        generate(wy.base_settings_of(DESIGN), base, k, ZERO).test_set("cohort") for k in range(4)
    ]


def test_it_is_the_test_that_was_validated(groups: list[TestSet]) -> None:
    """The procedure's p-values and intervals are those that the batch judged (D190)."""
    for k, test in enumerate(groups):
        want = ag.replicate(DESIGN, root("tables-try"), k, ag.CASES[:1]).values[0]
        p, (upper, lower) = ag.p_values(want), ag.tails(want)
        seating = Seating(rosters(test))
        report = analyse(
            family(test), seed=1, h2a_checks=None, seating=seating, evenings=None, resamples=50
        )
        for m, h in enumerate(FAMILY):
            got = report.decisions[h].result
            assert got.p == pytest.approx(p[m], rel=1e-7)
            assert got.estimate == pytest.approx(want[m, 0], rel=1e-9)
            inside = got.interval95[0] <= 0 <= got.interval95[1]
            assert inside == (2 * min(upper[m], lower[m]) > 0.05)
            assert report.repairs[h].upper() == pytest.approx(upper[m], rel=1e-7)
            assert repr(report.two_way[h]) == repr(two_way_test(family(test)[h], h))
            if h != "H2c":
                assert got.lower == got.interval90[0]
            there = [x for x in (want[m, 1:3], want[m, 3:5]) if np.isfinite(x).all()]
            for level, found in ((0.95, got.interval95), (0.90, got.interval90)):
                reach = max(stats.t.ppf((1 + level) / 2, df) * se for se, df in there)
                assert found == pytest.approx((got.estimate - reach, got.estimate + reach))
        alone = analyse(
            family(test), seed=1, h2a_checks=None, seating=None, evenings=None, resamples=50
        )
        assert alone.repairs == {}
        assert alone.decisions["H1a"].result == alone.two_way["H1a"] == report.two_way["H1a"]


def test_the_page_s_formulas_written_out(groups: list[TestSet]) -> None:
    """docs/confirmatory.md, 10, as whole matrices, from the page alone."""
    found = []
    weak = wy.base_settings_of((29, 1.5, 0.02))  # where the model often gives no variance
    more = [generate(weak, root("tables-try"), k, ZERO).test_set("cohort") for k in range(3)]
    for h, test in itertools.product(FAMILY, groups + more):
        obs, seats = family(test)[h], rosters(test)
        y, d = np.append(obs.y, obs.game_y), np.append(obs.d, obs.game_d)
        game = [obs.game_ids[i] for i in (*obs.game, *obs.game_level_game)]
        actor = [*(obs.player_ids[i] for i in obs.player), *[None] * len(obs.game_y)]
        people = sorted({p for row in seats.values() for p in row}, key=str)
        a = np.array([[x * (p == who) for p in people] for x, who in zip(d, actor, strict=True)])
        b = np.array([
            [x / 5 * (who is not None and p != who and p in seats[g]) for p in people]
            for x, g, who in zip(d, game, actor, strict=True)
        ])  # fmt: skip
        same = np.array([[g == other for other in game] for g in game])
        k = [a @ a.T, a @ b.T + b @ a.T, b @ b.T, np.outer(d, d) * same, np.diag(np.abs(d))]
        total = d.sum()
        e = y - y.sum() / total * d
        m = np.eye(len(d)) - np.outer(d, np.ones(len(d))) / total
        moved = [m @ x @ m.T for x in k]
        t = np.array([[(x * z).sum() for z in moved] for x in k])
        size = np.linalg.solve(t, np.array([e @ x @ e for x in k]))
        adds = np.array([x.sum() for x in k])
        v = adds @ size / total**2
        values, vectors = np.linalg.eigh([[size[0], size[1]], [size[1], size[2]]])
        pair = vectors @ np.diag(np.maximum(values, 0)) @ vectors.T
        kept = [pair[0, 0], pair[0, 1], pair[1, 1], max(size[3], 0), max(size[4], 0)]
        w = np.sum([s * x for s, x in zip(kept, moved, strict=True)], axis=0)
        q = np.sum([s * x for s, x in zip(np.linalg.solve(t.T, adds), k, strict=True)], axis=0)
        df = np.trace(q @ w) ** 2 / np.trace(q @ w @ q @ w)
        # Leaving one person out, and one game: what each does to the estimate is linear in e.
        sat = [[g for g, row in seats.items() if p in row] for p in people]
        drops = [(np.array([g in games for g in game]), 1.0) for games in sat]
        drops += [(np.array([g == one for g in game]), -5.0) for one in seats]
        out = np.zeros_like(w)
        usable = True
        for rows, sign in drops:
            rest = total - d[rows].sum()
            usable &= abs(rest) > 1e-9 * abs(total)
            out += sign * np.outer(rows, rows) / rest**2 if usable else 0
        found_by_hand = {
            "model": (v, df),
            "leave-out": (e @ out @ e, np.trace(out @ w) ** 2 / np.trace(out @ w @ out @ w)),
        }
        table = shared.tables(obs, seats)
        for way, repair in shared.Layout(table).repairs(table, REPAIRS).items():
            variance, freedom = found_by_hand[way]
            there = variance > 0 and (way == "model" or usable)
            found.append((way, there))
            assert (repair is not None) == there
            if repair is not None:
                assert repair.se == pytest.approx(np.sqrt(variance))
                assert repair.df == pytest.approx(freedom)
    assert {("model", True), ("model", False), ("leave-out", True)} <= set(found)


def test_the_order_and_names_of_games_and_people_do_not_matter(groups: list[TestSet]) -> None:
    obs, seats = family(groups[0])["H1a"], rosters(groups[0])
    registered = two_way_test(obs, "H1a")
    want, _ = agreed_test(obs, seats, "H1a", registered)
    order = np.random.default_rng(3).permutation(len(obs.y))
    game = [f"g{obs.game_ids[i]}" for i in obs.game[order]]
    player = [f"p{obs.player_ids[i]}" for i in obs.player[order]]
    level = [
        (f"g{obs.game_ids[g]}", y, d)
        for g, y, d in zip(obs.game_level_game, obs.game_y, obs.game_d, strict=True)
    ]
    moved = Observations.of(obs.y[order].tolist(), obs.d[order].tolist(), game, player, level[::-1])
    named: Seats = {f"g{g}": [f"p{p}" for p in reversed(row)] for g, row in seats.items()}
    got, _ = agreed_test(moved, named, "H1a", registered)
    assert got.p == pytest.approx(want.p)
    assert got.interval95 == pytest.approx(want.interval95)


def test_someone_without_a_score_still_sat_there(groups: list[TestSet]) -> None:
    obs, seats = family(groups[0])["H2a"], rosters(groups[0])
    y, d = obs.y.copy(), obs.d.copy()
    y[0] = d[0] = 0.0
    games = [obs.game_ids[i] for i in obs.game]
    people = [obs.player_ids[i] for i in obs.player]
    fewer = Observations.of(y.tolist(), d.tolist(), games, people)
    assert len(fewer.y) == len(obs.y) - 1
    t = shared.tables(fewer, seats)
    assert t.roster.shape == (obs.games, 6)
    assert (t.d == 0).sum() == 1
    assert t.d.sum() == pytest.approx(d.sum())


def test_a_bad_roster_is_a_fault(groups: list[TestSet]) -> None:
    obs, seats = family(groups[0])["H2a"], rosters(groups[0])
    first = obs.game_ids[0]
    row = seats[first]
    for bad in ([], row[:5], [*row[:5], row[0]], [*row, 999]):
        with pytest.raises(ObservationsError, match="roster of 6"):
            shared.tables(obs, {**seats, first: bad})
    with pytest.raises(ObservationsError, match="roster of 6"):
        shared.tables(obs, {g: r for g, r in seats.items() if g != first})
    with pytest.raises(ObservationsError, match="seat of its own"):
        shared.tables(obs, {**seats, first: [*row[:5], 999]})
    twice = Observations.of([1.0, 1.0], [1.0, 1.0], [0, 0], [1, 1])
    with pytest.raises(ObservationsError, match="seat of its own"):
        shared.tables(twice, {0: [1, 2, 3, 4, 5, 6]})


def strong(test: TestSet) -> dict[Hypothesis, Observations]:
    """The same scores with an effect far beyond doubt added to each."""
    found: dict[Hypothesis, Observations] = {}
    for h, obs in family(test).items():
        by = 50 * two_way_test(obs, h).se
        games = [obs.game_ids[i] for i in obs.game]
        people = [obs.player_ids[i] for i in obs.player]
        level = [
            (obs.game_ids[g], float(y + by * d), float(d))
            for g, y, d in zip(obs.game_level_game, obs.game_y, obs.game_d, strict=True)
        ]
        y = (obs.y + by * obs.d).tolist()
        found[h] = Observations.of(y, obs.d.tolist(), games, people, level)
    return found


def test_it_confirms_an_effect_beyond_doubt(groups: list[TestSet], monkeypatch) -> None:
    monkeypatch.setattr(procedure, "PEOPLE", 20)  # one of this group never got a score
    obs, seating = strong(groups[0]), Seating(rosters(groups[0]))
    report = analyse(obs, seed=1, h2a_checks=None, seating=seating, evenings=None, resamples=50)
    assert [d.verdict for d in report.decisions.values()] == ["supported"] * 3
    assert all(d.outside is None for d in report.decisions.values())


def test_too_few_people_confirm_nothing(groups: list[TestSet], monkeypatch) -> None:
    obs, seating = strong(groups[0]), Seating(rosters(groups[0]))
    people = len(set(groups[0].obs_player.tolist()))
    for least, verdict in ((people, "supported"), (people + 1, "not confirmed")):
        monkeypatch.setattr(procedure, "PEOPLE", least)
        report = analyse(
            obs, seed=1, h2a_checks=None, seating=seating, evenings=None, se150=1e9, resamples=50
        )
        assert {d.verdict for d in report.decisions.values()} == {verdict}
        assert report.cohort_equivalence is not None
        assert report.cohort_equivalence.shown == (verdict == "supported")
    assert {d.holm for d in report.decisions.values()} == {1.0}
    assert all(d.result.p < 0.05 for d in report.decisions.values())  # still reported
    assert "not confirmed" in report.cohort_equivalence.reason
    failed = H2aChecks({"random": 0.02}, {"fuller sets": 0.06}, size_holds=True)
    checked = analyse(obs, seed=1, h2a_checks=failed, seating=seating, evenings=None, resamples=50)
    assert checked.decisions["H2a"].verdict == "not interpretable"


def test_play_too_uneven_confirms_nothing(groups: list[TestSet], monkeypatch) -> None:
    monkeypatch.setattr(procedure, "PEOPLE", 20)
    test = groups[0]
    sat = np.bincount(test.obs_player)
    effective = sat.sum() ** 2 / (sat**2).sum()
    for least, allowed in ((effective - 0.01, True), (effective + 0.01, False)):
        monkeypatch.setattr(procedure, "EFFECTIVE", least)
        why = Seating(rosters(test)).outside(family(test))
        assert (why is None) == allowed
    assert why is not None
    assert f"count as {effective:.1f}" in why


def test_without_either_standard_error_nothing_is_confirmed(
    groups: list[TestSet], monkeypatch
) -> None:
    monkeypatch.setattr(procedure, "PEOPLE", 20)
    monkeypatch.setattr(shared.Layout, "repairs", lambda self, t, ways: dict.fromkeys(ways))
    obs = strong(groups[0])
    report = analyse(obs, seed=1, h2a_checks=None, seating=Seating(rosters(groups[0])),
                     evenings=None, se150=1e9, resamples=50)  # fmt: skip
    for decision in report.decisions.values():
        assert (decision.verdict, decision.holm, decision.result.p) == ("not confirmed", 1.0, 1.0)
        assert decision.outside == "neither standard error can be had"
    assert report.two_way["H1a"].p < 0.05  # which does not count
    assert report.cohort_equivalence is not None
    assert not report.cohort_equivalence.shown


def test_the_limits_are_those_that_were_approved() -> None:
    assert (procedure.PEOPLE, procedure.EFFECTIVE) == (29, 13.0)


def test_a_test_that_cannot_be_done_stays_so(groups: list[TestSet]) -> None:
    obs = family(groups[0])
    obs["H2c"] = Observations.of([1.0, 2.0], [1.0, 1.0], ["one", "one"], [0, 1])  # one game
    seats = rosters(groups[0])
    seats["one"] = [0, 1, 2, 3, 4, 5]
    report = analyse(
        obs, seed=1, h2a_checks=None, seating=Seating(seats), evenings=None, resamples=50
    )
    assert report.decisions["H2c"].verdict == "not testable"
