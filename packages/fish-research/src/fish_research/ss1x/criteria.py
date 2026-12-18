"""The SS1 extension's acceptance criteria and the reference rule (D142, D143; docs/ss1x.md
§3), fixed before any run.

A replication's record holds, for each hypothesis, whether its two-way test was testable, its
unadjusted p-value, whether Holm supported it, and whether its 95% two-way interval covered
the truth; for equivalence settings, also whether equivalence was declared and the delta-hat it was
declared against. Over a setting's R replications, with the Monte Carlo allowance
``allowance(R)`` = 0.05 + 2*sqrt(0.05*0.95/R) (0.0569 at R = 4,000):

1. **Type I error**: for each true null, the share of replications whose unadjusted p is at
   most 0.05 is within the allowance;
2. **Family-wise error**: the share in which Holm supports any true null is within it;
3. **Coverage**: for each hypothesis, the 95% two-way interval covers the truth in at least
   93% of replications (``COVERAGE``);
4. **False equivalence** (equivalence settings): the share declaring equivalence when
   |theta| >= delta-hat is within the allowance.

Every expected setting and every equivalence setting must meet every criterion that applies;
the all-alternative and stress settings are reported, not judged. An untestable replication
counts as not rejecting and not covering.

**The reference rule.** On the selection batch, the normal reference is adopted if it meets
every criterion; otherwise t with G - 1 degrees of freedom is, if it does; otherwise the rule
returns to Dr. Hany (D142). On the validation batch, with fresh seeds, the adopted reference
must meet every criterion again, or the rule returns to Dr. Hany.
"""

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, Literal

import numpy as np

from fish_research.confirmatory.family import FAMILY, Hypothesis
from fish_research.ss1x.grid import Setting

ALPHA: Final = 0.05
COVERAGE: Final = 0.93


@dataclass(frozen=True, slots=True)
class Replication:
    """One replication's outcome under one reference."""

    testable: dict[Hypothesis, bool]
    p: dict[Hypothesis, float]
    supported: dict[Hypothesis, bool]
    covered: dict[Hypothesis, bool]
    declared: bool | None = None
    """Equivalence declared (equivalence settings only)."""
    margin: float | None = None
    """delta-hat, the margin it was judged against."""


@dataclass(frozen=True, slots=True)
class Failure:
    setting: str
    criterion: str
    value: float
    limit: float


def allowance(replications: int) -> float:
    return ALPHA + 2 * math.sqrt(ALPHA * (1 - ALPHA) / replications)


def judge(setting: Setting, records: Sequence[Replication]) -> list[Failure]:
    """The criteria ``setting`` fails over ``records``; empty if it passes or is not judged."""
    if setting.kind not in ("expected", "equivalence") or not records:
        return []
    n = len(records)
    limit = allowance(n)
    failures: list[Failure] = []
    for h in setting.true_nulls:
        rate = sum(r.testable[h] and r.p[h] <= ALPHA for r in records) / n
        if rate > limit:
            failures.append(Failure(setting.name, f"Type I error of {h}", rate, limit))
    if setting.true_nulls:
        fwer = sum(any(r.supported[h] for h in setting.true_nulls) for r in records) / n
        if fwer > limit:
            failures.append(Failure(setting.name, "family-wise error", fwer, limit))
    for h in FAMILY:
        coverage = sum(r.covered[h] for r in records) / n
        if coverage < COVERAGE:
            failures.append(Failure(setting.name, f"coverage of {h}", coverage, COVERAGE))
    if setting.kind == "equivalence":
        theta = abs(setting.effects["H1a"])
        false = (
            sum(bool(r.declared) and r.margin is not None and theta >= r.margin for r in records)
            / n
        )
        if false > limit:
            failures.append(Failure(setting.name, "false equivalence", false, limit))
    return failures


type Outcome = Literal[
    "normal", "t", "option 1 confirmed", "option 3 confirmed", "returns to Dr. Hany"
]


def choose(failures: Mapping[str, Iterable[Failure]]) -> Outcome:
    """The selection batch's rule: ``failures`` by reference, ``"normal"`` and ``"t"``."""
    if not list(failures["normal"]):
        return "normal"
    if not list(failures["t"]):
        return "t"
    return "returns to Dr. Hany"


def confirm(failures: Mapping[str, Iterable[Failure]]) -> Outcome:
    """The pooled batches' rule (D148 for option 1, D150 for option 3): the batch's one variant
    is confirmed if it fails no criterion against its derived limit
    (``fish_research.ss1x.limit``)."""
    (variant,) = failures
    if list(failures[variant]):
        return "returns to Dr. Hany"
    if variant == "option 1":
        return "option 1 confirmed"
    if variant == "option 3":
        return "option 3 confirmed"
    raise ValueError(f"no rule confirms {variant!r}")


def measures(setting: Setting, data: Mapping[str, np.ndarray], j: int) -> dict[str, float]:
    """The measures ``judge`` compares with its limits, for variant ``j`` of arrays as
    ``fish_research.ss1x.run.load_arrays`` returns them (keyed by criterion; a setting that is
    not judged has none)."""
    n = data["p"].shape[0]
    if setting.kind not in ("expected", "equivalence") or n == 0:
        return {}
    out: dict[str, float] = {}
    for h in setting.true_nulls:
        m = FAMILY.index(h)
        rejected = (data["testable"][:, j, m] > 0) & (data["p"][:, j, m] <= ALPHA)
        out[f"Type I error of {h}"] = float(rejected.mean())
    if setting.true_nulls:
        nulls = [FAMILY.index(h) for h in setting.true_nulls]
        out["family-wise error"] = float((data["supported"][:, j, nulls] > 0).any(axis=1).mean())
    for m, h in enumerate(FAMILY):
        out[f"coverage of {h}"] = float((data["covered"][:, j, m] > 0).mean())
    if setting.kind == "equivalence":
        theta = abs(setting.effects["H1a"])
        margin = data["margin"]
        known = ~np.isnan(margin)
        wrong = (data["declared"][:, j] == 1) & known & (theta >= np.where(known, margin, 0.0))
        out["false equivalence"] = float(wrong.mean())
    return out


def failed(
    setting: Setting, values: Mapping[str, float], n: int, limit: float | None = None
) -> list[Failure]:
    """The criteria among ``values`` (from ``measures``) that fail over ``n`` replications,
    in ``judge``'s order. Error rates are judged against ``limit`` if given (D148's derived
    limit), else against D142's ``allowance(n)``."""
    if limit is None:
        limit = allowance(n)
    out = []
    for criterion, value in values.items():
        if criterion.startswith("coverage"):
            if value < COVERAGE:
                out.append(Failure(setting.name, criterion, value, COVERAGE))
        elif value > limit:
            out.append(Failure(setting.name, criterion, value, limit))
    return out
