"""The two-way test's small-sample options (exploratory; the defaults are D143's): CR2 and its
Satterthwaite degrees of freedom checked against dense-matrix computations, the effective
number of clusters, and the defaults left exactly as they were."""

import numpy as np
import pytest

from fish_research.confirmatory import twoway
from fish_research.confirmatory.observations import Observations
from fish_research.confirmatory.twoway import one_sided, parts, two_sided


def sample(seed: int, *, negative: bool, levels: bool) -> Observations:
    """A small unbalanced design: 6 people over 8 games of up to 4 seats."""
    rng = np.random.default_rng(seed)
    y, d, games, players = [], [], [], []
    for g in range(8):
        for p in rng.choice(6, size=int(rng.integers(2, 5)), replace=False):
            size = float(rng.gamma(1.0 + p, 3.0))
            if negative and rng.random() < 0.15:
                size = -size / 4
            d.append(size)
            y.append(0.1 * size + float(rng.normal(0, np.sqrt(abs(size)))))
            games.append(g)
            players.append(int(p))
    level = (
        [(g, float(rng.normal()), float(rng.normal(5, 2))) for g in range(0, 8, 3)]
        if levels
        else []
    )
    return Observations.of(y, d, games, players, level)


def dense(obs: Observations):
    """Every cluster's indicator over all rows (player rows, then game-level rows), its sign
    and its clustering, built directly."""
    seats, levels = len(obs.y), len(obs.game_y)
    n = seats + levels
    d = np.concatenate([obs.d, obs.game_d])
    rows = []
    for p in range(obs.players):
        rows.append((np.r_[obs.player == p, np.zeros(levels, bool)], 1, "player"))
    for g in range(obs.games):
        rows.append((np.r_[obs.game == g, obs.game_level_game == g], 1, "game"))
    for i in range(seats):
        rows.append((np.r_[np.arange(seats) == i, np.zeros(levels, bool)], -1, "seat"))
    return d, n, rows


def brute(obs: Observations, variance: str, signs=(1, 1, -1)):
    d, n, rows = dense(obs)
    e = np.concatenate([obs.y, obs.game_y]) - obs.total / obs.denominator * d
    omega = np.diag(np.abs(d))
    w_total, d_total = np.abs(d).sum(), d.sum()
    sizes = {"player": obs.players, "game": obs.games, "seat": len(obs.y)}
    sign_of = dict(zip(("player", "game", "seat"), signs, strict=True))
    q_matrix = np.zeros((n, n))
    totals = {"player": 0.0, "game": 0.0, "seat": 0.0}
    for member, _, kind in rows:
        m = member.astype(float) - d[member].sum() / d_total
        w_g = np.abs(d[member]).sum()
        v_g = m @ omega @ m
        k = w_g / v_g if variance == "CR2" else sizes[kind] / (sizes[kind] - 1)
        totals[kind] += k * (m @ e) ** 2 / d_total**2
        q_matrix += sign_of[kind] * k * np.outer(m, m)
        if variance == "CR2":
            assert np.isclose(k * v_g, w_g)  # unbiased for the cluster's error total
    qo = q_matrix @ omega
    return totals, np.trace(qo) ** 2 / np.trace(qo @ qo), np.trace(qo), w_total


CASES = [(s, neg, lev) for s in range(4) for neg in (False, True) for lev in (False, True)]


@pytest.mark.parametrize(("seed", "negative", "levels"), CASES)
def test_cr2_parts_match_the_dense_computation(seed: int, negative: bool, levels: bool) -> None:
    obs = sample(seed, negative=negative, levels=levels)
    totals, *_ = brute(obs, "CR2")
    got = parts(obs, "CR2")
    assert got.player == pytest.approx(totals["player"], rel=1e-10)
    assert got.game == pytest.approx(totals["game"], rel=1e-10)
    assert got.seat == pytest.approx(totals["seat"], rel=1e-10)


@pytest.mark.parametrize(("seed", "negative", "levels"), CASES)
@pytest.mark.parametrize("variance", ["CR1", "CR2"])
@pytest.mark.parametrize("signs", [(1, 1, -1), (1, 0, 0), (0, 1, 0)])
def test_satterthwaite_matches_the_dense_computation(
    seed: int, negative: bool, levels: bool, variance: str, signs: tuple[int, int, int]
) -> None:
    obs = sample(seed, negative=negative, levels=levels)
    _, df, trace, w_total = brute(obs, variance, signs)
    got = twoway._satterthwaite(twoway._rows(obs), signs, variance)  # type: ignore[arg-type]
    assert got == pytest.approx(df, rel=1e-9)
    if variance == "CR2" and signs == (1, 1, -1):
        assert trace == pytest.approx(w_total, rel=1e-10)  # CR2's V is unbiased for the truth


