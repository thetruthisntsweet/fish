"""A simulated corpus, its test sets, and the shares each observation carries.

``generate(settings, root, k)`` builds corpus ``k`` of a setting from the root seed. Its
random draws come from separate streams, one per part (``settings.PARTICIPATION`` to
``settings.TRUTH``), each ``np.random.default_rng(np.random.SeedSequence(root,
spawn_key=(k, part)))``. A setting that changes one part, such as the cohort's shift, leaves
the draws of the others unchanged, so corpus ``k`` is paired across settings that share the
root seed (SS1 Simulation Plan, item 4).

**Who plays.** Each player has an activity weight exp(participation * z), z standard normal.
15% of players form the held-out cohort. Each game seats six distinct players of one pool,
drawn in proportion to their weights without replacement (Efraimidis and Spirakis's keys,
so all games are drawn at once); their order is the seat order. The cohort's games are the
cohort test set. The other pool's games are split by game into train, validation and
in-population test; a separate 1,000-game test set is drawn from the same pool.

**What an observation holds.** Player observation (g, j) has counts a_c of its events in each
category (Poisson, at ``RATES`` times the player's lean toward asks). Its RQ1 gain, category
by category, is

    G_c = μ_pop · w_c · a_c + (t_c (u_j + carry · u_prev) + v_g) · |w_c| a_c + e_c,

with w the category's gain weight (``Settings.gain_weights``, shifted for the cohort), t_c 1
where the trait shows, u_prev the trait of the seat before, v_g the game effect, and Var e_c
proportional to the size |w_c| a_c. The game-level observation takes the rest of the game's
card-decisions N_g: its gain has mean r_pop · (N_g - Σ_j n_true(g, j)), so each game's total
has mean r_pop · N_g whatever the shares (item 2). RQ2's observation is its actions A = Σ a_c
and their leakage L = A · (leak + v'_g) + u'_j · A_t + e', A_t its actions of the trait's
kinds. With ``Settings.influence`` c, both u_j and u'_j gain c times what the others at the table
add (``model.others``), from a stream of its own.

**The shares** (item 2). Each category's exposure x̂_c, its mean gain per event, and r_val,
the gain per card-decision, are estimated on the validation split, never set to their true
values. A player observation's share is n(g, j) = Σ_c a_c x̂_c / r_val; the fallback's is its
card-decisions Σ_c a_c c_c R_c, scaled within the test set to the test set's card-decisions.
The game-level observation takes the remainder N_g - Σ_j n(g, j), which can be negative.
"""

from dataclasses import dataclass
from typing import Final

import numpy as np

from fish_research.ss1.model import (
    Bools,
    Floats,
    Ints,
    Players,
    cohort_scales,
    draw_pairs,
    draw_teams,
    draw_traits,
    lean,
    others,
    previous_seat,
    scales,
    seat,
)
from fish_research.ss1.settings import (
    B2,
    DECISIONS,
    EVENT_MIX,
    GAME_EFFECTS,
    INFLUENCE,
    MATCHMAKING,
    NOISE,
    PARTICIPATION,
    PARTS,
    RATES,
    SEATS,
    TRAITS,
    TRUTH,
    Settings,
    TestSetName,
)
from fish_research.ss1.truth import in_population_truth, population_truths

TEST_SETS: Final[tuple[TestSetName, ...]] = ("cohort", "in_population", "thousand")

TRAIN: Final = 0
VALIDATION: Final = 1
IN_POPULATION: Final = 2
COHORT: Final = 3
THOUSAND: Final = 4
SPLIT_OF: Final[dict[TestSetName, int]] = {
    "cohort": COHORT,
    "in_population": IN_POPULATION,
    "thousand": THOUSAND,
}


def streams(root: int, k: int) -> list[np.random.Generator]:
    """Corpus ``k``'s streams, one per part, in the fixed order. Build them once and pass them
    on: every call of ``SeedSequence.spawn`` would hand out new ones."""
    return [
        np.random.default_rng(np.random.SeedSequence(root, spawn_key=(k, part)))
        for part in range(PARTS)
    ]


# ---------------------------------------------------------------- the corpus


