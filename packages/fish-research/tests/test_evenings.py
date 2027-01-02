"""How much of a score's variance the evening has (fish_research.confirmatory.evenings)."""

import numpy as np
import pytest
from scipy import optimize

from fish_research.confirmatory import evenings as ev
from fish_research.confirmatory.shared import Tables

PLAYERS = 10


def small(extra: int) -> tuple[Tables, np.ndarray]:
    """Nine games of ten players on three evenings, with an empty seat and a negative
    denominator."""
    r = np.random.default_rng(1)
    roster = np.array([r.permutation(PLAYERS)[:6] for _ in range(9)])
    d = r.uniform(0.5, 3, (9, 6 + extra))
    d[2, 3], d[4, 1] = 0, -d[4, 1]
    return Tables(r.normal(size=d.shape) * d, d, roster), np.array([7, 7, 2, 2, 2, 2, 9, 9, 7])


def dense(t: Tables, evening: np.ndarray, share: float, h: float, g: float) -> float:
    """The restricted likelihood from the whole covariance."""
    games, width = t.d.shape
    who = np.full((games, width), -1)
    who[:, :6] = t.roster
    who, game = who.ravel(), np.repeat(np.arange(games), width)
    night = evening[game]
    seen = t.d.ravel() != 0
    y, d, who, game, night = (a[seen] for a in (t.y.ravel(), t.d.ravel(), who, game, night))
    d = d / np.abs(d).mean()
    e = share * (h + g + 1) / (1 - share)
    alike = (
        h * ((who[:, None] == who) & (who >= 0))
        + e * (night[:, None] == night)
        + g * (game[:, None] == game)
    )
    v = alike * np.outer(d, d) + np.diag(np.abs(d))
    w = np.linalg.inv(v)
    a = d @ w @ d
    left = y @ w @ y - (d @ w @ y) ** 2 / a
    return -0.5 * ((len(d) - 1) * np.log(left) + np.linalg.slogdet(v)[1] + np.log(a))


@pytest.mark.parametrize("extra", [0, 1])
def test_the_likelihood_is_that_of_the_whole_covariance(extra: int) -> None:
    t, evening = small(extra)
    likelihood = ev.Likelihood(t, evening)
    at = [(0.0, 0.0, 0.0), (0.0, 0.3, 0.5), (0.2, 0.3, 0.5), (0.6, 2.0, 0.0), (0.05, 0.0, 3.0)]
    apart = [likelihood.at(*x) - dense(t, evening, *x) for x in at]
    assert np.ptp(apart) < 1e-10  # a constant that does not matter


def played(
    share: float, *, games: int = 400, nights: int = 40, seed: int = 0, extra: int = 0
) -> tuple[Tables, np.ndarray]:
    """Made-up games of 60 people who play unevenly, on uneven evenings. Habits are a fifth of the
    noise, and games two fifths."""
    r = np.random.default_rng(seed)
    often, busy = np.exp(0.5 * r.standard_normal(60)), np.exp(0.4 * r.standard_normal(nights))
    roster = np.array([r.choice(60, 6, replace=False, p=often / often.sum()) for _ in range(games)])
    evening = r.choice(nights, games, p=busy / busy.sum())
    d = r.gamma(8, 1 / 8, (games, 6 + extra))
    h, g = 0.2, 0.4
    e = share / (1 - share) * (h + g + 1)
    level = 0.3 + np.sqrt(g) * r.standard_normal((games, 1))
    level = level + np.sqrt(e) * r.standard_normal(nights)[evening][:, None]
    size = np.broadcast_to(level, d.shape).copy()
    size[:, :6] += np.sqrt(h) * r.standard_normal(60)[roster]
    return Tables(d * size + np.sqrt(d) * r.standard_normal(d.shape), d, roster), evening


@pytest.mark.parametrize("extra", [0, 1])
def test_it_finds_the_share_that_is_there(extra: int) -> None:
    found = [ev.measure(*played(0.15, seed=s, extra=extra)) for s in range(12)]
    assert np.mean([m.estimate for m in found]) == pytest.approx(0.15, abs=0.03)
    assert sum(m.upper > 0.15 for m in found) >= 11
    assert all(m.estimate < m.upper < 0.5 for m in found)