def test_cr1_parts_are_unchanged_by_the_new_code() -> None:
    obs = sample(7, negative=True, levels=True)
    totals, *_ = brute(obs, "CR1")
    got = parts(obs)
    assert got.player == pytest.approx(totals["player"], rel=1e-10)
    assert got.game == pytest.approx(totals["game"], rel=1e-10)
    assert got.seat == pytest.approx(totals["seat"], rel=1e-10)


def test_cr2_is_one_over_one_minus_leverage_with_positive_sizes() -> None:
    obs = Observations.of([3.0, 1.0, 2.0, 6.0], [1.0, 2.0, 3.0, 4.0], [0, 1, 2, 3], [0, 0, 1, 1])
    r = obs.total / obs.denominator
    e = np.asarray(obs.y) - r * np.asarray(obs.d)
    s = np.array([e[:2].sum(), e[2:].sum()])
    h = np.array([3.0, 7.0]) / 10.0
    assert parts(obs, "CR2").player == pytest.approx(float((s**2 / (1 - h)).sum()) / 100)


def test_effective_clusters_is_the_smaller_kish_count() -> None:
    # Players hold 1+1 and 2+6 of |d|: G* = 10² / (2² + 8²); games 1, 1, 2, 6: 10² / 42.
    obs = Observations.of([1.0, 0.0, 1.0, 2.0], [1.0, 1.0, 2.0, 6.0], [0, 1, 2, 3], [0, 0, 1, 1])
    result = one_sided(obs, "t", dof="effective")
    assert result.df == pytest.approx(100 / 68 - 1)
    assert result.dof == "effective"


def test_the_defaults_are_d143s() -> None:
    obs = sample(1, negative=True, levels=True)
    for test in (one_sided, two_sided):
        for reference in ("normal", "t"):
            old = test(obs, reference)  # type: ignore[arg-type]
            new = test(obs, reference, variance="CR1", dof="clusters")  # type: ignore[arg-type]
            assert repr(old) == repr(new)
            assert old.variance == "CR1"
            assert old.dof == "clusters"
    assert one_sided(obs, "t").df == min(obs.players, obs.games) - 1


def test_options_change_only_what_they_should() -> None:
    obs = sample(2, negative=False, levels=True)
    base = two_sided(obs, "t")
    cr2 = two_sided(obs, "t", variance="CR2", dof="bell-mccaffrey")
    eff = two_sided(obs, "t", dof="effective")
    assert cr2.estimate == base.estimate
    assert cr2.se > 0
    assert cr2.df is not None
    assert cr2.df < base.df  # type: ignore[operator]
    assert eff.se == base.se
    assert eff.df is not None
    assert eff.df < base.df  # type: ignore[operator]
    normal = two_sided(obs, "normal", dof="effective")
    assert normal.df is None
    assert normal.p == two_sided(obs, "normal").p  # dof matters only with t


def test_a_cluster_holding_the_whole_denominator_is_not_testable() -> None:
    obs = Observations.of([1.0, 2.0, 0.5], [5.0, 0.0, 0.0], [0, 1, 1], [0, 1, 1])
    result = one_sided(obs, "normal", variance="CR2")
    assert not result.testable
    assert result.reason == "one cluster holds the whole denominator"
    assert result.p == 1.0


def test_unknown_options_raise() -> None:
    obs = sample(0, negative=False, levels=False)
    with pytest.raises(ValueError, match="variance"):
        one_sided(obs, variance="CR3")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="dof"):
        one_sided(obs, dof="kenward-roger")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="variance"):
        parts(obs, "HC3")  # type: ignore[arg-type]


def correlated_omega(obs: Observations, rho_p: float, rho_g: float) -> np.ndarray:
    """Option 3's working covariance, built directly."""
    seats, levels = len(obs.y), len(obs.game_y)
    d = np.concatenate([obs.d, obs.game_d])
    root = np.sqrt(np.abs(d))
    omega = (1 - rho_p - rho_g) * np.diag(np.abs(d))
    for p in range(obs.players):
        s = root * np.r_[obs.player == p, np.zeros(levels, bool)]
        omega += rho_p * np.outer(s, s)
    for g in range(obs.games):
        s = root * np.r_[obs.game == g, obs.game_level_game == g]
        omega += rho_g * np.outer(s, s)
    assert seats + levels == len(d)
    return omega


