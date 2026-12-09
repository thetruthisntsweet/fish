"""SS1's three interval methods (SS1 Simulation Plan, items 3 and 6)."""

import numpy as np
import pytest

from fish_research.ss1.corpus import generate
from fish_research.ss1.intervals import (
    METHODS,
    Data,
    Method,
    Z,
    data,
    game_bootstrap,
    game_ratios,
    intervals,
    parts,
    pigeonhole,
    pigeonhole_ratios,
    two_way,
)
from fish_research.ss1.settings import Settings

ROOT = 20261208


def _tiny(y: list[float], game_y: list[float] | None = None) -> Data:
    """Three games, three players: game 0 has players 0 and 1, game 1 players 1 and 2, game 2
    players 0 and 2. Every denominator is 1, so each score is (y - r) / sum(d)."""
    game_y = game_y or []
    return Data(
        y=np.array(y),
        d=np.ones(6),
        game=np.array([0, 0, 1, 1, 2, 2]),
        player=np.array([0, 1, 1, 2, 0, 2]),
        game_y=np.array(game_y),
        game_d=np.ones(len(game_y)),
        games=3,
        players=3,
    )


def _by_hand(d: Data) -> tuple[float, float, float]:
    """The three parts of the two-way variance, one loop at a time."""
    n = d.d.sum() + d.game_d.sum()
    r = (d.y.sum() + d.game_y.sum()) / n
    z = [(y - r * w) / n for y, w in zip(d.y, d.d, strict=True)]
    z_game = [(y - r * w) / n for y, w in zip(d.game_y, d.game_d, strict=True)]
    player = 0.0
    for p in range(d.players):
        player += sum(s for s, q in zip(z, d.player, strict=True) if q == p) ** 2
    game = 0.0
    for g in range(d.games):
        total = sum(s for s, h in zip(z, d.game, strict=True) if h == g)
        total += z_game[g] if z_game else 0.0
        game += total**2
    seat = sum(s**2 for s in z)
    return (
        player * d.players / (d.players - 1),
        game * d.games / (d.games - 1),
        seat * len(z) / (len(z) - 1),
    )


# ---------------------------------------------------------------- two-way, by hand


def test_two_way_matches_a_hand_calculation() -> None:
    d = _tiny([1.0, 3.0, 2.0, 5.0, 0.0, 4.0], game_y=[1.0, -2.0, 0.5])
    p = parts(d)
    player, game, seat = _by_hand(d)
    assert (p.player, p.game, p.seat) == pytest.approx((player, game, seat))
    interval = two_way(d)
    assert not interval.fallback
    assert interval.se == pytest.approx(np.sqrt(player + game - seat))
    assert interval.high - interval.estimate == pytest.approx(Z * interval.se)


def test_two_way_counts_each_kind_of_cluster_separately() -> None:
    """Four players, three games and eight seats, so each part's factor C / (C - 1) differs
    (4/3, 3/2, 8/7): swapping two of them would fail this."""
    d = Data(
        y=np.array([1.0, 3.0, 2.0, 5.0, 0.0, 4.0, 2.5, 1.5]),
        d=np.array([1.0, 2.0, 1.0, 1.5, 1.0, 2.0, 1.0, 0.5]),
        game=np.array([0, 0, 0, 1, 1, 2, 2, 2]),
        player=np.array([0, 1, 2, 1, 3, 0, 2, 3]),
        game_y=np.array([0.5, -1.0, 0.2]),
        game_d=np.array([1.0, 1.0, 1.0]),
        games=3,
        players=4,
    )
    p = parts(d)
    assert (p.player, p.game, p.seat) == pytest.approx(_by_hand(d))
    raw = np.array(_by_hand(d)) / np.array([4 / 3, 3 / 2, 8 / 7])
    swapped = (raw[0] * 3 / 2, raw[1] * 4 / 3, raw[2] * 8 / 7)
    assert (p.player, p.game, p.seat) != pytest.approx(swapped)


def test_a_game_level_observation_enters_v_game_only() -> None:
    plain = parts(_tiny([1.0, 3.0, 2.0, 5.0, 0.0, 4.0], game_y=[2.5, 2.5, 2.5]))
    moved = parts(_tiny([1.0, 3.0, 2.0, 5.0, 0.0, 4.0], game_y=[4.0, 1.0, 2.5]))
    # Moving gain between game-level observations keeps the ratio, so the player and seat parts
    # don't change; only the games' totals do.
    assert moved.player == pytest.approx(plain.player)
    assert moved.seat == pytest.approx(plain.seat)
    assert moved.game != pytest.approx(plain.game)


