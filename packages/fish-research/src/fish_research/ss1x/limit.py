"""D148's error-rate limit for the pooled batches (docs/ss1x.md §7), derived before they run.

Selection batch 2 and validation batch 2 judge option 1 on 8,000 replications per setting. Every
error check (each true null's Type I error and each setting's family-wise error, over the
expected and equivalence settings) gets one limit L, set so that an exactly valid test passes
every check together with probability 0.95. Corpora are paired across settings, so the checks
are strongly dependent, and the limit uses that dependence rather than a Bonferroni bound.

**Method.** From the exploratory batch's option-1 results (4,000 replications per setting):

1. Within each check's true-null hypothesis, its p-values are replaced by their ranks, u = rank /
   n (ties broken at random, seeded). Each u is then exactly uniform over the replications, so
   the check rejects exactly 5% of them, while a replication keeps its place in every check, so
   the dependence between checks stays. Option 1's own rejection rates are removed.
2. A check's rejections are u <= 0.05 (Type I); a setting's family-wise rejections are Holm over
   its three hypotheses with the true nulls' p-values replaced by u and the false nulls' kept.
3. ``DRAWS`` bootstrap batches of 8,000 replications are drawn with replacement from the 4,000
   (the same draw for every check). For each, the largest standardised excess over all checks is
   max_c (rate_c - 0.05) / sqrt(0.05 x 0.95 / 8,000).
4. z* is the 95th percentile of that maximum, and L = 0.05 + z* x sqrt(0.05 x 0.95 / 8,000).

False-equivalence checks cannot be transformed this way (their rate depends on the margin, not
on one p-value); they are judged against L too and sit far below it. Coverage keeps its fixed
0.93. The Bonferroni limit over the same number of checks is reported beside L for comparison.
"""

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final

import numpy as np
from scipy import stats

from fish_research.confirmatory.family import ALPHA, FAMILY
from fish_research.ss1x.grid import Batch, Setting
from fish_research.ss1x.run import load_arrays, variants

REPLICATIONS: Final = 8_000
FILES: Final[dict[str, str]] = {
    "selection-2": "ss1x-limit.json",
    "validation-2": "ss1x-limit.json",
    "selection-3": "ss1x-limit-3.json",
    "validation-3": "ss1x-limit-3.json",
}
"""Each pooled batch's limit file in docs/: D148's for option 1, D150's (calibrated the same
way on the second exploratory batch's option-3 p-values) for option 3."""
DRAWS: Final = 2_000
LEVEL: Final = 0.95
NAME: Final = "fish-ss1x-limit"


def _seed() -> int:
    return int.from_bytes(hashlib.sha256(NAME.encode("ascii")).digest()[:8], "big")


def _ranks(p: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """u = rank / n with ties broken at random: exactly uniform on {1/n, ..., 1}."""
    order = np.lexsort((rng.random(p.size), p))
    u = np.empty(p.size)
    u[order] = np.arange(1, p.size + 1) / p.size
    return u


def _holm_any(p: np.ndarray, nulls: list[int]) -> np.ndarray:
    """Per replication (rows of ``p``, columns in FAMILY order), whether Holm at ALPHA supports
    any of the hypotheses in ``nulls``."""
    m = p.shape[1]
    order = np.argsort(p, axis=1, kind="stable")
    sorted_p = np.take_along_axis(p, order, axis=1)
    adjusted = np.maximum.accumulate(np.minimum(1.0, (m - np.arange(m)) * sorted_p), axis=1)
    supported_sorted = adjusted <= ALPHA
    supported = np.zeros_like(supported_sorted)
    np.put_along_axis(supported, order, supported_sorted, axis=1)
    return supported[:, nulls].any(axis=1)


def null_indicators(
    settings: list[Setting], out: Path, batch: Batch = "explore", variant: str = "option 1"
) -> tuple[np.ndarray, list[str]]:
    """The checks' rejection indicators under an exactly valid test: a (replications, checks)
    boolean matrix, and each check's name."""
    j = [v.name for v in variants(batch)].index(variant)
    rng = np.random.default_rng(_seed())
    columns: list[np.ndarray] = []
    names: list[str] = []
    for index, setting in enumerate(settings):
        if setting.kind not in ("expected", "equivalence") or not setting.zero_effects:
            continue
        data = load_arrays(out, batch, index)
        p = np.where(data["testable"][:, j, :] > 0, data["p"][:, j, :], 1.0)
        nulls = [FAMILY.index(h) for h in setting.zero_effects]
        transformed = p.copy()
        for m in nulls:
            transformed[:, m] = _ranks(p[:, m], rng)
            columns.append(transformed[:, m] <= ALPHA)
            names.append(f"{setting.name}: Type I error of {FAMILY[m]}")
        columns.append(_holm_any(transformed, nulls))
        names.append(f"{setting.name}: family-wise error")
    return np.column_stack(columns), names


@dataclass(frozen=True, slots=True)
class Limit:
    limit: float
    z: float
    checks: int
    distinct_checks: int
    replications: int
    draws: int
    level: float
    bonferroni: float
    calibrated_on: str


def calibrate(
    indicators: np.ndarray, calibrated_on: str, *, replications: int = REPLICATIONS,
    draws: int = DRAWS, level: float = LEVEL, seed: int | None = None,
) -> Limit:  # fmt: skip
    """The limit from a (replications, checks) matrix of valid-test rejection indicators."""
    distinct = np.unique(indicators, axis=1)
    n = distinct.shape[0]
    rng = np.random.default_rng(_seed() + 1 if seed is None else seed)
    se = math.sqrt(ALPHA * (1 - ALPHA) / replications)
    matrix = distinct.astype(np.float64)  # sums of counts: exact
    maxima = np.empty(draws)
    for start in range(0, draws, 100):
        stop = min(draws, start + 100)
        weights = np.stack([np.bincount(rng.integers(0, n, replications), minlength=n)
                            for _ in range(stop - start)]).astype(np.float64)  # fmt: skip
        rates = weights @ matrix / replications
        maxima[start:stop] = ((rates - ALPHA) / se).max(axis=1)
    z = float(np.quantile(maxima, level))
    checks = indicators.shape[1]
    z_bonferroni = float(stats.norm.isf((1 - level) / checks))
    return Limit(
        limit=ALPHA + z * se, z=z, checks=checks, distinct_checks=distinct.shape[1],
        replications=replications, draws=draws, level=level,
        bonferroni=ALPHA + z_bonferroni * se, calibrated_on=calibrated_on,
    )  # fmt: skip


def write_limit(limit: Limit, path: Path) -> None:
    path.write_text(json.dumps(asdict(limit), indent=1) + "\n")


def read_limit(path: Path) -> Limit:
    return Limit(**json.loads(path.read_text()))
