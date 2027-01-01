"""The whole confirmatory procedure in one call (Research Questions §5.4, §6; D141 to D143,
D148, D150, D151, D160, D183, D186).

``analyse`` takes each hypothesis's observations in the held-out cohort (H1a: RQ1's gain, H2a:
the choice gain on asks, D160, H2c: the per-action differences between human and B2 leakage)
and, optionally, the same metrics in the in-population test set, and returns a ``Report``:

- the cohort's two-way test of each (``twoway``) with the CR2 variance and the t reference on
  Imbens-Kolesar degrees of freedom, whose working model has within-player and within-game
  correlation estimated from the test's residuals (option 3: D151 under D150's stopping rule,
  replacing D148's Bell-McCaffrey degrees of freedom, which replaced D142's choice between the
  normal and t references on CR1), with the game-level bootstrap beside it (``bootstrap``),
  Holm across the three and the verdicts (``family``);
- since D186, each cohort test's standard error, degrees of freedom, p and intervals from the model
  that allows for players who affect each other's scores (``shared.model_test``), with the test
  above standing in when the model gives no variance, and no conclusion where that has not been
  shown to work (``Seating``, D183). It needs to know who sat in each game, so ``seating`` has no
  default: only simulations of the procedure as it was before pass None;
- the in-population game-level bootstraps, supporting analyses outside the family;
- RQ1's equivalence in each test set (``equivalence``): the cohort's only if SE150 is given,
  since its margin must be recorded before any test set is opened.

The bootstraps draw from seeds derived from ``seed``: ``seed + 1 + i`` for the cohort's i-th
hypothesis in ``FAMILY`` order and ``seed + 101 + i`` for the in-population set's, so a report
is reproduced from its seed alone.

``from_ss1`` turns a test set of SS1's simulated corpus (``fish_research.ss1``) into the
observations of RQ1 or RQ2, so the SS1 extension can run this procedure on synthetic data. It
ran when H2a tested leakage; H2a's test has the same form since D160.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Literal

from fish_research.confirmatory.bootstrap import RESAMPLES, Bootstrap, game_bootstrap
from fish_research.confirmatory.equivalence import (
    Equivalence,
    cohort,
    cohort_margin,
    in_population,
)
from fish_research.confirmatory.family import (
    FAMILY,
    SIDES,
    Decision,
    H2aChecks,
    Hypothesis,
    decide,
)
from fish_research.confirmatory.observations import Observations
from fish_research.confirmatory.shared import Rosters, Way, model_test
from fish_research.confirmatory.twoway import Dof, Reference, Result, Variance, one_sided, two_sided
from fish_research.ss1.corpus import TestSet
from fish_research.ss1.settings import Influence

REFERENCE: Final[Reference] = "t"
VARIANCE: Final[Variance] = "CR2"
DOF: Final[Dof] = "imbens-kolesar"
"""The two-way test's small-sample treatment (option 3; D148, D150, D151)."""


PROVEN: Final[dict[Influence, float]] = {
    "table": 0.5,
    "teammates": 0.5,
    "opponents": 0.5,
    "opposite": 0.5,
    "pairs": 0.5,
}
"""The most influence of each kind at which the model's test has been shown to work (D185, D186).
The batch of D187 sets that of pairs; until it has run, it is what both batches of D185 showed."""
PEOPLE: Final = 29
"""The fewest people in the cohort's test set for a conclusion (D183)."""


@dataclass(frozen=True, slots=True)
class Seating:
    """Who sat where, and how much the players affect each other."""

    rosters: Rosters
    influence: Mapping[Hypothesis, Mapping[Influence, float]]
    """The upper end of the 95% interval of each kind of influence, from the training games
    (``influence.measure``), for each hypothesis: RQ1's for H1a, RQ2's for H2a and H2c (D183)."""

    def outside(self, obs: Mapping[Hypothesis, Observations]) -> dict[Hypothesis, str]:
        """Why each test may not support a conclusion, for those that may not."""
        if set(self.influence) != set(FAMILY):
            raise ValueError(f"the influence is needed for each of {FAMILY}")
        if any(set(kinds) != set(PROVEN) for kinds in self.influence.values()):
            raise ValueError(f"every kind of influence is needed: {tuple(PROVEN)}")
        people = len({name for one in obs.values() for name in one.player_ids})
        if people < PEOPLE:
            why = (
                f"{people} people have scores, and the test was shown to work with {PEOPLE} or more"
            )
            return dict.fromkeys(FAMILY, why)
        found: dict[Hypothesis, str] = {}
        for h, kinds in self.influence.items():
            beyond = [
                f"{kind} may be {most:g}, and the test was shown to work up to {PROVEN[kind]:g}"
                for kind, most in kinds.items()
                if not most <= PROVEN[kind]  # so that a value that is not a number is outside
            ]
            if beyond:
                found[h] = "influence: " + "; ".join(beyond)
        return found


