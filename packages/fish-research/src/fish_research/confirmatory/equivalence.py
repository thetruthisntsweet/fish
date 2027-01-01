"""RQ1's equivalence rule (Research Questions §6; D137, D142, D143).

If RQ1's information gain is near zero it is tested for equivalence with zero: a gain whose
90% intervals lie strictly inside (-margin, +margin) is reported as smaller than the margin.

- **In-population set:** the margin is ``IN_POPULATION_MARGIN``, ±0.0140 bits per card (the
  MDE at 150 games, docs/mde.md §3), and its game-level 90% interval must lie inside.
- **Held-out cohort:** the margin is ``cohort_margin(se150)`` = max(0.0140, 2.80 * SE150),
  SE150 the two-way standard error of RQ1's gain, projected to a 150-game cohort test set,
  from the training split with SS2's rho (docs/mde.md §4). It is recorded before any test set is
  opened, and neither the recomputed MDEs nor the t fallback change it. Both 90% intervals,
  the two-way one (with whatever reference the SS1 extension chose) and the game-level one,
  must lie inside.

Equivalence is never shown when a test is not testable or a bootstrap is unavailable (D143).
How SE150 is projected from the training split is fixed with the margin's record (MMA6),
before any test set is opened; this module takes it as given.
"""

import math
from dataclasses import dataclass
from typing import Final, Literal

from fish_research.confirmatory.bootstrap import Bootstrap
from fish_research.confirmatory.twoway import Result

type TestSet = Literal["in-population", "cohort"]

IN_POPULATION_MARGIN: Final = 0.0140
"""Bits per card: the floor of every margin (D137)."""
MULTIPLIER: Final = 2.80
"""Standard errors in the cohort's margin: two-sided 5%, 80% power (D137, D143)."""


@dataclass(frozen=True, slots=True)
class Equivalence:
    """Whether RQ1's gain is shown to be smaller than the margin in one test set."""

    test_set: TestSet
    margin: float
    shown: bool
    reason: str
    """Why it is or is not shown."""


def cohort_margin(se150: float) -> float:
    """max(0.0140, 2.80 * SE150) (D143). ``se150`` must be finite and positive."""
    if not math.isfinite(se150) or se150 <= 0:
        raise ValueError(f"SE150 must be finite and positive, got {se150}")
    return max(IN_POPULATION_MARGIN, MULTIPLIER * se150)


def _inside(interval: tuple[float, float], margin: float) -> bool:
    low, high = interval
    return -margin < low and high < margin


def in_population(bootstrap: Bootstrap) -> Equivalence:
    """The in-population set: its game-level 90% interval inside ±0.0140."""
    margin = IN_POPULATION_MARGIN
    if not bootstrap.available:
        why = f"the game-level bootstrap is unavailable ({bootstrap.reason})"
        return Equivalence("in-population", margin, False, why)
    if _inside(bootstrap.interval90, margin):
        return Equivalence("in-population", margin, True, "the 90% interval is inside the margin")
    return Equivalence("in-population", margin, False, "the 90% interval reaches the margin")


def cohort(
    two_way: Result, bootstrap: Bootstrap, margin: float, outside: str | None = None
) -> Equivalence:
    """The held-out cohort: both 90% intervals inside ``margin`` (from ``cohort_margin``).
    ``outside`` is why H1a's test may not support a conclusion, if it may not (D183)."""
    if not math.isfinite(margin) or margin < IN_POPULATION_MARGIN:
        raise ValueError(f"the cohort's margin is at least {IN_POPULATION_MARGIN}, got {margin}")
    if not two_way.testable:
        return Equivalence("cohort", margin, False, f"not testable ({two_way.reason})")
    if outside is not None:
        return Equivalence("cohort", margin, False, f"not confirmed ({outside})")
    if not bootstrap.available:
        why = f"the game-level bootstrap is unavailable ({bootstrap.reason})"
        return Equivalence("cohort", margin, False, why)
    two_way_in = _inside(two_way.interval90, margin)
    game_in = _inside(bootstrap.interval90, margin)
    if two_way_in and game_in:
        return Equivalence("cohort", margin, True, "both 90% intervals are inside the margin")
    if not two_way_in and not game_in:
        return Equivalence("cohort", margin, False, "both 90% intervals reach the margin")
    which = "two-way" if not two_way_in else "game-level"
    return Equivalence("cohort", margin, False, f"the {which} 90% interval reaches the margin")