def brute_correlated(obs: Observations, variance: str, signs, rho_p: float, rho_g: float):
    d, n, rows = dense(obs)
    independent = np.diag(np.abs(d))
    omega = correlated_omega(obs, rho_p, rho_g)
    d_total = d.sum()
    sizes = {"player": obs.players, "game": obs.games, "seat": len(obs.y)}
    sign_of = dict(zip(("player", "game", "seat"), signs, strict=True))
    q_matrix = np.zeros((n, n))
    for member, _, kind in rows:
        m = member.astype(float) - d[member].sum() / d_total
        w_g = np.abs(d[member]).sum()
        k = w_g / (m @ independent @ m) if variance == "CR2" else sizes[kind] / (sizes[kind] - 1)
        q_matrix += sign_of[kind] * k * np.outer(m, m)
    qo = q_matrix @ omega
    return np.trace(qo) ** 2 / np.trace(qo @ qo)


@pytest.mark.parametrize(("seed", "negative", "levels"), CASES)
@pytest.mark.parametrize("variance", ["CR1", "CR2"])
@pytest.mark.parametrize("signs", [(1, 1, -1), (1, 0, 0), (0, 1, 0)])
@pytest.mark.parametrize("rho", [(0.3, 0.0), (0.0, 0.25), (0.2, 0.1)])
def test_imbens_kolesar_matches_the_dense_computation(
    seed: int, negative: bool, levels: bool, variance: str, signs, rho
) -> None:
    obs = sample(seed, negative=negative, levels=levels)
    want = brute_correlated(obs, variance, signs, *rho)
    got = twoway._satterthwaite(twoway._rows(obs), signs, variance, rho)  # type: ignore[arg-type]
    assert got == pytest.approx(want, rel=1e-9)


def test_imbens_kolesar_reduces_to_bell_mccaffrey_without_correlation() -> None:
    obs = sample(3, negative=True, levels=True)
    rows = twoway._rows(obs)
    assert twoway._satterthwaite(rows, (1, 1, -1), "CR2", (0.0, 0.0)) == twoway._satterthwaite(
        rows, (1, 1, -1), "CR2"
    )
    tiny = twoway._satterthwaite(rows, (1, 1, -1), "CR2", (1e-9, 1e-9))
    assert tiny == pytest.approx(twoway._satterthwaite(rows, (1, 1, -1), "CR2"), rel=1e-6)


def test_working_correlation_matches_pairs_counted_directly() -> None:
    obs = sample(5, negative=True, levels=True)
    rows = twoway._rows(obs)
    keep = rows.d != 0
    r = np.where(keep, rows.e / np.sqrt(np.where(keep, np.abs(rows.d), 1.0)), 0.0)
    scale = (r[keep] ** 2).mean()
    want = []
    for cluster in (rows.player, rows.game):
        cross, pairs = 0.0, 0
        for i in range(len(r)):
            for j in range(len(r)):
                if i != j and keep[i] and keep[j] and cluster[i] >= 0 and cluster[i] == cluster[j]:
                    cross += r[i] * r[j]
                    pairs += 1
        want.append(min(max(cross / (scale * pairs), 0.0), twoway.RHO_CAP))
    if sum(want) > twoway.RHO_CAP:
        want = [w * twoway.RHO_CAP / sum(want) for w in want]
    assert twoway._working_correlation(rows) == pytest.approx(tuple(want))


def test_correlated_players_lower_the_degrees_of_freedom() -> None:
    rng = np.random.default_rng(11)
    y, d, games, players = [], [], [], []
    effect = rng.normal(0, 1.0, 12)  # a strong player effect
    for g in range(40):
        for p in rng.choice(12, size=4, replace=False):
            size = float(rng.gamma(2.0 + p, 2.0))
            d.append(size)
            y.append(0.1 * size + np.sqrt(size) * (effect[p] + rng.normal()))
            games.append(g)
            players.append(int(p))
    obs = Observations.of(y, d, games, players)
    rho_p, _ = twoway._working_correlation(twoway._rows(obs))
    assert rho_p > 0.2
    bm = two_sided(obs, "t", variance="CR2", dof="bell-mccaffrey")
    ik = two_sided(obs, "t", variance="CR2", dof="imbens-kolesar")
    assert ik.se == bm.se  # only the reference distribution moves
    assert ik.df < bm.df  # type: ignore[operator]
    assert ik.p > bm.p
    assert ik.dof == "imbens-kolesar"