def test_a_negative_v_falls_back_to_the_larger_part() -> None:
    """Scores that cancel within every player and every game leave V_player and V_game near
    zero, and V_seat positive, so V comes out negative."""
    d = _tiny([1.0, -1.0, 1.0, -1.0, -1.0, 1.0], game_y=[0.1, -0.1, 0.0])
    p = parts(d)
    assert p.total < 0
    interval = two_way(d)
    assert interval.fallback
    assert interval.se == pytest.approx(np.sqrt(max(p.player, p.game)))


# ---------------------------------------------------------------- the bootstraps, by hand


def test_game_ratios_by_hand() -> None:
    d = _tiny([1.0, 3.0, 2.0, 5.0, 0.0, 4.0], game_y=[1.0, -2.0, 0.5])
    counts = np.array([[1.0, 1.0, 1.0], [3.0, 0.0, 0.0], [0.0, 2.0, 1.0]])
    expected = []
    for row in counts:
        top = bottom = 0.0
        for g in range(3):
            obs = [i for i in range(6) if d.game[i] == g]
            top += row[g] * (sum(d.y[i] for i in obs) + d.game_y[g])
            bottom += row[g] * (len(obs) + 1)
        expected.append(top / bottom)
    np.testing.assert_allclose(game_ratios(d, counts), expected)
    assert game_ratios(d, counts)[0] == pytest.approx(d.ratio)


def test_pigeonhole_ratios_by_hand() -> None:
    d = _tiny([1.0, 3.0, 2.0, 5.0, 0.0, 4.0], game_y=[1.0, -2.0, 0.5])
    players = np.array([[1.0, 1.0, 1.0], [2.0, 0.0, 1.0], [0.0, 3.0, 0.0]])
    games = np.array([[1.0, 1.0, 1.0], [0.0, 1.0, 2.0], [2.0, 1.0, 0.0]])
    expected = []
    for cp, cg in zip(players, games, strict=True):
        weights = [cp[d.player[i]] * cg[d.game[i]] for i in range(6)]
        top = sum(w * y for w, y in zip(weights, d.y, strict=True)) + cg @ d.game_y
        bottom = sum(weights) + cg.sum()
        expected.append(top / bottom)
    np.testing.assert_allclose(pigeonhole_ratios(d, players, games), expected)


def _near_zero_denominators() -> Data:
    """Shares as the estimated exposures give with r_val near zero: each player's share (100)
    far above its game's card-decisions (10), and a game-level remainder of -190 bringing the
    game back to 10."""
    rng = np.random.default_rng(5)
    games, players = 20, 6
    seats = np.array([rng.choice(players, 2, replace=False) for _ in range(games)])
    share = np.full(2 * games, 100.0)
    remainder = np.full(games, 10.0 - 200.0)
    return Data(
        y=0.02 * share + 0.05 * rng.standard_normal(2 * games),
        d=share,
        game=np.repeat(np.arange(games), 2),
        player=seats.ravel(),
        game_y=0.02 * remainder + 0.05 * rng.standard_normal(games),
        game_d=remainder,
        games=games,
        players=players,
    )


def test_the_cancelled_check_fires_where_it_should() -> None:
    """Reweighting players and games separately breaks each game's balance of shares and
    remainder, so many resamples' denominators come near zero, and the check says so."""
    interval = pigeonhole(_near_zero_denominators(), 999, np.random.default_rng(6))
    assert interval.cancelled is not None
    assert 0.05 < interval.cancelled < 1


def test_the_cancelled_check_reads_zero_with_the_fallback_shares() -> None:
    """With the fallback shares, card-decision counts, no resample's denominator is small, even
    where heavy players dominate."""
    settings = Settings(rho=0.2, participation=2.5)
    test = generate(settings, ROOT, 0).test_set("cohort")
    for k in range(3):
        test = generate(settings, ROOT, k).test_set("cohort")
        for d in (data(test, "rq1", fallback=True), data(test, "rq2")):
            assert pigeonhole(d, 499, np.random.default_rng(k)).cancelled == 0.0
    two_way_only = two_way(data(test, "rq2"))
    assert two_way_only.cancelled is None


