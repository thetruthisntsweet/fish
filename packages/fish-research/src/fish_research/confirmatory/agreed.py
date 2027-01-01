"""A hypothesis is confirmed only if both repairs agree (SS1 Shared Tables Plan, "The proposal
revised"; D189). Not part of the procedure unless its batch passes (``ss1x.agreement``).

The repairs are two standard errors for the same estimate that allow for players who affect each
other: the model and leaving one person out (``shared``). Each tail is combined by itself, and its
p-value is the larger of the two. One-sided tests use the upper tail. A two-sided one doubles the
smaller of its combined tails. An interval reaches from the lower of the lower ends to the higher of
the upper ends, so it leaves out a value just when both repairs do.

A repair without a usable variance is left out, and the other is used alone. If neither has one
nothing can be said: every p is 1 and every interval is infinite. The registered test never stands
in, since it does not allow for influence.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from scipy import stats

from fish_research.confirmatory.family import SIDES, Hypothesis
from fish_research.confirmatory.shared import Repair, Way

REPAIRS: Final[tuple[Way, ...]] = ("leave-out", "model")


@dataclass(frozen=True, slots=True)
class Agreed:
    """One estimate and the repairs that there are for it."""

    estimate: float
    repairs: tuple[Repair, ...]

    @classmethod
    def of(cls, estimate: float, repairs: Iterable[Repair | None]) -> Agreed:
        return cls(estimate, tuple(r for r in repairs if r is not None))

    def upper(self, effect: float = 0.0) -> float:
        """p against an effect of ``effect`` or less."""
        return max(
            (float(stats.t.sf((self.estimate - effect) / r.se, r.df)) for r in self.repairs),
            default=1.0,
        )

    def lower(self, effect: float = 0.0) -> float:
        """p against an effect of ``effect`` or more."""
        return max(
            (float(stats.t.cdf((self.estimate - effect) / r.se, r.df)) for r in self.repairs),
            default=1.0,
        )

    def two_sided(self, effect: float = 0.0) -> float:
        return min(1.0, 2 * min(self.upper(effect), self.lower(effect)))

    def p(self, h: Hypothesis) -> float:
        return self.two_sided() if SIDES[h] == "two" else self.upper()

    def interval(self, level: float) -> tuple[float, float]:
        """The two-sided interval of ``level``."""
        if not self.repairs:
            return float("-inf"), float("inf")
        reach = max(float(stats.t.ppf((1 + level) / 2, r.df)) * r.se for r in self.repairs)
        return self.estimate - reach, self.estimate + reach


def effective_people(games: Sequence[int] | np.ndarray) -> float:
    """How many people who all play equally often would count as much as these do, from how many
    games each played: the sum squared over the sum of the squares."""
    n = np.asarray(games, dtype=np.float64)
    if (n < 0).any() or not n.any():
        raise ValueError("the games each person played are needed")
    return float(n.sum() ** 2 / (n**2).sum())
