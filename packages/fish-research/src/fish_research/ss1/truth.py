"""What each test set's interval should cover (SS1 Simulation Plan, item 1, decided 8 December).

- **The held-out cohort** and **the 1,000-game set**: the claim is about new players, so the
  truth is the population version of the statistic, expected total over expected
  card-decisions (or actions), for new players and new games drawn the same way.
- **The in-population test set**: the claim is about its own players, so the truth is the same
  ratio with their traits held fixed and only the games random: who sits down, how many events
  they have, the game effects and the noise.

Both are ratios of expectations, so only expected values enter: an observation's expected gain
given its player, and the game-level observation's, which by construction brings each game's
expected total to r_pop · N_g (``corpus``). What is left is each seat's trait term, so

    truth_rq1 = r_pop + Σ (u_j + carry · u_prev) · M_j / (games * E[N_g]),
    truth_rq2 = leak + Σ u'_j · A_t(j) / Σ A(j),

with M_j a player's expected trait size and A(j), A_t(j) their expected actions, all of them,
and of the trait's kinds. When traits are independent of who plays (``informative`` 0), the
expected trait term is zero and the population truths are r_pop and leak exactly. Otherwise
they are computed once per setting from many fresh pools of the same size, each playing the
same number of games, from the stream ``POPULATION_KEY``.
"""

from math import ceil
from typing import Final

import numpy as np

from fish_research.ss1.model import (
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
from fish_research.ss1.settings import POPULATION_KEY, Settings, TestSetName

POPULATION_GAMES: Final = 200_000
"""Games simulated for each population truth: enough that its own error is negligible beside a
test set's interval."""

REPLAYS: Final = 50
"""How many test sets' worth of new games the in-population truth averages over."""


def expected_terms(
    settings: Settings,
    u: Floats,
    u2: Floats,
    rates: Floats,
    tables: Ints,
    teams: Ints | None = None,
    pairs: tuple[Floats, Floats] | None = None,
) -> tuple[float, float, float]:
    """For ``tables`` of players with traits ``u``, ``u2`` and expected events ``rates``: the
    summed RQ1 trait term, the expected actions, and the summed RQ2 trait term. With
    ``Settings.influence`` it needs the tables' ``teams``, and the ``pairs`` for that kind."""
    mask = settings.trait_mask
    trait_size = rates @ (np.abs(settings.gain_weights()) * mask)
    seats = tables.ravel()
    before = previous_seat(tables).ravel()
    trait = u[seats] + settings.carry * u[before]
    trait2 = u2[seats]
    if settings.influence:
        if teams is None:
            raise ValueError("influence needs the tables' teams")
        kind, (one, two) = settings.influence_kind, pairs or (None, None)
        trait = trait + settings.influence * others(kind, u, tables, teams, one).ravel()
        trait2 = trait2 + settings.influence * others(kind, u2, tables, teams, two).ravel()
    gain = trait * trait_size[seats]
    actions = rates.sum(axis=1)[seats]
    leak = trait2 * (rates @ mask)[seats]
    return float(gain.sum()), float(actions.sum()), float(leak.sum())


def _ratios(
    settings: Settings,
    r_pop: float,
    games: int,
    terms: tuple[float, float, float],
    leak_pop: float | None = None,
) -> tuple[float, float]:
    gain, actions, leak = terms
    return (
        r_pop + gain / (games * settings.game_length),
        (settings.leak if leak_pop is None else leak_pop) + leak / actions,
    )


def population_truths(settings: Settings, root: int) -> dict[TestSetName, tuple[float, float]]:
    """The cohort's and the 1,000-game set's truths, (RQ1, RQ2): once per setting."""
    exact: dict[TestSetName, tuple[float, float]] = {
        "cohort": (settings.cohort_mu(), settings.cohort_leak_rate()),
        "thousand": (settings.mu, settings.leak),
    }
    if not settings.informative or settings.fresh_players or not settings.noise:
        return exact
    rng = np.random.default_rng(np.random.SeedSequence(root, spawn_key=(POPULATION_KEY,)))
    scale = scales(settings)
    pools: dict[TestSetName, tuple[int, int, float]] = {
        "cohort": (settings.cohort_players, settings.cohort_games, settings.cohort_mu()),
        "thousand": (
            settings.players - settings.cohort_players,
            settings.thousand_games,
            settings.mu,
        ),
    }
    truths: dict[TestSetName, tuple[float, float]] = {}
    for name, (size, games, r_pop) in pools.items():
        totals = np.zeros(3)
        repeats = ceil(POPULATION_GAMES / games)
        is_cohort = np.full(size, name == "cohort")
        for _ in range(repeats):
            z = rng.standard_normal(size)
            u, u2 = draw_traits(settings, z, rng, scale, is_cohort, cohort_scales(settings))
            rates = lean(settings, rng.standard_normal(size), z)
            tables = seat(np.exp(settings.participation * z), games, rng)
            teams, pairs = None, None
            if settings.influence:
                teams = draw_teams(games, rng)
                if settings.influence_kind == "pairs":
                    ones = np.ones(size)
                    pairs = (draw_pairs(size, scale.trait_rq1 * ones, rng),
                             draw_pairs(size, scale.trait_rq2 * ones, rng))  # fmt: skip
            totals += expected_terms(settings, u, u2, rates, tables, teams, pairs)
        gain, actions, leak = (float(t) for t in totals)
        leak_pop = settings.cohort_leak_rate() if name == "cohort" else settings.leak
        truths[name] = _ratios(settings, r_pop, repeats * games, (gain, actions, leak), leak_pop)
    return truths


def in_population_truth(
    settings: Settings, players: Players, test_tables: Ints, rng: np.random.Generator
) -> tuple[float, float]:
    """The in-population test set's truth, (RQ1, RQ2): its players' traits held fixed, with
    ``REPLAYS`` test sets' worth of new games among the same pool. With fresh players no one
    plays twice, so the test set's own tables are the only ones."""
    games = len(test_tables)
    if settings.fresh_players:
        tables = test_tables
    else:
        pool = np.flatnonzero(~players.cohort)
        tables = pool[seat(players.weights[pool], REPLAYS * games, rng)]
    teams = draw_teams(len(tables), rng) if settings.influence else None
    terms = expected_terms(
        settings, players.u, players.u2, players.rates, tables, teams, players.pairs
    )
    return _ratios(settings, settings.mu, len(tables), terms)
