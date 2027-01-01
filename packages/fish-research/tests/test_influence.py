"""How much players affect each other, measured (fish_research.confirmatory.influence)."""

from dataclasses import replace

import numpy as np
import pytest

from fish_research.confirmatory import influence as inf
from fish_research.confirmatory.shared import Tables
from fish_research.ss1.model import draw_pairs, draw_teams, others
from fish_research.ss1.settings import Influence

PLAYERS = 10


def small(extra: int) -> tuple[Tables, np.ndarray]:
    """Nine games of ten players, with an empty seat and a negative denominator."""
    r = np.random.default_rng(1)
    roster = np.array([r.permutation(PLAYERS)[:6] for _ in range(9)])
    d = r.uniform(0.5, 3, (9, 6 + extra))
    d[2, 3], d[4, 1] = 0, -d[4, 1]
    return Tables(r.normal(size=d.shape) * d, d, roster), draw_teams(9, r)


def dense(t: Tables, teams: np.ndarray, kind: Influence, c: float, h: float, g: float) -> float:
    """The restricted likelihood from the whole covariance, with the others as SS1's simulator
    has them (``ss1.model.others``)."""
    games, width = t.d.shape
    v = np.zeros((games * width, games * width))

    def effect(carried: np.ndarray) -> np.ndarray:
        row = np.zeros((games, width))
        row[:, :6] = carried
        return h * np.outer(row, row)

    for p in range(PLAYERS):
        habit = np.eye(PLAYERS)[p]
        add = 0 if kind == "pairs" else c * others(kind, habit, t.roster, teams, None)
        v += effect(habit[t.roster] + add)
    if kind == "pairs":
        for a in range(PLAYERS):
            for b in range(a):
                pair = np.zeros((PLAYERS, PLAYERS))
                pair[a, b] = pair[b, a] = 1
                v += effect(c * others("pairs", np.zeros(PLAYERS), t.roster, teams, pair))
    game = np.repeat(np.arange(games), width)
    d = t.d.ravel()
    v = (v + g * (game[:, None] == game)) * np.outer(d, d) + np.diag(np.abs(d))
    seen = d != 0
    v, d, y = v[np.ix_(seen, seen)], d[seen], t.y.ravel()[seen]
    w = np.linalg.inv(v)
    a = d @ w @ d
    left = y @ w @ y - (d @ w @ y) ** 2 / a
    return -0.5 * ((len(d) - 1) * np.log(left) + np.linalg.slogdet(v)[1] + np.log(a))


@pytest.mark.parametrize("extra", [0, 1])
@pytest.mark.parametrize("kind", inf.KINDS)
def test_the_likelihood_is_that_of_the_whole_covariance(kind: Influence, extra: int) -> None:
    t, teams = small(extra)
    likelihood = inf.Likelihood(t, teams, kind)
    at = [(0.0, 0.0, 0.0), (0.0, 0.3, 0.5), (0.4, 0.3, 0.5), (-0.7, 2.0, 0.0), (2.0, 0.1, 3.0)]
    apart = [likelihood.at(*x) - dense(t, teams, kind, *x) for x in at]
    assert np.ptp(apart) < 1e-10  # a constant that does not matter


def played(
    kind: Influence, c: float, habits: float, *, games: int = 300, seed: int = 0
) -> tuple[Tables, np.ndarray]:
    """Made-up games of 40 people who play unevenly."""
    r = np.random.default_rng(seed)
    often = np.exp(0.5 * r.standard_normal(40))
    roster = np.array([r.choice(40, 6, replace=False, p=often / often.sum()) for _ in range(games)])
    teams = draw_teams(games, r)
    d = r.gamma(8, 1 / 8, (games, 6))
    habit = habits * r.standard_normal(40)
    pairs = draw_pairs(40, np.full(40, habits), r) if kind == "pairs" else None
    level = 0.3 + 0.4 * r.standard_normal((games, 1))
    size = level + habit[roster] + c * others(kind, habit, roster, teams, pairs)
    return Tables(d * size + np.sqrt(d) * r.standard_normal(d.shape), d, roster), teams


@pytest.mark.parametrize(
    ("kind", "c"), [("table", 1.0), ("teammates", 0.6), ("opponents", -0.6), ("opposite", 0.6)]
)
def test_it_finds_an_influence_that_is_there(kind: Influence, c: float) -> None:
    """Strong habits and many games: the estimate is near, and the upper end above the truth."""
    found = [inf.measure(*played(kind, c, 1.0, seed=s), kind) for s in range(3)]
    assert np.mean([m.estimate for m in found]) == pytest.approx(c, abs=0.12)
    assert all(m.estimate < m.upper < m.estimate + 0.6 for m in found)
    assert sum(m.upper > c for m in found) >= 2