@dataclass(frozen=True, slots=True)
class TestSet:
    """One test set, as the interval methods see it: observations re-indexed from 0."""

    __test__ = False  # not a pytest class

    name: TestSetName
    game_cards: Floats
    """N_g, each game's card-decisions."""
    game_gain: Floats
    """The game-level observation's gain."""
    obs_game: Ints
    """Each player observation's game, 0 to games - 1."""
    obs_player: Ints
    """Each player observation's player, 0 to players - 1."""
    obs_gain: Floats
    obs_share: Floats
    """The share n(g, j) from the validation split's exposures."""
    obs_share_fallback: Floats
    """The fallback share, from card-decisions only, scaled to this test set."""
    obs_actions: Floats
    obs_leak: Floats
    truth_rq1: float
    truth_rq2: float
    obs_b2: Floats | None = None
    """B2's expected leakage at each observation's actions (``Settings.b2_leak``), or None."""
    truth_h2c: float | None = None
    """H2c's truth: human leakage less B2's, per action."""

    @property
    def games(self) -> int:
        return len(self.game_cards)

    @property
    def players(self) -> int:
        """Distinct players, recorded with every result (item 7)."""
        return int(self.obs_player.max()) + 1

    def game_share(self, fallback: bool = False) -> Floats:
        """The game-level observations' shares: each game's card-decisions less its players'
        shares, so each game's shares sum to N_g."""
        shares = self.obs_share_fallback if fallback else self.obs_share
        return self.game_cards - np.bincount(self.obs_game, shares, minlength=self.games)

    @property
    def ratio_rq1(self) -> float:
        """The statistic: total gain over total card-decisions."""
        return float((self.obs_gain.sum() + self.game_gain.sum()) / self.game_cards.sum())

    @property
    def ratio_rq2(self) -> float:
        return float(self.obs_leak.sum() / self.obs_actions.sum())


@dataclass(frozen=True, slots=True)
class Corpus:
    """One simulated corpus: every game of both pools, with the validation split's
    estimates."""

    settings: Settings
    players: Players
    game_split: Ints
    """Each game's part: ``TRAIN`` to ``THOUSAND``."""
    tables: Ints
    """Each game's six players, in seat order, shape (games, 6)."""
    game_cards: Floats
    game_gain: Floats
    counts: Floats
    """Each player observation's events per category, shape (games * 6, 9), game-major."""
    obs_gain: Floats
    obs_actions: Floats
    obs_leak: Floats
    exposure: Floats
    """x̂_c: each category's mean gain per event on the validation split."""
    r_val: float
    """The validation split's gain per card-decision."""
    r_val_se: float
    """Its game-level standard error."""
    truths: dict[TestSetName, tuple[float, float]]
    obs_b2: Floats | None = None
    """B2's expected leakage at each player observation's actions, or None."""

    @property
    def uses_fallback(self) -> bool:
        """Whether r_val's 95% interval includes zero, so the fallback shares apply (item 2)."""
        return abs(self.r_val) <= 1.96 * self.r_val_se

    @property
    def obs_share(self) -> Floats:
        return self.counts @ self.exposure / self.r_val

    def test_set(self, name: TestSetName) -> TestSet:
        games = np.flatnonzero(self.game_split == SPLIT_OF[name])
        rows = (games[:, None] * SEATS + np.arange(SEATS)[None, :]).ravel()
        players = self.tables[games].ravel()
        _, obs_player = np.unique(players, return_inverse=True)
        cards = self.game_cards[games]
        decisions = self.counts[rows] @ DECISIONS
        truth_rq1, truth_rq2 = self.truths[name]
        b2 = self.settings.b2_leak
        return TestSet(
            name=name,
            game_cards=cards,
            game_gain=self.game_gain[games],
            obs_game=np.repeat(np.arange(len(games)), SEATS),
            obs_player=obs_player.astype(np.int64),
            obs_gain=self.obs_gain[rows],
            obs_share=self.obs_share[rows],
            obs_share_fallback=decisions * cards.sum() / decisions.sum(),
            obs_actions=self.obs_actions[rows],
            obs_leak=self.obs_leak[rows],
            truth_rq1=truth_rq1,
            truth_rq2=truth_rq2,
            obs_b2=None if self.obs_b2 is None else self.obs_b2[rows],
            truth_h2c=None if b2 is None else truth_rq2 - b2,
        )


def _split_sizes(settings: Settings) -> tuple[int, int, int]:
    train = round(settings.other_games * settings.split[0])
    validation = round(settings.other_games * settings.split[1])
    return train, validation, settings.other_games - train - validation


