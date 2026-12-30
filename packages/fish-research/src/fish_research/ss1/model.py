"""The parts of the simulation that both a corpus and its truths are built from: the scales of
the random effects, the players, and how they are seated."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from fish_research.ss1.settings import KIND_OF, RATES, SEATS, Influence, Settings

type Floats = NDArray[np.float64]
type Ints = NDArray[np.int64]
type Bools = NDArray[np.bool_]


# ---------------------------------------------------------------- scales


@dataclass(frozen=True, slots=True)
class Scales:
    """The standard deviations that turn a setting's shares of variance into numbers."""

    game_rq1: float
    """The game effect per card-decision of size (RQ1)."""
    noise_rq1: float
    """The noise per square root of card-decision of size (RQ1)."""
    trait_rq1: float
    """The player trait per card-decision of size (RQ1)."""
    game_rq2: float
    noise_rq2: float
    trait_rq2: float


def mean_sizes(settings: Settings) -> tuple[float, float, float, float]:
    """An average player observation's RQ1 size, RQ1 trait size, actions and actions of the
    trait's kinds."""
    weights = np.abs(settings.gain_weights())
    mask = settings.trait_mask
    return (
        float(RATES @ weights),
        float(RATES @ (weights * mask)),
        float(RATES.sum()),
        float(RATES @ mask),
    )


