"""The model's standard error in the whole procedure, and where it may support a conclusion
(D183, D186; docs/confirmatory.md, 10)."""

import itertools
from collections.abc import Hashable

import numpy as np
import pytest

from fish_research.confirmatory import procedure, shared
from fish_research.confirmatory.family import FAMILY, H2aChecks, Hypothesis
from fish_research.confirmatory.influence import KINDS
from fish_research.confirmatory.observations import Observations, ObservationsError
from fish_research.confirmatory.procedure import Seating, analyse, from_ss1, two_way_test
from fish_research.ss1.corpus import TestSet, generate
from fish_research.ss1.settings import Influence, TestSetName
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


type Most = dict[Hypothesis, dict[Influence, float]]


def influence(
    h1a: float = 0.5, h2a: float = 0.5, h2c: float = 0.5, kind: Influence = "opponents"
) -> Most:
    """Every kind at the end of its range, but ``kind`` at what is given."""
    most: dict[Hypothesis, float] = {"H1a": h1a, "H2a": h2a, "H2c": h2c}
    return {h: {**procedure.PROVEN, kind: x} for h, x in most.items()}


@pytest.fixture(scope="module")
def groups() -> list[TestSet]:
    base = root("tables-try")
    return [
        generate(wy.base_settings_of(DESIGN), base, k, ZERO).test_set("cohort") for k in range(4)
    ]


def test_it_is_the_test_that_was_validated(groups: list[TestSet]) -> None:
    """The procedure's p, standard error and degrees of freedom are those of the batches."""
    for k, test in enumerate(groups):
        want = wy.replicate(DESIGN, root("tables-try"), k, ("registered", "model"))
        seating = Seating(rosters(test), influence())
        report = analyse(family(test), seed=1, h2a_checks=None, seating=seating, resamples=50)
        assert report.way == "model"
        for m, h in enumerate(FAMILY):
            got = report.decisions[h].result
            assert got.p == pytest.approx(want.p[0, 1, m], rel=1e-7)
            assert got.se == pytest.approx(want.se[0, 1, m], rel=1e-7)
            assert got.df == pytest.approx(want.df[0, 1, m], rel=1e-7)
            assert got.fallback == bool(want.fallback[0, 1, m])
            assert got.estimate == two_way_test(family(test)[h], h).estimate


def test_the_page_s_formulas_written_out(groups: list[TestSet]) -> None:
    """docs/confirmatory.md, 10, as whole matrices, from the page alone."""
    found = []
    weak = wy.base_settings_of((29, 1.5, 0.02))  # where the model often gives no variance
    more = [generate(weak, root("tables-try"), k, ZERO).test_set("cohort") for k in range(6)]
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
        registered = two_way_test(obs, h)
        got = shared.model_test(obs, seats, h, registered)
        found.append(got.fallback)
        if v > 0:
            assert not got.fallback
            assert (got.se, got.df) == (pytest.approx(np.sqrt(v)), pytest.approx(df))
        else:
            assert got.fallback
            assert (got.se, got.p) == (registered.se, registered.p)
    assert {True, False} == set(found)  # both happen


def test_the_order_and_names_of_games_and_people_do_not_matter(groups: list[TestSet]) -> None:
    obs, seats = family(groups[0])["H1a"], rosters(groups[0])
    registered = two_way_test(obs, "H1a")
    want = shared.model_test(obs, seats, "H1a", registered)
    order = np.random.default_rng(3).permutation(len(obs.y))
    game = [f"g{obs.game_ids[i]}" for i in obs.game[order]]
    player = [f"p{obs.player_ids[i]}" for i in obs.player[order]]
    level = [
        (f"g{obs.game_ids[g]}", y, d)
        for g, y, d in zip(obs.game_level_game, obs.game_y, obs.game_d, strict=True)
    ]
    moved = Observations.of(obs.y[order].tolist(), obs.d[order].tolist(), game, player, level[::-1])
    named: Seats = {f"g{g}": [f"p{p}" for p in reversed(row)] for g, row in seats.items()}
    got = shared.model_test(moved, named, "H1a", registered)
    assert (got.se, got.df) == (pytest.approx(want.se), pytest.approx(want.df))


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