@dataclass(frozen=True, slots=True)
class Report:
    """The confirmatory results of one analysis."""

    reference: Reference
    variance: Variance
    dof: Dof
    """These three are the two-way test's."""
    way: Way
    """Whose standard error the decisions rest on: "model" since D186."""
    seed: int
    resamples: int
    decisions: dict[Hypothesis, Decision]
    h2a_checks: H2aChecks | None
    in_population: dict[Hypothesis, Bootstrap]
    cohort_equivalence: Equivalence | None
    """RQ1's in the cohort; None if no SE150 was given."""
    in_population_equivalence: Equivalence | None
    """RQ1's in the in-population set; None if its RQ1 observations were not given."""


def two_way_test(obs: Observations, h: Hypothesis) -> Result:
    """Hypothesis ``h``'s two-way test (D151). Since D186 it stands in for the model's."""
    run = one_sided if SIDES[h] == "one" else two_sided
    return run(obs, REFERENCE, variance=VARIANCE, dof=DOF)


def analyse(
    cohort_obs: dict[Hypothesis, Observations],
    in_population_obs: dict[Hypothesis, Observations] | None = None,
    *,
    seed: int,
    h2a_checks: H2aChecks | None,
    seating: Seating | None,
    se150: float | None = None,
    resamples: int = RESAMPLES,
) -> Report:
    """Run the confirmatory procedure. ``cohort_obs`` must hold H1a, H2a and H2c. H2a's checks
    (D160) have no default: only a simulation, which has no models to check, passes None. Nor has
    ``seating`` (D186): None runs the two-way test alone, as the procedure was before."""
    if set(cohort_obs) != set(FAMILY):
        raise ValueError(f"the cohort needs observations for {FAMILY}, got {sorted(cohort_obs)}")
    results: dict[Hypothesis, Result] = {h: two_way_test(cohort_obs[h], h) for h in FAMILY}
    outside: dict[Hypothesis, str] = {}
    if seating is not None:
        results = {h: model_test(cohort_obs[h], seating.rosters, h, results[h]) for h in FAMILY}
        outside = seating.outside(cohort_obs)
    companions: dict[Hypothesis, Bootstrap] = {
        h: game_bootstrap(cohort_obs[h], SIDES[h], seed=seed + 1 + i, resamples=resamples)
        for i, h in enumerate(FAMILY)
    }
    decisions = decide(results, companions, h2a_checks, outside)
    supporting: dict[Hypothesis, Bootstrap] = {}
    for i, h in enumerate(FAMILY):
        if in_population_obs is not None and h in in_population_obs:
            supporting[h] = game_bootstrap(
                in_population_obs[h],
                SIDES[h],
                seed=seed + 101 + i,
                resamples=resamples,
            )
    cohort_eq = (
        cohort(results["H1a"], companions["H1a"], cohort_margin(se150), outside.get("H1a"))
        if se150 is not None
        else None
    )
    in_pop_eq = in_population(supporting["H1a"]) if "H1a" in supporting else None
    way: Way = "registered" if seating is None else "model"
    return Report(REFERENCE, VARIANCE, DOF, way, seed, resamples, decisions, h2a_checks,
                  supporting, cohort_eq, in_pop_eq)  # fmt: skip


def from_ss1(
    test: TestSet, question: Literal["rq1", "rq2", "h2c"], fallback: bool = False
) -> Observations:
    """RQ1's (gain over shares, with the game-level observations), RQ2's (leakage over
    actions) or H2c's (human leakage less B2's, over actions) observations in ``test``."""
    games, players = test.obs_game.tolist(), test.obs_player.tolist()
    if question == "h2c":
        if test.obs_b2 is None:
            raise ValueError("this corpus has no B2 leakage (Settings.b2_leak)")
        differences = test.obs_leak - test.obs_b2
        return Observations.of(differences.tolist(), test.obs_actions.tolist(), games, players)
    if question == "rq2":
        return Observations.of(test.obs_leak.tolist(), test.obs_actions.tolist(), games, players)
    shares = test.obs_share_fallback if fallback else test.obs_share
    level = [
        (g, float(y), float(d))
        for g, (y, d) in enumerate(zip(test.game_gain, test.game_share(fallback), strict=True))
    ]
    return Observations.of(test.obs_gain.tolist(), shares.tolist(), games, players, level)
