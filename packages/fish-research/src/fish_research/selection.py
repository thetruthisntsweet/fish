"""How far a result moves when the games or people that drop out differ (MMA9;
docs/selection.md §4 to §6).

Leaving games out, and letting some people count more than others, are both weights. For any
weights w, the weighted mean of x less its plain mean is

    corr(w, x) · sd(x) · cv(w),

exactly, with sd and cv over the same items. Dropping a share d of the items is the weight 1 or
0, whose cv is sqrt(d / (1 - d)).

``contrast`` is H1b's: the gain per card late in a game less the gain early in it, over all the
games or only those that reach the late stage.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from math import sqrt
from statistics import NormalDist
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fish_research.features import Table, deduced
from fish_research.l1score import STAGES
from fish_research.ss1.corpus import TestSet
from fish_rules.cards import CARDS, Card, Hand, Seat

type Floats = NDArray[np.float64]

EARLY: Final = 0
LATE: Final = 2
"""H1b's two stages, as places in ``STAGES``: 37 or more cards in play, and 18 or fewer."""


def shift(correlation: float, sd: float, cv: float) -> float:
    """The weighted mean less the plain mean."""
    return correlation * sd * cv


def dropping_cv(share: float) -> float:
    """The cv of the weights that drop ``share`` of the items and keep the rest."""
    if not 0 <= share < 1:
        raise ValueError(f"the share dropped is in [0, 1), got {share}")
    return sqrt(share / (1 - share))


def worst_correlation(share: float) -> float:
    """The largest correlation dropping ``share`` of normally spread items can have with them:
    every item above a cut-off goes."""
    if share == 0:
        return 0.0
    normal = NormalDist()
    return normal.pdf(normal.inv_cdf(1 - share)) / sqrt(share * (1 - share))


@dataclass(frozen=True, slots=True)
class Weighted:
    """One test set's two answers, for RQ1 (per card) and RQ2 (per action)."""

    by_event: tuple[float, float]
    """Every card or action counts the same: the planned estimates."""
    by_person: tuple[float, float]
    """Every person counts about the same: each of their games weighs 1 / their games."""


def both_weightings(test: TestSet, fallback: bool = False) -> Weighted:
    """The planned estimates, and the player observations' ratios with each person's games
    weighed 1 / their games. RQ1's second one leaves out the game-level observation, which
    belongs to nobody; ``fallback`` takes the fallback shares, as the planned interval does
    where the gain is too small to share out (docs/ss1.md §1)."""
    each = 1 / np.bincount(test.obs_player)[test.obs_player]
    share = test.obs_share_fallback if fallback else test.obs_share
    return Weighted(
        (test.ratio_rq1, test.ratio_rq2),
        (
            float(each @ test.obs_gain / (each @ share)),
            float(each @ test.obs_leak / (each @ test.obs_actions)),
        ),
    )


@dataclass(frozen=True, slots=True)
class Position:
    """One seat at one event: its game, the stage, how many cards were scored, and in bits over
    them the gain and B2's loss."""

    game: int
    stage: int
    cards: int
    gain: float
    loss: float


def scored(table: Table, seen: int, seat: Seat, hand: Hand) -> tuple[Card, ...]:
    """The cards RQ1 scores ``seat`` on after ``seen`` events, as ``features.scored_cards`` has
    them, without working out the chances: in play, not in the hand, no public place. A card the
    seat has privately placed counts, with nothing to gain on it."""
    public = deduced(table, seen, seat, None)
    return tuple(card for card in CARDS if len(public.possible(card)) > 1 and card not in hand)


def stage_of(in_play: int) -> int:
    return next(i for i, (low, high) in enumerate(STAGES) if low <= in_play <= high)


def _per_game(rows: Sequence[Position], stage: int, games: Sequence[int]) -> Floats:
    """For each game, its gain, loss and cards at ``stage``."""
    place = {game: i for i, game in enumerate(games)}
    out = np.zeros((len(games), 3))
    for row in rows:
        if row.stage == stage and row.game in place:
            out[place[row.game]] += (row.gain, row.loss, row.cards)
    return out


def reaches_late(rows: Sequence[Position]) -> set[int]:
    return {row.game for row in rows if row.stage == LATE}


def interval(values: Floats) -> tuple[float, float]:
    low, high = np.quantile(values, [0.025, 0.975])
    return float(low), float(high)


@dataclass(frozen=True, slots=True)
class Estimate:
    value: float
    low: float
    high: float


def _ratio(sums: Floats, column: int) -> Floats:
    return sums[..., column] / sums[..., 2]


def by_stage(
    rows: Sequence[Position], games: Sequence[int], stage: int, seed: int, resamples: int = 10_000
) -> tuple[Estimate, Estimate]:
    """Gain and B2's loss per card at ``stage`` over ``games``, resampling games."""
    each = _per_game(rows, stage, games)
    picks = np.random.default_rng(seed).integers(0, len(games), size=(resamples, len(games)))
    drawn = each[picks].sum(axis=1)
    drawn = drawn[drawn[:, 2] > 0]
    total = each.sum(axis=0)
    if not total[2]:
        raise ValueError("no card is scored at this stage: score more games")
    gain, loss = (Estimate(float(_ratio(total, c)), *interval(_ratio(drawn, c))) for c in (0, 1))
    return gain, loss


def contrast(
    rows: Sequence[Position], games: Sequence[int], seed: int, resamples: int = 10_000
) -> Estimate:
    """H1b's: gain per card late less gain per card early, over ``games``, resampling games."""
    early, late = _per_game(rows, EARLY, games), _per_game(rows, LATE, games)
    picks = np.random.default_rng(seed).integers(0, len(games), size=(resamples, len(games)))
    if not early[:, 2].any() or not late[:, 2].any():
        raise ValueError("no card is scored at one of the stages: score more games")
    a, b = early[picks].sum(axis=1), late[picks].sum(axis=1)
    usable = (a[:, 2] > 0) & (b[:, 2] > 0)
    value = float(_ratio(late.sum(axis=0), 0) - _ratio(early.sum(axis=0), 0))
    return Estimate(value, *interval(_ratio(b[usable], 0) - _ratio(a[usable], 0)))
