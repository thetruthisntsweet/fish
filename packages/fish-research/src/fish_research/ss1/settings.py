"""One setting of the SS1 grid, and the fixed shape of a simulated game.

A simulated game has six player observations, one for each seat, and one game-level
observation (SS1 Simulation Plan, item 2). A player observation stands for everything the
player's own events contributed:

- **RQ1** (information gain): its total gain G, the change in summed gain its events caused,
  each weighted by the decision points left after it. The game-level observation holds the
  rest of the game's gain.
- **RQ2** (leakage): its actions A and their total leakage L.

Events come in nine categories, a kind (ask, call, after-call choice) by a stage (early, mid,
late), with the rates in ``RATES``. Two numbers describe each category:

- ``DECISIONS[c]``: the expected card-decisions scored from its event onward (c_s * R_s), the
  basis of the fallback shares;
- the expected gain it carries, ``mu * DECISIONS[c] * kind_factor[kind]``, in card-decisions
  of gain at the population's rate ``mu``. A negative factor is an event whose expected change
  is negative, as a call takes its cards out of the hidden set.

Every number here is invented: the simulation tests interval methods, and coverage does not
depend on the units. ``rq1_unit_sd`` and ``rq2_unit_sd`` set the scale so that the widths come
out near docs/mde.md's pilot figures, as an order-of-magnitude check (item 6).
"""

from dataclasses import dataclass, field, replace
from typing import Final, Literal

import numpy as np
from numpy.typing import NDArray

SEATS: Final = 6

KINDS: Final = ("ask", "call", "choice")
STAGES: Final = ("early", "mid", "late")
CATEGORIES: Final = tuple((kind, stage) for kind in KINDS for stage in STAGES)
"""The nine categories, kind-major: category ``3 * kind + stage``."""

KIND_OF: Final[NDArray[np.int64]] = np.repeat(np.arange(len(KINDS)), len(STAGES))
"""Each category's kind (0 ask, 1 call, 2 choice)."""

RATES: Final[NDArray[np.float64]] = np.array([8.0, 8.0, 4.0, 0.3, 0.6, 0.6, 0.2, 0.4, 0.4])
"""A player's expected events of each category in one game."""

DECISIONS: Final[NDArray[np.float64]] = np.array(
    [300.0, 150.0, 40.0, 300.0, 150.0, 40.0, 300.0, 150.0, 40.0]
)
"""Each category's expected card-decisions from its event onward (c_s * R_s)."""

PARTICIPATION: Final = 0
MATCHMAKING: Final = 1
TRAITS: Final = 2
GAME_EFFECTS: Final = 3
EVENT_MIX: Final = 4
NOISE: Final = 5
TRUTH: Final = 6
RESAMPLING: Final = 7
B2: Final = 8
INFLUENCE: Final = 9
PARTS: Final = 10
"""The random streams of one corpus, in a fixed order (SS1 Simulation Plan, item 4). A new part
goes at the end, so earlier runs can be reproduced."""

type Influence = Literal["table", "teammates", "opponents", "opposite", "pairs"]
"""Whose habits a player's scores also carry (SS1 Shared Tables Plan, 3; ``model.others``)."""

type TestSetName = Literal["cohort", "in_population", "thousand"]

POPULATION_KEY: Final = 2**31
"""The spawn key of the stream that computes a setting's population truths: no corpus index
reaches it."""


