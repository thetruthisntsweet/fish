"""The whole confirmatory procedure in one call (Research Questions §5.4, §6; D141 to D143,
D148, D150, D151, D160, D183, D189 to D191).

``analyse`` takes each hypothesis's observations in the held-out cohort (H1a: RQ1's gain, H2a:
the choice gain on asks, D160, H2c: the per-action differences between human and B2 leakage)
and, optionally, the same metrics in the in-population test set, and returns a ``Report``:

- the cohort's two-way test of each (``twoway``) with the CR2 variance and the t reference on
  Imbens-Kolesar degrees of freedom, whose working model has within-player and within-game
  correlation estimated from the test's residuals (option 3: D151 under D150's stopping rule,
  replacing D148's Bell-McCaffrey degrees of freedom, which replaced D142's choice between the
  normal and t references on CR1), with the game-level bootstrap beside it (``bootstrap``),
  Holm across the three and the verdicts (``family``);
- since D190, each cohort test's p and intervals from two standard errors that allow for players who
  affect each other's scores, both of which have to agree (``agreed``). The test above gives the
  estimate and the degenerate cases, and is reported beside. Nothing is concluded with fewer
  people than it was shown to work with (``Seating``). It needs to know who sat in each game, so
  ``seating`` has no default: only simulations of the procedure as it was before pass None;
- since D191, nothing is concluded either unless the training games show that evenings matter
  little (``evenings``). ``evenings`` has no default: only simulations and checks of D190's tests
  by themselves pass None;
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

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Literal

from fish_research.confirmatory.agreed import Agreed, agreed_test, effective_people
from fish_research.confirmatory.bootstrap import RESAMPLES, Bootstrap, game_bootstrap
from fish_research.confirmatory.equivalence import (
    Equivalence,
    cohort,
    cohort_margin,
    in_population,
)
from fish_research.confirmatory.evenings import Evenings
from fish_research.confirmatory.family import (
    FAMILY,
    SIDES,
    Decision,
    H2aChecks,
    Hypothesis,
    decide,
)
from fish_research.confirmatory.observations import Observations
from fish_research.confirmatory.shared import Rosters
from fish_research.confirmatory.twoway import Dof, Reference, Result, Variance, one_sided, two_sided
from fish_research.ss1.corpus import TestSet

REFERENCE: Final[Reference] = "t"
VARIANCE: Final[Variance] = "CR2"
DOF: Final[Dof] = "imbens-kolesar"
"""The two-way test's small-sample treatment (option 3; D148, D150, D151)."""

PEOPLE: Final = 29
"""The fewest people in the cohort's test set for a conclusion (D183)."""
EFFECTIVE: Final = 13.0
"""The lowest effective number of them (D189): about that of the most uneven designs with 29."""


@dataclass(frozen=True, slots=True)
class Seating:
    """Who sat in each game."""

    rosters: Rosters

    def outside(self, obs: Mapping[Hypothesis, Observations]) -> str | None:
        """Why no test may support a conclusion, if none may."""
        people = len({name for one in obs.values() for name in one.player_ids})
        if people < PEOPLE:
            return f"{people} people have scores, and at least {PEOPLE} are needed"
        games = {name for one in obs.values() for name in one.game_ids}
        sat = Counter(who for game in games for who in self.rosters[game])
        effective = effective_people(list(sat.values()))
        if effective < EFFECTIVE:
            return (
                f"the people who played count as {effective:.1f} who play equally often, and at "
                f"least {EFFECTIVE:g} are needed"
            )
        return None


@dataclass(frozen=True, slots=True)
class Report:
    """The confirmatory results of one analysis."""

    reference: Reference
    variance: Variance
    dof: Dof
    """These three are the two-way test's."""
    two_way: dict[Hypothesis, Result]
    """The two-way tests, which do not allow for players who affect each other."""
    repairs: dict[Hypothesis, Agreed]
    """What the decisions rest on since D190; empty if who sat where was not given."""
    evenings: Evenings | None
    """The evening check (D191), to be reported whether or not it was met."""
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
    """Hypothesis ``h``'s two-way test (D151). Since D190 it is reported beside."""
    run = one_sided if SIDES[h] == "one" else two_sided
    return run(obs, REFERENCE, variance=VARIANCE, dof=DOF)


def analyse(
    cohort_obs: dict[Hypothesis, Observations],
    in_population_obs: dict[Hypothesis, Observations] | None = None,
    *,
    seed: int,
    h2a_checks: H2aChecks | None,
    seating: Seating | None,
    evenings: Evenings | None,
    se150: float | None = None,
    resamples: int = RESAMPLES,
) -> Report:
    """Run the confirmatory procedure. ``cohort_obs`` must hold H1a, H2a and H2c. H2a's checks
    (D160) have no default: only a simulation, which has no models to check, passes None. Nor has
    ``seating`` (D190): None runs the two-way test alone, as the procedure was before. Nor has
    ``evenings`` (D191): None runs D190's tests without the evening check."""
    if set(cohort_obs) != set(FAMILY):
        raise ValueError(f"the cohort needs observations for {FAMILY}, got {sorted(cohort_obs)}")
    if evenings is not None:
        if seating is None:
            raise ValueError("the evening check goes with D190's tests, which need the seating")
        if evenings.games & {name for one in cohort_obs.values() for name in one.game_ids}:
            raise ValueError("the evening check was measured on games that are tested")
    two_way: dict[Hypothesis, Result] = {h: two_way_test(cohort_obs[h], h) for h in FAMILY}
    results = two_way
    repairs: dict[Hypothesis, Agreed] = {}
    outside: dict[Hypothesis, str] = {}
    if seating is not None:
        results = {}
        for h in FAMILY:
            results[h], repairs[h] = agreed_test(cohort_obs[h], seating.rosters, h, two_way[h])
        outside = {h: "neither standard error can be had" for h in FAMILY if not repairs[h].repairs}
        why = seating.outside(cohort_obs) or (evenings.refusal() if evenings else None)
        if why is not None:
            outside = dict.fromkeys(FAMILY, why)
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
    return Report(REFERENCE, VARIANCE, DOF, two_way, repairs, evenings, seed, resamples, decisions,
                  h2a_checks, supporting, cohort_eq, in_pop_eq)  # fmt: skip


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
