"""What the write-up needs beyond coverage, from the saved rows (the review of 9 December).

- ``equivalence``: how often a true gain of zero passes the cohort's equivalence rule, both
  90% intervals inside +-``MARGIN`` (Research Questions §6). The estimate's error is shifted
  to a true gain of zero, so only its deviation from the truth matters. The two-way interval's
  90% interval is exact from its standard error; the bootstraps', which store a standard
  deviation of resampled ratios and not their 5th and 95th percentiles, are taken as normal.
- ``fallback_split``: the chosen two-way interval's coverage in the corpora whose validation
  split chose the fallback shares and in the rest, with the estimated shares' coverage in the
  same fallback corpora, which separates the share method from the selection of corpora.
- ``where_lost``: for a crossed interval, whether it is narrow where the error is large: the
  correlation of its standard error with the absolute error, and coverage in the quarter of
  corpora with the smallest standard errors against the rest.
- ``cancellation``: for a pigeonhole cell, how many corpora had more than ``CANCELLED_LIMIT``
  of their resamples cancelled, and how those corpora covered.
- ``centred_scores``: the plan's item 6 check, on noisy corpora: with no lasting traits, a
  cohort player's summed score does not grow with the number of games they play, under the
  estimated and the fallback shares.
"""

from statistics import NormalDist
from typing import Final

import numpy as np

from fish_research.ss1.corpus import TEST_SETS, generate
from fish_research.ss1.intervals import data
from fish_research.ss1.model import Bools, Floats
from fish_research.ss1.settings import Settings

MARGIN: Final = 0.0140
"""The cohort's equivalence margin, bits per card (agreed 8 December)."""
Z90: Final = NormalDist().inv_cdf(0.95)
CANCELLED_LIMIT: Final = 0.025
"""More than this share of a pigeonhole interval's resamples cancelled can move a percentile."""


def _inside(error: Floats, se: Floats) -> Bools:
    return np.abs(error) + Z90 * se <= MARGIN


def equivalence(
    estimate: Floats,
    truth: Floats,
    se_game: Floats,
    se_two_way: Floats,
    se_pigeonhole: Floats,
) -> dict[str, float]:
    """The share of corpora in which a true gain of zero passes: the game-level 90% interval
    alone, and with the two-way or the pigeonhole 90% interval beside it."""
    error = estimate - truth
    game = _inside(error, se_game)
    return {
        "game_level": float(game.mean()),
        "with_two_way": float((game & _inside(error, se_two_way)).mean()),
        "with_pigeonhole": float((game & _inside(error, se_pigeonhole)).mean()),
    }


def fallback_split(
    covered: Bools, covered_estimated: Bools, uses_fallback: Bools
) -> dict[str, float]:
    """Coverage where the fallback shares applied and where they did not, and the estimated
    shares' coverage in the same fallback corpora."""
    used = np.asarray(uses_fallback, dtype=bool)
    hits = np.asarray(covered, dtype=np.float64)
    estimated = np.asarray(covered_estimated, dtype=np.float64)
    nan = float("nan")
    return {
        "fallback_corpora": int(used.sum()),
        "coverage_fallback": float(hits[used].mean()) if used.any() else nan,
        "coverage_estimated_there": float(estimated[used].mean()) if used.any() else nan,
        "other_corpora": int((~used).sum()),
        "coverage_other": float(hits[~used].mean()) if (~used).any() else nan,
    }


def where_lost(covered: Bools, se: Floats, error: Floats) -> dict[str, float]:
    """Whether an interval is narrow where the error is large."""
    hits = np.asarray(covered, dtype=np.float64)
    small = se <= np.quantile(se, 0.25)
    nan = float("nan")
    flat = np.std(se) == 0 or np.std(np.abs(error)) == 0
    corr = nan if flat else float(np.corrcoef(se, np.abs(error))[0, 1])
    return {
        "corr_se_abs_error": corr,
        "coverage_smallest_se_quarter": float(hits[small].mean()) if small.any() else nan,
        "coverage_rest": float(hits[~small].mean()) if (~small).any() else nan,
    }


def cancellation(covered: Bools, cancelled: Floats) -> dict[str, float]:
    """How many corpora had more than ``CANCELLED_LIMIT`` of resamples cancelled, and their
    coverage."""
    over = np.asarray(cancelled > CANCELLED_LIMIT, dtype=bool)
    hits = np.asarray(covered, dtype=np.float64)
    return {
        "corpora_over_limit": int(over.sum()),
        "coverage_over_limit": float(hits[over].mean()) if over.any() else float("nan"),
    }


def centred_scores(settings: Settings, root: int, corpora: int) -> dict[str, dict[str, float]]:
    """For the cohort's RQ1 scores under each kind of share: the slope of a player's summed
    score on the number of games they play, through the origin, as a fraction of a player
    observation's mean gain (on the scores' scale), with its standard error (players'
    residuals, robust). Zero is centred; -0.1 means a player's score drifts down by a tenth
    of an observation's gain with every game they play."""
    kinds = {"estimated": False, "fallback": True}
    summed: dict[str, list[Floats]] = {kind: [] for kind in kinds}
    scale: dict[str, list[float]] = {kind: [] for kind in kinds}
    games: list[Floats] = []
    for k in range(corpora):
        test = generate(settings, root, k).test_set(TEST_SETS[0])
        for kind, fallback in kinds.items():
            d = data(test, "rq1", fallback=fallback)
            z, _ = d.scores()
            summed[kind].append(np.bincount(d.player, z, minlength=d.players))
            scale[kind].append(float(d.y.mean() / (d.d.sum() + d.game_d.sum())))
        players = data(test, "rq1")
        games.append(np.bincount(players.player, minlength=players.players).astype(np.float64))
    n = np.concatenate(games)
    out: dict[str, dict[str, float]] = {}
    for kind in kinds:
        s = np.concatenate(summed[kind])
        unit = float(np.mean(scale[kind]))
        slope = float((s * n).sum() / (n * n).sum())
        residual = s - slope * n
        se = float(np.sqrt((residual**2 * n**2).sum()) / (n * n).sum())
        out[kind] = {"slope": slope / unit, "se": se / unit, "players": len(s)}
    return out