@dataclass(frozen=True, slots=True)
class Settings:
    """One cell of the grid. The defaults are the central setting at rho = 0."""

    # Who plays, and how often.
    players: int = 300
    """Players in the corpus, both pools."""
    cohort_share: float = 0.15
    """The share of players in the held-out cohort, matched only with each other."""
    cohort_games: int = 150
    """Games among the cohort: all of them form the cohort test set."""
    other_games: int = 950
    """Games among everyone else, split by game into train, validation and in-population
    test."""
    split: tuple[float, float, float] = (0.70, 0.15, 0.15)
    """Train, validation and in-population test shares of ``other_games``."""
    thousand_games: int = 1000
    """A separate 1,000-game test set among everyone else, for the MDE comparison."""
    participation: float = 1.0
    """sigma of the log of each player's activity weight: how heavy-tailed play is."""
    fresh_players: bool = False
    """Every game has six players who play no other game: the no-repeats check (item 6)."""

    # Lasting traits.
    rho: float = 0.0
    """The player share of an average-size observation's variance (item 2)."""
    informative: float = 0.0
    """Correlation between a player's trait and the log of their activity weight."""
    action_tilt: float = 0.0
    """How much a player's activity also raises their number of events: each player's rates
    are multiplied by exp(action_tilt * z), z the standardised log activity."""
    trait_kinds: tuple[str, ...] = KINDS
    """The kinds of event a player's trait shows in: all, only asks, or only calls and
    choices."""
    carry: float = 0.0
    """The share of the previous seat's trait each RQ1 observation also carries: gains that
    depend on two players' traits (item 5)."""

    influence: float = 0.0
    """How much of the others' traits every observation also carries, RQ1's and RQ2's, next to the
    player's own: the coefficient of the SS1 Shared Tables Plan. 0 leaves a corpus as before."""
    influence_kind: Influence = "table"
    """Who the others are."""

    # Games.
    game_share: float = 0.2
    """The game effect's share of an average-size observation's variance at rho = 0."""
    game_length: float = 30_000.0
    """Expected card-decisions per game, N_g."""
    game_length_cv: float = 0.3
    """Coefficient of variation of N_g."""
    mix: float = 0.0
    """sigma of each player's lasting lean toward asks (and away from calls and choices)."""

    # Gains and leakage.
    mu: float = 0.02
    """RQ1's gain per card-decision in the non-cohort population."""
    kind_factor: tuple[float, float, float] = (1.2, -0.5, 0.3)
    """Expected gain per card-decision of an ask, a call and a choice, as multiples of mu."""
    leak: float = 0.2
    """RQ2's leakage per action."""
    rq1_unit_sd: float = 0.1
    """The sd of an average-size RQ1 observation's gain per card-decision at rho = 0."""
    rq2_unit_sd: float = 0.05
    """The sd of an average-size RQ2 observation's leakage per action at rho = 0."""

    # The held-out cohort's shift from the validation split (item 2).
    cohort_shift: float = 0.0
    """How much more gain the cohort's events carry, as a fraction."""
    shift_by_kind: bool = False
    """False: every kind shifts together. True: only asks shift."""

    noise: bool = True
    """False turns off every random effect and all noise: the exact checks of the tests."""

    # The SS1 extension (D142, D143): each confirmatory hypothesis's effect, and the stress
    # settings. Every default leaves a corpus exactly as before.
    cohort_leak: float | None = None
    """The cohort's leakage per action, H2a's effect; None: ``leak``. (H1a's effect is the
    cohort's gain, set through ``cohort_shift``: -1 makes it zero.)"""
    b2_leak: float | None = None
    """B2's expected leakage per action at the same decision points, H2c's comparator; None:
    no H2c observations. H2c's effect in the cohort is ``cohort_leak - b2_leak``."""
    b2_noise: float = 0.5
    """The sd of B2's estimated leakage around its expectation, as a fraction of the human
    leakage's noise. B2 sees the same positions, so it shares the game effect."""
    cohort_rho: float | None = None
    """The cohort's player share of variance; None: ``rho``. A stress setting gives it twice
    the training split's."""

    labels: dict[str, str] = field(default_factory=dict[str, str], compare=False, hash=False)
    """Free-form labels for reports; not used by the simulation."""

    def __post_init__(self) -> None:
        if not 0 <= self.rho < 1:
            raise ValueError("rho must be in [0, 1)")
        if self.cohort_rho is not None and not 0 <= self.cohort_rho < 1:
            raise ValueError("cohort_rho must be in [0, 1)")
        if self.b2_noise < 0:
            raise ValueError("b2_noise must be at least 0")
        if not -1 <= self.informative <= 1:
            raise ValueError("informative must be in [-1, 1]")
        if abs(sum(self.split) - 1) > 1e-9:
            raise ValueError("split must sum to 1")
        unknown = set(self.trait_kinds) - set(KINDS)
        if unknown or not self.trait_kinds:
            raise ValueError(f"trait_kinds must be a non-empty subset of {KINDS}")

    def with_(self, **changes: object) -> Settings:
        """A copy with ``changes``."""
        return replace(self, **changes)  # type: ignore[arg-type]

    @property
    def cohort_players(self) -> int:
        return round(self.players * self.cohort_share)

    @property
    def trait_mask(self) -> NDArray[np.float64]:
        """1 for each category the trait shows in, 0 elsewhere."""
        kinds = [KINDS.index(k) for k in self.trait_kinds]
        return np.isin(KIND_OF, kinds).astype(np.float64)

    def gain_weights(self, shifted: bool = False) -> NDArray[np.float64]:
        """Each category's expected gain per event, in card-decisions of gain at rate 1:
        ``DECISIONS * kind_factor``, with the cohort's shift if ``shifted``."""
        weights = DECISIONS * np.asarray(self.kind_factor)[KIND_OF]
        if shifted and self.cohort_shift:
            factor = np.ones(len(CATEGORIES))
            if self.shift_by_kind:
                factor[KIND_OF == 0] += self.cohort_shift
            else:
                factor += self.cohort_shift
            weights = weights * factor
        return weights

    def asks_share(self) -> float:
        """Asks' share of an average player's expected gain, unshifted: near 1 when calls'
        and choices' gains are small or cancel, so a shift confined to asks is nearly
        proportional."""
        gain = RATES * self.gain_weights()
        return float(gain[KIND_OF == 0].sum() / gain.sum())

    def cohort_leak_rate(self) -> float:
        """The cohort's leakage per action."""
        return self.leak if self.cohort_leak is None else self.cohort_leak

    def cohort_mu(self) -> float:
        """The cohort's gain per card-decision: mu, scaled by how much the shift raises the
        expected gain of an average player's events."""
        if not self.cohort_shift:
            return self.mu
        base = float(RATES @ self.gain_weights())
        shifted = float(RATES @ self.gain_weights(shifted=True))
        return self.mu * shifted / base
