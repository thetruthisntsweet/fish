"""The cohort's primary procedure (Research Questions §5.4; D141, D142, D143).

The estimate is the ratio of totals r = Σy / Σd. Its variance is the two-way cluster-robust
one (Cameron, Gelbach and Miller, 2011), from the delta-method scores z = (y - r·d) / Σd:

    V = V_player + V_game - V_seat,

each the sum of squared score totals within its clusters times C / (C - 1), C its number of
clusters with observations. A game-level observation enters V_game only. If V is negative,
max(V_player, V_game) replaces it, and the result says so (D142). It is
``fish_research.ss1.intervals.two_way`` with clusters counted as D143 requires.

The reference is the normal distribution, or, if the SS1 extension finds it anti-conservative,
t with G - 1 degrees of freedom, G the smaller of the numbers of players and games with
observations, in every interval, bound and test (D142). With q(p) its p-quantile and
se = √V:

- ``one_sided`` (H1a, H2a): z = r / se, p = 1 - F(z); the one-sided 95% lower bound
  r - q(0.95)·se;
- ``two_sided`` (H2c, on the per-action differences): p = 2(1 - F(|z|));

and both report the two-sided 95% interval r ± q(0.975)·se and the 90% interval
r ± q(0.95)·se that RQ §6's equivalence rule uses.

A test is not testable, enters Holm with p = 1, is never supported and never yields
equivalence, when its denominator is zero, its standard error is zero, or a single player or
a single game has observations (D143). Malformed data raises (``ObservationsError``).
"""

from dataclasses import dataclass
from typing import Final, Literal

import numpy as np
from scipy import stats

from fish_research.confirmatory.observations import Floats, Ints, Observations

type Reference = Literal["normal", "t"]
type Sides = Literal["one", "two"]

REFERENCES: Final[tuple[Reference, ...]] = ("normal", "t")


@dataclass(frozen=True, slots=True)
class Parts:
    """The parts of the two-way variance, each with its small-sample factor."""

    player: float
    game: float
    seat: float

    @property
    def total(self) -> float:
        return self.player + self.game - self.seat


@dataclass(frozen=True, slots=True)
class Result:
    """One test's estimate, standard error, p-value, bound and intervals."""

    sides: Sides
    reference: Reference
    estimate: float
    testable: bool
    reason: str | None
    """Why it is not testable, if it is not."""
    se: float
    p: float
    """1 when not testable (D143)."""
    lower: float
    """One-sided 95% lower bound (one-sided tests only; NaN otherwise or if not testable)."""
    interval95: tuple[float, float]
    interval90: tuple[float, float]
    df: int | None
    """Degrees of freedom of the t reference."""
    fallback: bool
    """V came out negative and max(V_player, V_game) replaced it."""
    players: int
    games: int


def _clustered(scores: Floats, cluster: Ints, clusters: int) -> float:
    if clusters < 2:
        return 0.0
    sums = np.bincount(cluster, scores, minlength=clusters)
    return clusters / (clusters - 1) * float((sums**2).sum())


def parts(obs: Observations) -> Parts:
    """The two-way variance's parts for ``obs``. Its denominator must not be zero."""
    total = obs.denominator
    r = obs.total / total
    z = (obs.y - r * obs.d) / total
    z_level = (obs.game_y - r * obs.game_d) / total
    by_game = np.bincount(obs.game, z, minlength=obs.games) + np.bincount(
        obs.game_level_game, z_level, minlength=obs.games
    )
    seats = len(z)
    return Parts(
        player=_clustered(z, obs.player, obs.players),
        game=_clustered(by_game, np.arange(obs.games), obs.games),
        seat=seats / (seats - 1) * float((z**2).sum()) if seats > 1 else 0.0,
    )


def _untestable(obs: Observations, sides: Sides, reference: Reference, reason: str) -> Result:
    nan = float("nan")
    estimate = obs.total / obs.denominator if obs.denominator != 0 else nan
    return Result(sides, reference, estimate, False, reason, nan, 1.0, nan, (nan, nan),
                  (nan, nan), None, False, obs.players, obs.games)  # fmt: skip


def _test(obs: Observations, sides: Sides, reference: Reference) -> Result:
    if reference not in REFERENCES:
        raise ValueError(f"reference is one of {REFERENCES}, got {reference!r}")
    if obs.denominator == 0:
        return _untestable(obs, sides, reference, "the denominator is zero")
    if obs.players < 2:
        return _untestable(obs, sides, reference, "a single player has observations")
    if obs.games < 2:
        return _untestable(obs, sides, reference, "a single game has observations")
    p_ = parts(obs)
    variance, fallback = p_.total, False
    if variance < 0:
        variance, fallback = max(p_.player, p_.game), True
    se = float(np.sqrt(max(variance, 0.0)))
    if se == 0:
        return _untestable(obs, sides, reference, "the standard error is zero")
    r = obs.total / obs.denominator
    df = min(obs.players, obs.games) - 1 if reference == "t" else None
    dist = stats.t(df) if df is not None else stats.norm()
    q95, q975 = float(dist.ppf(0.95)), float(dist.ppf(0.975))
    z = r / se
    if sides == "one":
        p, lower = float(dist.sf(z)), r - q95 * se
    else:
        p, lower = float(min(1.0, 2 * dist.sf(abs(z)))), float("nan")
    return Result(sides, reference, r, True, None, se, p, lower, (r - q975 * se, r + q975 * se),
                  (r - q95 * se, r + q95 * se), df, fallback, obs.players, obs.games)  # fmt: skip


def one_sided(obs: Observations, reference: Reference = "normal") -> Result:
    """H1a or H2a: that the metric exceeds zero."""
    return _test(obs, "one", reference)


def two_sided(obs: Observations, reference: Reference = "normal") -> Result:
    """H2c: that the mean per-action difference is not zero."""
    return _test(obs, "two", reference)
