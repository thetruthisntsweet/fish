"""The three interval methods SS1 compares (SS1 Simulation Plan, item 3).

Each works on ``Data``: one question's observations in one test set. An observation has a
total ``y`` (gain or leakage) and a denominator ``d`` (its share of the card-decisions, or its
actions), belongs to one game, and belongs to one player unless it is a game-level
observation. The statistic is the ratio r = sum(y) / sum(d), and its delta-method score is
z = (y - r * d) / sum(d).

- ``game_bootstrap``: the planned method. Resample whole games with replacement, recompute the
  ratio, and take the 2.5th and 97.5th percentiles. It sees only game totals, so the shares do
  not enter it.
- ``two_way``: cluster-robust standard errors on players and games (Cameron, Gelbach and
  Miller, 2011). V = V_player + V_game - V_seat, each the sum of squared score totals within
  its clusters, times C / (C - 1) for its own count C of clusters. A seat, one player in one
  game, is one player observation; a game-level observation belongs to no player, so it enters
  V_game only. If V comes out negative, the larger of V_player and V_game replaces it
  (decided 8 December), and the result says so. The interval is r +- 1.96 sqrt(V).
- ``pigeonhole``: Owen's (2007) bootstrap for crossed designs. Resample players and games
  independently, each with replacement; an observation's weight is (times its player was drawn) *
  (times its game was drawn), and a game-level observation's is its game's alone. Recompute the
  ratio with those weights, sum(w * y) / sum(w * d), and take the percentiles. The separate player
  and game weights mean a resample's shares no longer sum to its games' card-decisions; with shares
  far above a game's card-decisions and negative remainders, as the estimated shares give when r_val
  is near zero, a resample's denominator can come near zero. So RQ1's pigeonhole bootstrap uses the
  fallback shares, which are card-decision counts (decided 9 December). Every interval records the
  share of its resamples whose denominator is cancelled: sum(w * d) over sum(w * |d|), the share of
  its mass that survives the signs, below ``CANCELLED`` of the observed corpus's. With the fallback
  shares, and for RQ2, whose denominators are counts, it should read zero; a resample that only
  drops heavy players makes the denominator smaller without cancelling it, and is not counted.
  Resampling the delta-method scores instead, r + sum((w - 1) * z), was tried on 9 December and
  dropped: it has no denominator, but it loses the ratio's nonlinearity, and with heavy players it
  covered up to 4.6 points less at the same width.

Resampled ratios are computed as matrix products of the draws' counts (or, for the pigeonhole
bootstrap, of each observation's weight) with the totals, in chunks, so no loop runs per
resample.
"""

from dataclasses import dataclass, replace
from typing import Final, Literal

import numpy as np

from fish_research.ss1.corpus import TestSet
from fish_research.ss1.model import Floats, Ints

type Question = Literal["rq1", "rq2"]
type Method = Literal["game_bootstrap", "two_way", "pigeonhole"]

METHODS: Final[tuple[Method, ...]] = ("game_bootstrap", "two_way", "pigeonhole")
Z: Final = 1.959963984540054
"""The normal 97.5th percentile."""
LEVELS: Final = (0.025, 0.975)
CANCELLED: Final = 0.5
"""A pigeonhole resample whose denominator keeps less than this fraction of the share of its
mass that the observed denominator keeps counts as cancelled."""
CHUNK: Final = 250
"""Resamples computed at once."""


@dataclass(frozen=True, slots=True)
class Data:
    """One question's observations in one test set."""

    y: Floats
    """Each player observation's total."""
    d: Floats
    """Each player observation's denominator."""
    game: Ints
    player: Ints
    game_y: Floats
    """Each game-level observation's total, one per game (RQ1), or empty (RQ2)."""
    game_d: Floats
    games: int
    players: int

    @property
    def ratio(self) -> float:
        return float((self.y.sum() + self.game_y.sum()) / (self.d.sum() + self.game_d.sum()))

    def game_totals(self) -> tuple[Floats, Floats]:
        """Each game's total and denominator, its game-level observation included."""
        y = np.bincount(self.game, self.y, minlength=self.games)
        d = np.bincount(self.game, self.d, minlength=self.games)
        if len(self.game_y):
            y, d = y + self.game_y, d + self.game_d
        return y, d

    def scores(self) -> tuple[Floats, Floats]:
        """The delta-method scores of the player and the game-level observations."""
        r, total = self.ratio, self.d.sum() + self.game_d.sum()
        return (self.y - r * self.d) / total, (self.game_y - r * self.game_d) / total


def data(test: TestSet, question: Question, fallback: bool = False) -> Data:
    """``question``'s observations in ``test``, with the shares of the estimated exposures or,
    if ``fallback``, of card-decisions alone (RQ1 only; RQ2's denominator is actions)."""
    if question == "rq2":
        return Data(
            y=test.obs_leak,
            d=test.obs_actions,
            game=test.obs_game,
            player=test.obs_player,
            game_y=np.zeros(0),
            game_d=np.zeros(0),
            games=test.games,
            players=test.players,
        )
    return Data(
        y=test.obs_gain,
        d=test.obs_share_fallback if fallback else test.obs_share,
        game=test.obs_game,
        player=test.obs_player,
        game_y=test.game_gain,
        game_d=test.game_share(fallback),
        games=test.games,
        players=test.players,
    )