def scales(settings: Settings) -> Scales:
    """rho and the game's share are defined at an average observation's size (item 2): there,
    the trait's variance is rho of the total, and the game effect's is ``game_share`` of what is
    left."""
    if not settings.noise:
        return Scales(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    size, trait_size, actions, trait_actions = mean_sizes(settings)
    odds = np.sqrt(settings.rho / (1 - settings.rho))
    gs = settings.game_share
    return Scales(
        game_rq1=settings.rq1_unit_sd * np.sqrt(gs),
        noise_rq1=settings.rq1_unit_sd * np.sqrt((1 - gs) * size),
        trait_rq1=settings.rq1_unit_sd * odds * size / trait_size,
        game_rq2=settings.rq2_unit_sd * np.sqrt(gs),
        noise_rq2=settings.rq2_unit_sd * np.sqrt((1 - gs) * actions),
        trait_rq2=settings.rq2_unit_sd * odds * actions / trait_actions,
    )


# ---------------------------------------------------------------- players and tables


@dataclass(frozen=True, slots=True)
class Players:
    """Every player's lasting characteristics."""

    z: Floats
    """Standardised log activity."""
    weights: Floats
    """Activity weights, exp(participation * z)."""
    cohort: NDArray[np.bool_]
    u: Floats
    """RQ1 trait, in gain per card-decision of trait size."""
    u2: Floats
    """RQ2 trait, in leakage per action of the trait's kinds."""
    rates: Floats
    """Expected events per game in each category, shape (players, 9)."""
    pairs: tuple[Floats, Floats] | None = None
    """What each two players share of their own, for RQ1 and for RQ2 (``draw_pairs``)."""


def lean(settings: Settings, eta: Floats, z: Floats) -> Floats:
    """Each player's expected events per category: ``RATES``, times a lean toward asks
    exp(mix · η - mix²/2) (its inverse for calls and choices, so the mean stays fixed), times
    exp(action_tilt · z - action_tilt²/2) for informative actions."""
    toward = np.exp(settings.mix * eta - settings.mix**2 / 2)
    away = np.exp(-settings.mix * eta - settings.mix**2 / 2)
    by_kind = np.where(KIND_OF[None, :] == 0, toward[:, None], away[:, None])
    tilt = np.exp(settings.action_tilt * z - settings.action_tilt**2 / 2)
    return RATES[None, :] * by_kind * tilt[:, None]


def draw_traits(
    settings: Settings,
    z: Floats,
    rng: np.random.Generator,
    scale: Scales,
    cohort: Bools | None = None,
    cohort_scale: Scales | None = None,
) -> tuple[Floats, Floats]:
    """RQ1 and RQ2 traits, each correlated ``informative`` with the log activity z. With
    ``cohort`` and ``cohort_scale``, the cohort's players take that scale's trait sizes from the
    same draws (``Settings.cohort_rho``)."""
    kappa = settings.informative
    eps = rng.standard_normal((2, len(z)))
    rest = np.sqrt(1 - kappa**2)
    unit1, unit2 = kappa * z + rest * eps[0], kappa * z + rest * eps[1]
    if cohort is None or cohort_scale is None:
        return scale.trait_rq1 * unit1, scale.trait_rq2 * unit2
    return (
        np.where(cohort, cohort_scale.trait_rq1, scale.trait_rq1) * unit1,
        np.where(cohort, cohort_scale.trait_rq2, scale.trait_rq2) * unit2,
    )


def cohort_scales(settings: Settings) -> Scales | None:
    """The scales of the cohort's traits, if ``cohort_rho`` sets them apart."""
    if settings.cohort_rho is None:
        return None
    return scales(settings.with_(rho=settings.cohort_rho))


def seat(weights: Floats, games: int, rng: np.random.Generator) -> Ints:
    """``games`` tables of six distinct players, each drawn in proportion to ``weights``
    without replacement, in the order drawn (Efraimidis and Spirakis, 2006: the six largest
    log(U) / w)."""
    if len(weights) < SEATS:
        raise ValueError("a pool needs at least six players")
    keys = np.log(rng.random((games, len(weights)))) / weights[None, :]
    top = np.argpartition(-keys, SEATS - 1, axis=1)[:, :SEATS]
    order = np.argsort(-np.take_along_axis(keys, top, axis=1), axis=1)
    return np.take_along_axis(top, order, axis=1).astype(np.int64)


def previous_seat(tables: Ints) -> Ints:
    """Each seat's previous seat at its table, the last seat's being the first's."""
    return np.roll(tables, 1, axis=1)


# ---------------------------------------------------------------- what others at a table add


def draw_teams(games: int, rng: np.random.Generator) -> Ints:
    """Each seat's team, 0 or 1, three seats each, shape (games, 6), drawn evenly. The order of a
    table's seats here is the order in which they were drawn, the most active first, so teams by
    seat would put the busiest three together."""
    order = np.argsort(rng.random((games, SEATS)), axis=1)
    return (order >= SEATS // 2).astype(np.int64)


def draw_pairs(players: int, sd: Floats, rng: np.random.Generator) -> Floats:
    """A symmetric table of what each two players share of their own, with a zero diagonal. The
    entry of i and j has standard deviation √(sd_i · sd_j), so a pair's size is a trait's."""
    upper = np.triu(rng.standard_normal((players, players)), 1)
    root = np.sqrt(sd)
    return (upper + upper.T) * root[:, None] * root[None, :]


def others(
    kind: Influence, values: Floats, tables: Ints, teams: Ints, pairs: Floats | None
) -> Floats:
    """What the others at the table add to each seat, before the coefficient, shape (games, 6).
    Never the player's own trait:

    - ``table``: the mean trait of the other five;
    - ``teammates``: of the other two of the team; ``opponents``: of the three opponents;
    - ``opposite``: the teammates' mean less the opponents';
    - ``pairs``: the mean of what the player shares with each of the other five.
    """
    if kind == "pairs":
        if pairs is None:
            raise ValueError("the pairs have not been drawn")
        return pairs[tables[:, :, None], tables[:, None, :]].sum(axis=2) / (SEATS - 1)
    at = values[tables]
    whole = at.sum(axis=1, keepdims=True)
    if kind == "table":
        return (whole - at) / (SEATS - 1)
    second = (at * teams).sum(axis=1, keepdims=True)
    team = np.where(teams == 1, second, whole - second)
    half = SEATS // 2
    mates, against = (team - at) / (half - 1), (whole - team) / half
    if kind == "teammates":
        return mates
    if kind == "opponents":
        return against
    return mates - against
