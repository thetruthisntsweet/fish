"""The confirmatory family and its verdicts (Research Questions §5.4; D141, D142, D143, D160).

The family is H1a and H2a, one-sided, and H2c, two-sided, each a two-way ``Result`` for the
held-out cohort (``twoway``). Holm's procedure across the three holds the family-wise error
rate at ``ALPHA``: with the p-values in ascending order p(1) <= p(2) <= p(3), the adjusted
value of the j-th is max over i <= j of min(1, (4 - i) * p(i)), and the Holm-adjusted p-values
decide support. A test that is not testable enters with p = 1 (D142, D143).

Each hypothesis gets one verdict:

- ``supported``: testable and its Holm-adjusted p is at most ``ALPHA``. For H2c the sign of
  the estimate gives the direction;
- ``not supported``: testable and its adjusted p is above ``ALPHA``. Failing to reject is not
  evidence of equivalence, which only RQ §6's rule can give;
- ``not testable``: the reason is reported, and it is never supported;
- ``not interpretable``: H2a only, when a check of its two models failed (``H2aChecks``). It
  enters Holm with p = 1 and is never supported (D160);
- ``not confirmed``: the test is used where it has not been shown to work, or has no standard error
  (``procedure.Seating``, ``agreed``), or evenings may matter too much (``evenings``, D191). It
  enters Holm with p = 1, and its estimate and intervals are reported. It never means that there is
  no effect (D183).

H2a needs more than its adjusted p: its estimate must also exceed the largest gain its checks
allow a player who ignores the hand (``H2aChecks.floor``).

The game-level bootstrap is reported beside each (``bootstrap``). If the two disagree on
whether the null is rejected at ``ALPHA``, unadjusted, the disagreement is reported as a
robustness concern; so is a companion that is unavailable. Neither changes a verdict.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Literal

from fish_research.confirmatory.bootstrap import Bootstrap
from fish_research.confirmatory.twoway import Result, Sides

type Hypothesis = Literal["H1a", "H2a", "H2c"]
type Verdict = Literal[
    "supported", "not supported", "not testable", "not interpretable", "not confirmed"
]
type Concern = Literal[
    "the game-level bootstrap disagrees", "the game-level bootstrap is unavailable"
]

FAMILY: Final[tuple[Hypothesis, ...]] = ("H1a", "H2a", "H2c")
SIDES: Final[dict[Hypothesis, Sides]] = {"H1a": "one", "H2a": "one", "H2c": "two"}
ALPHA: Final = 0.05
CHECK_LIMIT: Final = 0.01
"""Bits per ask: hand-blind askers must gain less, and a hand-using one more (D160)."""


@dataclass(frozen=True, slots=True)
class H2aChecks:
    """What H2a's two models gave on players whose way of asking is known, on training-split games
    held out from their fitting (D160; docs/leakage.md §8)."""

    hand_blind: Mapping[str, float]
    """Each hand-blind asker's one-sided 95% upper bound on the choice gain."""
    hand_using: Mapping[str, float]
    """Each hand-using asker's one-sided 95% lower bound."""
    size_holds: bool
    """Whether the null simulation's rejection rate stayed within 0.05 and two Monte Carlo
    standard errors."""

    def __post_init__(self) -> None:
        if not self.hand_blind or not self.hand_using:
            raise ValueError("H2a's checks need hand-blind and hand-using askers")

    @property
    def failed(self) -> tuple[str, ...]:
        """The checks that failed; a bound that is not a number fails."""
        blind = [name for name, bound in self.hand_blind.items() if not bound < CHECK_LIMIT]
        using = [name for name, bound in self.hand_using.items() if not bound > CHECK_LIMIT]
        return (*blind, *using, *(() if self.size_holds else ("the null simulation",)))

    @property
    def floor(self) -> float:
        """The gain H2a's estimate must exceed."""
        return max(0.0, *self.hand_blind.values())


@dataclass(frozen=True, slots=True)
class Decision:
    """One hypothesis's test, adjusted p-value, verdict and companion."""

    hypothesis: Hypothesis
    result: Result
    holm: float
    verdict: Verdict
    companion: Bootstrap | None
    concern: Concern | None
    outside: str | None = None
    """Why the test may not support a conclusion here, if it may not (D183)."""


def holm(p: dict[Hypothesis, float]) -> dict[Hypothesis, float]:
    """Holm-adjusted p-values (step-down, monotone)."""
    order = sorted(p, key=lambda h: (p[h], FAMILY.index(h)))
    m = len(order)
    adjusted: dict[Hypothesis, float] = {}
    running = 0.0
    for i, h in enumerate(order):
        running = max(running, min(1.0, (m - i) * p[h]))
        adjusted[h] = running
    return adjusted


def _concern(result: Result, companion: Bootstrap | None) -> Concern | None:
    if companion is None or not result.testable:
        return None
    if not companion.available:
        return "the game-level bootstrap is unavailable"
    if (result.p <= ALPHA) != (companion.p <= ALPHA):
        return "the game-level bootstrap disagrees"
    return None


def decide(
    results: dict[Hypothesis, Result],
    companions: dict[Hypothesis, Bootstrap] | None = None,
    h2a_checks: H2aChecks | None = None,
    outside: Mapping[Hypothesis, str] | None = None,
) -> dict[Hypothesis, Decision]:
    """The verdicts of the family. ``results`` must hold exactly H1a, H2a and H2c with their
    sides; ``companions``, if given, the game-level bootstrap of each. ``h2a_checks`` is None only
    in simulations, which have no models to check. ``outside`` gives the reason for each test that
    may not support a conclusion (D183)."""
    if set(results) != set(FAMILY):
        raise ValueError(f"the family is {FAMILY}, got {sorted(results)}")
    for h, result in results.items():
        if result.sides != SIDES[h]:
            raise ValueError(f"{h} is {SIDES[h]}-sided, got {result.sides}-sided")
        if companions is not None and h in companions and companions[h].sides != SIDES[h]:
            raise ValueError(f"{h}'s companion is {SIDES[h]}-sided")
    p: dict[Hypothesis, float] = {h: (r.p if r.testable else 1.0) for h, r in results.items()}
    uninterpretable = h2a_checks is not None and bool(h2a_checks.failed)
    if uninterpretable:
        p["H2a"] = 1.0
    unproven = outside or {}
    p |= dict.fromkeys(unproven, 1.0)
    adjusted = holm(p)
    decisions: dict[Hypothesis, Decision] = {}
    for h in FAMILY:
        result = results[h]
        companion = companions.get(h) if companions is not None else None
        verdict: Verdict
        if not result.testable:
            verdict = "not testable"
        elif h == "H2a" and uninterpretable:
            verdict = "not interpretable"
        elif h in unproven:
            verdict = "not confirmed"
        elif h == "H2a" and h2a_checks is not None and not result.estimate > h2a_checks.floor:
            verdict = "not supported"
        elif adjusted[h] <= ALPHA:
            verdict = "supported"
        else:
            verdict = "not supported"
        decisions[h] = Decision(
            h, result, adjusted[h], verdict, companion, _concern(result, companion), unproven.get(h)
        )
    return decisions


def family_wise_rejections(decisions: dict[Hypothesis, Decision]) -> int:
    """How many hypotheses are supported."""
    return sum(d.verdict == "supported" for d in decisions.values())