def draw_pools(settings: Settings, rng: np.random.Generator) -> tuple[Bools, Floats]:
    """Who is in the held-out cohort, and each player's standardised log activity, from a new
    ``PARTICIPATION`` stream. For settings whose players come back."""
    cohort = np.zeros(settings.players, dtype=np.bool_)
    cohort[rng.permutation(settings.players)[: settings.cohort_players]] = True
    return cohort, rng.standard_normal(settings.players)


def generate(
    settings: Settings,
    root: int,
    k: int,
    population: dict[TestSetName, tuple[float, float]] | None = None,
    seated: Ints | None = None,
) -> Corpus:
    """Corpus ``k`` of ``settings`` from ``root``. ``population`` is the setting's population
    truths (``truth.population_truths``), computed once per setting; if None, they are
    computed here. ``seated`` gives every game's table, the cohort's games first, then the others',
    then the thousand, in place of drawing them (``ss1x.nights``)."""
    rng = streams(root, k)
    scale = scales(settings)
    if seated is not None and (settings.fresh_players or len(seated) != settings.cohort_games
                               + settings.other_games + settings.thousand_games):  # fmt: skip
        raise ValueError("the tables given are not this setting's games")

    # Participation: who is in which pool, and how active.
    cohort_games, other_games, thousand = (
        settings.cohort_games,
        settings.other_games,
        settings.thousand_games,
    )
    total_games = cohort_games + other_games + thousand
    if settings.fresh_players:
        n_players = SEATS * total_games
        cohort = np.zeros(n_players, dtype=np.bool_)
        cohort[: SEATS * cohort_games] = True
        z = rng[PARTICIPATION].standard_normal(n_players)
    else:
        n_players = settings.players
        cohort, z = draw_pools(settings, rng[PARTICIPATION])
    weights = np.exp(settings.participation * z)

    # Matchmaking: six seats a game, then the other pool's split by game.
    if settings.fresh_players:
        tables = np.arange(n_players, dtype=np.int64).reshape(total_games, SEATS)
    elif seated is not None:
        tables = seated
    else:
        cohort_ids = np.flatnonzero(cohort)
        other_ids = np.flatnonzero(~cohort)
        tables = np.concatenate(
            [
                cohort_ids[seat(weights[cohort_ids], cohort_games, rng[MATCHMAKING])],
                other_ids[seat(weights[other_ids], other_games, rng[MATCHMAKING])],
                other_ids[seat(weights[other_ids], thousand, rng[MATCHMAKING])],
            ]
        )
    train, validation, _ = _split_sizes(settings)
    other_split = np.full(other_games, IN_POPULATION, dtype=np.int64)
    order = rng[MATCHMAKING].permutation(other_games)
    other_split[order[:train]] = TRAIN
    other_split[order[train : train + validation]] = VALIDATION
    game_split = np.concatenate(
        [
            np.full(cohort_games, COHORT, dtype=np.int64),
            other_split,
            np.full(thousand, THOUSAND, dtype=np.int64),
        ]
    )

    # Traits.
    u, u2 = draw_traits(settings, z, rng[TRAITS], scale, cohort, cohort_scales(settings))

    # Game effects: length and the two effects.
    sigma = np.sqrt(np.log(1 + settings.game_length_cv**2))
    cards = settings.game_length * np.exp(
        sigma * rng[GAME_EFFECTS].standard_normal(total_games) - sigma**2 / 2
    )
    v = scale.game_rq1 * rng[GAME_EFFECTS].standard_normal(total_games)
    v2 = scale.game_rq2 * rng[GAME_EFFECTS].standard_normal(total_games)

    # Event mix: each player's lean, then each observation's events.
    eta = rng[EVENT_MIX].standard_normal(n_players)
    rates = lean(settings, eta, z)
    pairs = None
    if settings.influence and settings.influence_kind == "pairs":
        own = cohort_scales(settings) or scale
        sd1 = np.where(cohort, own.trait_rq1, scale.trait_rq1)
        sd2 = np.where(cohort, own.trait_rq2, scale.trait_rq2)
        pairs = (draw_pairs(n_players, sd1, rng[INFLUENCE]),
                 draw_pairs(n_players, sd2, rng[INFLUENCE]))  # fmt: skip
    players = Players(z=z, weights=weights, cohort=cohort, u=u, u2=u2, rates=rates, pairs=pairs)
    obs_player = tables.ravel()
    counts = rng[EVENT_MIX].poisson(rates[obs_player]).astype(np.float64)

    # Gains, category by category.
    noise = rng[NOISE].standard_normal((len(obs_player), len(RATES)))
    noise_game = rng[NOISE].standard_normal(total_games)
    noise_leak = rng[NOISE].standard_normal(len(obs_player))

    obs_game = np.repeat(np.arange(total_games), SEATS)
    in_cohort = cohort[obs_player]
    weight = np.where(
        in_cohort[:, None],
        settings.gain_weights(shifted=True)[None, :],
        settings.gain_weights()[None, :],
    )
    r_pop_obs = np.where(in_cohort, settings.cohort_mu(), settings.mu)
    size = counts * np.abs(settings.gain_weights())[None, :]
    trait = u[obs_player] + settings.carry * u[previous_seat(tables).ravel()]
    trait2 = u2[obs_player]
    if settings.influence:
        teams = draw_teams(total_games, rng[INFLUENCE])
        kind, (one, two) = settings.influence_kind, pairs or (None, None)
        trait = trait + settings.influence * others(kind, u, tables, teams, one).ravel()
        trait2 = trait2 + settings.influence * others(kind, u2, tables, teams, two).ravel()
    by_category = (
        settings.mu * weight * counts
        + (trait[:, None] * settings.trait_mask[None, :] + v[obs_game][:, None]) * size
        + scale.noise_rq1 * np.sqrt(size) * noise
    )
    obs_gain = by_category.sum(axis=1)

    # An observation's true share: its expected gain over its pool's rate. A cohort whose rate
    # is zero (H1a's null, cohort_shift -1) takes the limit, its unshifted expected gain over mu.
    n_true = np.divide(
        settings.mu * (counts * weight).sum(axis=1),
        r_pop_obs,
        out=(counts * settings.gain_weights()[None, :]).sum(axis=1),
        where=r_pop_obs != 0,
    )
    remainder = cards - np.bincount(obs_game, n_true, minlength=total_games)
    r_pop_game = np.where(game_split == COHORT, settings.cohort_mu(), settings.mu)
    size_game = np.abs(remainder)
    game_gain = (
        r_pop_game * remainder + v * size_game + scale.noise_rq1 * np.sqrt(size_game) * noise_game
    )

    actions = counts.sum(axis=1)
    trait_actions = counts @ settings.trait_mask
    leak_rate = np.where(in_cohort, settings.cohort_leak_rate(), settings.leak)
    obs_leak = (
        actions * (leak_rate + v2[obs_game])
        + trait2 * trait_actions
        + scale.noise_rq2 * np.sqrt(actions) * noise_leak
    )
    obs_b2 = None
    if settings.b2_leak is not None:
        noise_b2 = rng[B2].standard_normal(len(obs_player))
        obs_b2 = (
            actions * (settings.b2_leak + v2[obs_game])
            + settings.b2_noise * scale.noise_rq2 * np.sqrt(actions) * noise_b2
        )

    # The validation split's estimates.
    val_games = game_split == VALIDATION
    val_obs = val_games[obs_game]
    exposure = by_category[val_obs].sum(axis=0) / counts[val_obs].sum(axis=0)
    per_game = np.bincount(obs_game[val_obs], obs_gain[val_obs], minlength=total_games)
    val_total = (per_game + game_gain)[val_games]
    val_cards = cards[val_games]
    r_val = float(val_total.sum() / val_cards.sum())
    scores = (val_total - r_val * val_cards) / val_cards.sum()
    n_val = len(val_cards)
    r_val_se = float(np.sqrt(n_val / (n_val - 1) * (scores**2).sum()))

    truths = dict(population if population is not None else population_truths(settings, root))
    truths["in_population"] = in_population_truth(
        settings, players, tables[game_split == IN_POPULATION], rng[TRUTH]
    )
    return Corpus(
        settings=settings,
        players=players,
        game_split=game_split,
        tables=tables,
        game_cards=cards,
        game_gain=game_gain,
        counts=counts,
        obs_gain=obs_gain,
        obs_actions=actions,
        obs_leak=obs_leak,
        exposure=exposure,
        r_val=r_val,
        r_val_se=r_val_se,
        truths=truths,
        obs_b2=obs_b2,
    )