def test_without_an_effect_the_upper_end_is_small() -> None:
    found = [ev.measure(*played(0.0, seed=s)) for s in range(6)]
    assert np.median([m.estimate for m in found]) < 0.01
    assert all(m.upper < 0.06 for m in found)


def test_the_profile_is_the_best_fit_at_each_share() -> None:
    """Against a search over the whole covariance, from several places."""
    t, evening = small(1)
    profile, constant = ev.Profile(t, evening), None
    for share in (0.0, 0.1, 0.3, 0.5):
        best = max(
            -optimize.minimize(
                lambda v, s=share: -dense(t, evening, s, *np.exp(v)), start,
                method="L-BFGS-B", bounds=[(ev.LOWEST, ev.HIGHEST)] * 2,
            ).fun
            for start in ((-3.0, -1.5), (0.0, 0.0), (-7.0, 1.0), (2.0, -5.0))
        )  # fmt: skip
        constant = constant if constant is not None else profile(share) - best
        assert profile(share) - best == pytest.approx(constant, abs=5e-3)


def test_the_upper_end_is_where_the_likelihood_has_dropped() -> None:
    profile = ev.Profile(*played(0.08, seed=3))
    for level, fall in ((0.95, 1.9207), (0.99, 3.3174)):
        upper = profile.upper(level)
        assert profile.best - profile(upper) == pytest.approx(fall, abs=0.01)
        assert all(
            profile(float(s)) < profile.best - fall for s in np.linspace(upper + 0.01, 0.9, 9)
        )
        assert profile.lead(upper - 0.005) < ev.drop(level) < profile.lead(upper + 0.005)
    assert profile.upper(0.95) < profile.upper(0.99)
    assert profile.lead(profile.estimate) == 0


def test_one_evening_rules_nothing_out() -> None:
    t, _ = played(0.0, games=60)
    assert ev.measure(t, np.zeros(60, dtype=np.int64)).upper == 1


def test_an_evening_for_each_game_cannot_be_told_from_the_game() -> None:
    t, _ = played(0.0, games=200, seed=2)
    found = ev.measure(t, np.arange(200))
    assert found.upper > 0.2  # the games' own share is a quarter


def test_names_order_and_units_do_not_matter() -> None:
    t, evening = played(0.1, games=150, nights=12, extra=1)
    found = ev.measure(t, evening)
    r = np.random.default_rng(5)
    order, names, seats = r.permutation(150), r.permutation(60), r.permutation(6)
    seven = np.append(seats, 6)
    other = Tables(
        -3 * t.y[order][:, seven], 7 * t.d[order][:, seven], names[t.roster[order][:, seats]]
    )
    again = ev.measure(other, 100 - 5 * evening[order])
    assert again.estimate == pytest.approx(found.estimate, abs=3e-3)
    assert again.upper == pytest.approx(found.upper, abs=3e-3)


def test_faults_are_refused() -> None:
    t, evening = small(0)
    with pytest.raises(ValueError, match="number of its evening"):
        ev.measure(t, evening[:-1])
    with pytest.raises(ValueError, match="number of its evening"):
        ev.measure(t, evening.astype(float))
    y = t.y.copy()
    y[2, 3] = 1
    with pytest.raises(ValueError, match="without a denominator"):
        ev.measure(Tables(y, t.d, t.roster), evening)
    with pytest.raises(ValueError, match="no noise"):
        ev.measure(Tables(t.d, t.d, t.roster), evening)
    with pytest.raises(ValueError, match="not enough"):
        ev.measure(Tables(0 * t.d, 0 * t.d, t.roster), evening)
    with pytest.raises(ValueError, match="at least 0"):
        ev.Profile(t, evening)(1.0)


@pytest.mark.parametrize("share", [0.0, 0.1])
def test_small_enough_is_what_the_upper_end_says(share: float) -> None:
    for seed in range(3):
        t, evening = played(share, games=200, nights=14, seed=seed)
        for level in (0.95, 0.99):
            upper = ev.measure(t, evening, level).upper
            assert ev.small_enough(t, evening, upper + 0.002, level)
            assert not ev.small_enough(t, evening, upper - 0.002, level)
