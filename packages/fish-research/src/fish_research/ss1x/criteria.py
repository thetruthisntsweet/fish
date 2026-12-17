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


type Outcome = Literal["normal", "t", "returns to Dr. Hany"]


def choose(failures: Mapping[str, Iterable[Failure]]) -> Outcome:
    """The selection batch's rule: ``failures`` by reference, ``"normal"`` and ``"t"``."""
    if not list(failures["normal"]):
        return "normal"
    if not list(failures["t"]):
        return "t"
    return "returns to Dr. Hany"