@dataclass(frozen=True, slots=True)
class Interval:
    """A 95% interval for the ratio, and how it was made."""

    method: Method
    estimate: float
    low: float
    high: float
    se: float
    """The standard error: the resampled ratios' standard deviation, or sqrt(V)."""
    fallback: bool = False
    """Two-way only: V came out negative, and the larger of V_player and V_game replaced it."""
    cancelled: float | None = None
    """Pigeonhole only: the share of resamples whose denominator is cancelled (``CANCELLED``)."""

    @property
    def width(self) -> float:
        return self.high - self.low

    def covers(self, truth: float) -> bool:
        return self.low <= truth <= self.high


def _percentiles(method: Method, estimate: float, ratios: Floats) -> Interval:
    low, high = np.quantile(ratios, LEVELS)
    return Interval(method, estimate, float(low), float(high), float(ratios.std(ddof=1)))


# ---------------------------------------------------------------- the game bootstrap


def game_ratios(data: Data, counts: Floats) -> Floats:
    """The ratio under each row of ``counts``, how many times each game was drawn."""
    y, d = data.game_totals()
    return (counts @ y) / (counts @ d)


def game_bootstrap(data: Data, resamples: int, rng: np.random.Generator) -> Interval:
    ratios = np.concatenate(
        [game_ratios(data, _counts(data.games, size, rng)) for size in _chunks(resamples)]
    )
    return _percentiles("game_bootstrap", data.ratio, ratios)


# ---------------------------------------------------------------- two-way clustering


@dataclass(frozen=True, slots=True)
class Parts:
    """The three parts of the two-way variance, each with its small-sample factor."""

    player: float
    game: float
    seat: float

    @property
    def total(self) -> float:
        return self.player + self.game - self.seat


def _clustered(scores: Floats, cluster: Ints, clusters: int) -> float:
    sums = np.bincount(cluster, scores, minlength=clusters)
    return clusters / (clusters - 1) * float((sums**2).sum())


def parts(data: Data) -> Parts:
    z, z_game = data.scores()
    seats = len(z)
    by_game = np.bincount(data.game, z, minlength=data.games)
    if len(z_game):
        by_game = by_game + z_game
    return Parts(
        player=_clustered(z, data.player, data.players),
        game=data.games / (data.games - 1) * float((by_game**2).sum()),
        seat=seats / (seats - 1) * float((z**2).sum()),
    )


def two_way(data: Data) -> Interval:
    p = parts(data)
    variance, fallback = p.total, False
    if variance < 0:
        variance, fallback = max(p.player, p.game), True
    se = float(np.sqrt(variance))
    r = data.ratio
    return Interval("two_way", r, r - Z * se, r + Z * se, se, fallback)


# ---------------------------------------------------------------- the pigeonhole bootstrap


def pigeonhole_parts(
    data: Data, player_counts: Floats, game_counts: Floats
) -> tuple[Floats, Floats, Floats]:
    """The reweighted numerator, denominator and denominator mass, sum(w * |d|), under each row
    of the two count matrices."""
    weights = player_counts[:, data.player] * game_counts[:, data.game]
    top = weights @ data.y
    bottom = weights @ data.d
    mass = weights @ np.abs(data.d)
    if len(data.game_y):
        top = top + game_counts @ data.game_y
        bottom = bottom + game_counts @ data.game_d
        mass = mass + game_counts @ np.abs(data.game_d)
    return top, bottom, mass


def pigeonhole_ratios(data: Data, player_counts: Floats, game_counts: Floats) -> Floats:
    """The ratio under each row of the two count matrices, how many times each player and each
    game was drawn: weights (player count) * (game count), the game's alone for game-level
    observations."""
    top, bottom, _ = pigeonhole_parts(data, player_counts, game_counts)
    return top / bottom


def pigeonhole(data: Data, resamples: int, rng: np.random.Generator) -> Interval:
    parts = [
        pigeonhole_parts(data, _counts(data.players, size, rng), _counts(data.games, size, rng))
        for size in _chunks(resamples)
    ]
    top, bottom, mass = (np.concatenate([part[i] for part in parts]) for i in range(3))
    observed = (data.d.sum() + data.game_d.sum()) / (
        np.abs(data.d).sum() + np.abs(data.game_d).sum()
    )
    with np.errstate(divide="ignore", invalid="ignore"):
        ratios = top / bottom
        kept = bottom / mass
        interval = _percentiles("pigeonhole", data.ratio, ratios)
    cancelled = float(np.mean(~(kept >= CANCELLED * observed)))
    return replace(interval, cancelled=cancelled)


# ---------------------------------------------------------------- resampling


def _chunks(resamples: int) -> list[int]:
    full, rest = divmod(resamples, CHUNK)
    return [CHUNK] * full + ([rest] if rest else [])


def _counts(n: int, size: int, rng: np.random.Generator) -> Floats:
    """``size`` draws of n items from n with replacement, as counts: one row a draw."""
    picks = rng.integers(0, n, size=(size, n)) + n * np.arange(size)[:, None]
    return np.bincount(picks.ravel(), minlength=size * n).reshape(size, n).astype(np.float64)


def intervals(data: Data, resamples: int, rng: np.random.Generator) -> dict[Method, Interval]:
    """All three intervals for ``data``, the bootstraps drawing from ``rng`` in a fixed
    order."""
    return {
        "game_bootstrap": game_bootstrap(data, resamples, rng),
        "two_way": two_way(data),
        "pigeonhole": pigeonhole(data, resamples, rng),
    }