def test_it_finds_pairs() -> None:
    found = inf.measure(*played("pairs", 1.5, 1.0, games=120), "pairs")
    assert found.estimate == pytest.approx(1.5, abs=0.5)
    assert 1.5 < found.upper < 3
    none = inf.measure(*played("pairs", 0.0, 1.0, games=120), "pairs")
    assert none.estimate < 0.8
    assert none.upper < 1.5


def test_the_upper_end_is_where_the_likelihood_has_dropped() -> None:
    t, teams = played("teammates", 0.3, 0.5)
    found = inf.measure(t, teams, "teammates")
    profile = inf.Profile(inf.Likelihood(t, teams, "teammates"))
    best = profile(found.estimate)
    assert best - profile(found.upper) == pytest.approx(1.92, abs=0.02)
    assert all(profile(float(c)) <= best + 1e-3 for c in np.linspace(-2, 3, 11))
    assert all(profile(float(c)) < best - 1.92 for c in np.linspace(found.upper + 0.01, 9, 8))


def test_without_habits_nothing_is_ruled_out() -> None:
    found = inf.measure(*played("table", 0.0, 0.0), "table")
    assert found.upper == float("inf")


def test_names_order_and_units_do_not_matter() -> None:
    t, teams = played("opponents", 0.3, 0.6)
    found = inf.measure(t, teams, "opponents")
    r = np.random.default_rng(1)
    games, seats, names = r.permutation(len(t.y)), r.permutation(6), r.permutation(40)
    moved = Tables(7 * t.y[games][:, seats], t.d[games][:, seats], names[t.roster[games][:, seats]])
    swapped = 1 - teams[games][:, seats]  # which team is called 0 does not matter either
    again = inf.measure(moved, swapped, "opponents")
    assert again.estimate == pytest.approx(found.estimate, abs=3e-3)
    assert again.upper == pytest.approx(found.upper, abs=3e-3)
    level = inf.measure(replace(t, y=t.y + 5 * t.d), teams, "opponents")  # nor the rate
    assert level.upper == pytest.approx(found.upper, abs=3e-3)


def test_bad_input_is_refused() -> None:
    t, teams = small(0)
    with pytest.raises(ValueError, match="three players a team"):
        inf.Likelihood(t, np.zeros_like(teams), "table")
    with pytest.raises(ValueError, match="team 0 or 1"):
        inf.Likelihood(t, teams + 1, "table")
    with pytest.raises(ValueError, match="a team for each seat"):
        inf.Likelihood(t, teams[1:], "table")
    with pytest.raises(ValueError, match="without a denominator"):
        inf.Likelihood(replace(t, y=t.y + 1), teams, "table")
    with pytest.raises(ValueError, match="effects of their own"):
        inf.weights(teams, "pairs")


def test_the_larger_of_two_measures_counts() -> None:
    one = [inf.Measured(kind, 0.0, 0.1 * i) for i, kind in enumerate(inf.KINDS)]
    two = [inf.Measured(kind, 0.0, 0.25) for kind in inf.KINDS]
    assert list(inf.uppers([one, two]).values()) == pytest.approx([0.25, 0.25, 0.25, 0.3, 0.4])
    for bad in ([], [one[:4]], [one, [*two, two[0]]]):
        with pytest.raises(ValueError, match="once"):
            inf.uppers(bad)


@pytest.mark.parametrize("kind", ["table", "opposite"])
def test_the_lead_says_what_the_upper_end_says(kind: Influence) -> None:
    for seed in range(3):
        t, teams = played(kind, 0.2, 0.5, games=150, seed=seed)
        upper = inf.measure(t, teams, kind).upper
        assert np.isfinite(upper)
        for end in (upper + 0.03, upper - 0.03):
            assert (inf.lead(t, teams, kind, end) > inf.DROP) == (end > upper)
        assert inf.lead(t, teams, kind, upper) == pytest.approx(inf.DROP, abs=0.03)
        assert inf.lead(t, teams, kind, -5.0) == pytest.approx(0, abs=0.01)


def test_the_lead_of_pairs() -> None:
    t, teams = played("pairs", 0.5, 1.0, games=60)
    upper = inf.measure(t, teams, "pairs").upper
    assert inf.lead(t, teams, "pairs", upper + 0.1) > inf.DROP
    assert inf.lead(t, teams, "pairs", upper - 0.1) < inf.DROP
    flat, teams = played("table", 0.0, 0.0)
    assert inf.lead(flat, teams, "table", 0.5) < inf.DROP  # nothing to measure
