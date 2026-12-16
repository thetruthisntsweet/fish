"""The game-level bootstrap, reported beside the cohort's two-way procedure and primary for
the in-population set (Research Questions §5.4, §6; D135, D142, D143).

Whole games are resampled with replacement, B = 10,000 times by default, from
``numpy.random.default_rng(seed)``; the seed is recorded with the result. A resample's ratio
is its games' total over their denominator. It sees only game totals, so for H2c, run on the
per-action differences, it is the paired game bootstrap.

- p-values (D142): one-sided (H1a, H2a) p = (1 + #{r* <= 0}) / (B + 1); two-sided (H2c) twice
  the smaller of that and (1 + #{r* >= 0}) / (B + 1), at most 1;
- intervals: the percentile intervals, 95% (2.5th and 97.5th) and 90% (5th and 95th), the
  90% one for RQ §6's equivalence rule.

If any resample's denominator is zero, so its ratio is undefined, the bootstrap is
unavailable: no p-value, no interval, and no equivalence can rest on it; the two-way test is
unaffected (D143). It is also unavailable when the observed denominator is zero or a single
game has observations.
"""

from dataclasses import dataclass
from typing import Final

import numpy as np

from fish_research.confirmatory.observations import Floats, Observations
from fish_research.confirmatory.twoway import Sides

RESAMPLES: Final = 10_000
"""B (D142)."""
CHUNK: Final = 500
"""Resamples drawn at once."""


@dataclass(frozen=True, slots=True)
class Bootstrap:
    """The game-level bootstrap of one metric."""

    sides: Sides
    estimate: float
    available: bool
    reason: str | None
    """Why it is unavailable, if it is."""
    resamples: int
    seed: int
    p: float
    """NaN when unavailable."""
    se: float
    """The resampled ratios' standard deviation."""
    interval95: tuple[float, float]
    interval90: tuple[float, float]


def resampled(obs: Observations, resamples: int, seed: int) -> tuple[Floats, Floats]:
    """Each resample's total and denominator, drawn from ``default_rng(seed)``."""
    y, d = obs.game_totals()
    rng = np.random.default_rng(seed)
    tops: list[Floats] = []
    bottoms: list[Floats] = []
    n = obs.games
    left = resamples
    while left:
        size = min(CHUNK, left)
        counts = rng.multinomial(n, np.full(n, 1 / n), size=size).astype(np.float64)
        tops.append(counts @ y)
        bottoms.append(counts @ d)
        left -= size
    return np.concatenate(tops), np.concatenate(bottoms)


def _unavailable(obs: Observations, sides: Sides, resamples: int, seed: int, why: str) -> Bootstrap:
    nan = float("nan")
    estimate = obs.total / obs.denominator if obs.denominator != 0 else nan
    return Bootstrap(sides, estimate, False, why, resamples, seed, nan, nan, (nan, nan), (nan, nan))


def game_bootstrap(
    obs: Observations, sides: Sides, *, seed: int, resamples: int = RESAMPLES
) -> Bootstrap:
    """The game-level bootstrap of ``obs``; ``sides`` "one" for H1a and H2a, "two" for H2c."""
    if resamples < 1:
        raise ValueError(f"resamples must be at least 1, got {resamples}")
    if obs.denominator == 0:
        return _unavailable(obs, sides, resamples, seed, "the denominator is zero")
    if obs.games < 2:
        return _unavailable(obs, sides, resamples, seed, "a single game has observations")
    top, bottom = resampled(obs, resamples, seed)
    if np.any(bottom == 0):
        return _unavailable(
            obs,
            sides,
            resamples,
            seed,
            "a resampled ratio is undefined",
        )
    ratios = top / bottom
    b = len(ratios)
    below = (1 + int(np.count_nonzero(ratios <= 0))) / (b + 1)
    if sides == "one":
        p = below
    else:
        above = (1 + int(np.count_nonzero(ratios >= 0))) / (b + 1)
        p = min(1.0, 2 * min(below, above))
    q = np.quantile(ratios, [0.025, 0.975, 0.05, 0.95])
    return Bootstrap(
        sides=sides,
        estimate=obs.total / obs.denominator,
        available=True,
        reason=None,
        resamples=b,
        seed=seed,
        p=p,
        se=float(ratios.std(ddof=1)) if b > 1 else float("nan"),
        interval95=(float(q[0]), float(q[1])),
        interval90=(float(q[2]), float(q[3])),
    )