def test_outside_its_range_a_test_confirms_nothing(groups: list[TestSet], monkeypatch) -> None:
    monkeypatch.setattr(procedure, "PEOPLE", 20)  # one of this group never got a score
    obs, seats = strong(groups[0]), rosters(groups[0])

    def run(most: Most, checks: H2aChecks | None = None) -> procedure.Report:
        return analyse(obs, seed=1, h2a_checks=checks, seating=Seating(seats, most), se150=0.004,
                       resamples=50)  # fmt: skip

    inside = run(influence())
    assert [d.verdict for d in inside.decisions.values()] == ["supported"] * 3
    assert all(d.outside is None for d in inside.decisions.values())
    for most in (0.51, float("nan"), float("inf")):
        report = run(influence(h2c=most))
        beyond = report.decisions["H2c"]
        assert (beyond.verdict, beyond.holm) == ("not confirmed", 1.0)
        assert beyond.outside is not None
        assert "up to 0.5" in beyond.outside
        assert beyond.result.p == inside.decisions["H2c"].result.p  # still reported
        assert report.decisions["H1a"].verdict == "supported"
        # Its place in Holm's correction stays: the others are judged as three, not as two.
        first: list[Hypothesis] = ["H1a", "H2a"]
        low = min(report.decisions[h].result.p for h in first)
        assert min(report.decisions[h].holm for h in first) == pytest.approx(3 * low)
    failed = H2aChecks({"random": 0.02}, {"fuller sets": 0.06}, size_holds=True)
    assert run(influence(h2a=0.9), failed).decisions["H2a"].verdict == "not interpretable"


def test_no_equivalence_outside_the_range(groups: list[TestSet], monkeypatch) -> None:
    monkeypatch.setattr(procedure, "PEOPLE", 20)
    obs, seats = family(groups[0]), rosters(groups[0])
    for most, shown in ((0.5, True), (0.6, False)):
        report = analyse(obs, seed=1, h2a_checks=None, seating=Seating(seats, influence(h1a=most)),
                         se150=10.0, resamples=50)  # fmt: skip
        assert report.cohort_equivalence is not None
        assert report.cohort_equivalence.shown is shown
    assert "not confirmed" in report.cohort_equivalence.reason


def test_too_few_people_confirm_nothing(groups: list[TestSet], monkeypatch) -> None:
    obs, seats = strong(groups[0]), rosters(groups[0])
    people = len(set(groups[0].obs_player.tolist()))
    for least, verdict in ((people, "supported"), (people + 1, "not confirmed")):
        monkeypatch.setattr(procedure, "PEOPLE", least)
        report = analyse(obs, seed=1, h2a_checks=None, seating=Seating(seats, influence()),
                         resamples=50)  # fmt: skip
        assert {d.verdict for d in report.decisions.values()} == {verdict}


def test_the_limits_are_those_that_were_decided() -> None:
    assert {**dict.fromkeys(KINDS, 0.5), "pairs": 3.0} == procedure.PROVEN
    assert procedure.PEOPLE == 29
    with pytest.raises(ValueError, match="each of"):
        Seating({}, {"H1a": dict(procedure.PROVEN)}).outside({})
    with pytest.raises(ValueError, match="every kind"):
        Seating({}, {h: {"table": 0.1} for h in FAMILY}).outside({})


def test_each_kind_has_a_range_of_its_own(monkeypatch) -> None:
    monkeypatch.setattr(procedure, "PEOPLE", 0)
    monkeypatch.setitem(procedure.PROVEN, "pairs", 2.0)
    for kind, end in procedure.PROVEN.items():
        assert Seating({}, influence(end, end, end, kind)).outside({}) == {}
        found = Seating({}, influence(h2a=end + 0.01, kind=kind)).outside({})
        assert set(found) == {"H2a"}
        assert found["H2a"].startswith(f"influence: {kind} may be")


def test_a_test_that_cannot_be_done_stays_so(groups: list[TestSet]) -> None:
    obs = family(groups[0])
    obs["H2c"] = Observations.of([1.0, 2.0], [1.0, 1.0], ["one", "one"], [0, 1])  # one game
    seats = rosters(groups[0])
    seats["one"] = [0, 1, 2, 3, 4, 5]
    report = analyse(obs, seed=1, h2a_checks=None, seating=Seating(seats, influence(h2c=2.0)),
                     resamples=50)  # fmt: skip
    assert report.decisions["H2c"].verdict == "not testable"