def test_the_pigeonhole_interval_is_the_reweighted_ratios_percentiles() -> None:
    """The interval is the 2.5th and 97.5th percentiles of ``pigeonhole_ratios`` on the same
    draws, so a run reproduces the first run's pigeonhole cells exactly."""
    d = data(generate(Settings(rho=0.1), ROOT, 1).test_set("cohort"), "rq1", fallback=True)
    interval = pigeonhole(d, 600, np.random.default_rng(8))
    rng = np.random.default_rng(8)
    ratios = np.concatenate(
        [pigeonhole_ratios(d, *_counts_pair(d.players, d.games, 250, rng)) for _ in range(2)]
        + [pigeonhole_ratios(d, *_counts_pair(d.players, d.games, 100, rng))]
    )
    low, high = np.quantile(ratios, [0.025, 0.975])
    assert (interval.low, interval.high) == (low, high)
    assert interval.se == ratios.std(ddof=1)


def _counts_pair(
    players: int, games: int, size: int, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray]:
    from fish_research.ss1.intervals import _counts  # pyright: ignore[reportPrivateUsage]

    return _counts(players, size, rng), _counts(games, size, rng)


def test_identical_games_give_no_spread() -> None:
    d = Data(
        y=np.tile([1.0, 2.0], 5),
        d=np.ones(10),
        game=np.repeat(np.arange(5), 2),
        player=np.arange(10),
        game_y=np.zeros(0),
        game_d=np.zeros(0),
        games=5,
        players=10,
    )
    interval = game_bootstrap(d, 400, np.random.default_rng(0))
    assert interval.low == pytest.approx(1.5)
    assert interval.high == pytest.approx(1.5)


# ---------------------------------------------------------------- on simulated corpora


def test_rq2_has_no_game_level_observations() -> None:
    test = generate(Settings(), ROOT, 0).test_set("cohort")
    d = data(test, "rq2")
    assert len(d.game_y) == 0
    assert d.ratio == pytest.approx(test.ratio_rq2)
    assert data(test, "rq1").ratio == pytest.approx(test.ratio_rq1)
    assert data(test, "rq1", fallback=True).ratio == pytest.approx(test.ratio_rq1)
    for interval in intervals(d, 300, np.random.default_rng(0)).values():
        assert interval.covers(d.ratio)


def test_the_bootstraps_are_reproducible() -> None:
    d = data(generate(Settings(rho=0.1), ROOT, 0).test_set("cohort"), "rq1")
    first = intervals(d, 500, np.random.default_rng(7))
    again = intervals(d, 500, np.random.default_rng(7))
    assert first == again
    assert set(first) == set(METHODS)
    for interval in first.values():
        assert interval.low < interval.estimate < interval.high


def test_the_game_bootstrap_agrees_with_the_game_part() -> None:
    """Item 6: the delta-method scores give the game bootstrap's variance. At rho = 0 the
    game part of the two-way formula is the game bootstrap's variance, within resampling
    error."""
    for question in ("rq1", "rq2"):
        d = data(generate(Settings(), ROOT, 2).test_set("thousand"), question)
        boot = game_bootstrap(d, 4000, np.random.default_rng(1))
        assert boot.se**2 == pytest.approx(parts(d).game, rel=0.1)


def test_lasting_traits_widen_the_crossed_intervals() -> None:
    """With strong traits and heavy players, the two-way and pigeonhole intervals are wider
    than the game bootstrap's in the cohort, where the same people meet over and over."""
    settings = Settings(rho=0.2, participation=1.5)
    wider: dict[Method, int] = {"two_way": 0, "pigeonhole": 0}
    for k in range(8):
        found = intervals(
            data(generate(settings, ROOT, k).test_set("cohort"), "rq1"),
            999,
            np.random.default_rng(k),
        )
        for method in wider:
            wider[method] += found[method].width > found["game_bootstrap"].width
    assert wider == {"two_way": 8, "pigeonhole": 8}


def test_interval_helpers() -> None:
    d = _tiny([1.0, 3.0, 2.0, 5.0, 0.0, 4.0], game_y=[1.0, -2.0, 0.5])
    interval = pigeonhole(d, 300, np.random.default_rng(3))
    assert interval.width == pytest.approx(interval.high - interval.low)
    assert interval.covers(interval.estimate)
    assert not interval.covers(interval.high + 1)


def test_resample_counts_are_draws_with_replacement() -> None:
    from fish_research.ss1.intervals import _counts  # pyright: ignore[reportPrivateUsage]

    counts = _counts(7, 5000, np.random.default_rng(4))
    assert counts.shape == (5000, 7)
    np.testing.assert_array_equal(counts.sum(axis=1), 7)
    np.testing.assert_allclose(counts.mean(axis=0), 1, atol=0.05)
    assert counts.max() > 2  # some item drawn more than twice
