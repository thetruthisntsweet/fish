"""Simulated games played on evenings (D191; docs/shared-tables.md §7, "Do evenings matter?").

SS1's corpora seat every game from the whole pool. Here a pool plays on evenings, with a given
number of games on each. Not everybody comes to each, and a table is filled from those who came, in
proportion to how much they play. So people of one evening meet each other more often.

**Who comes.** Each person has a standing chance of coming, ``Turnout.rate`` on average. With
``uneven`` above 0 it goes with how much they play. With ``together`` above 0 everybody has one
partner, and the two tend to come on the same evenings. If fewer than six would come, the six
likeliest do.

**What an evening does.** Every score of its games moves by the evening's effect times the score's
size, as a game's own effect moves the scores of that game. ``Size`` gives the effect's variance
as a multiple of the game's own, for RQ1's gain, for people's leakage, and for the positions, which
moves people's leakage and B2's alike. Positions therefore count for H2a's score and cancel in
H2c's difference. People's leakage counts for both.

The two pools share some evenings. An effect of such an evening is either one for both pools or
one for each.

D189's stress setting was simpler: ten games in a row were an evening, whoever played, and the part
of a game's gain that no player carries was left out. Here it is moved too.

Group k's draws for evenings have a stream of their own, and do not depend on the sizes.
"""

from dataclasses import dataclass, replace
from typing import Final

import numpy as np
from scipy import stats

from fish_research.confirmatory.observations import Floats, Ints
from fish_research.ss1.corpus import VALIDATION, Corpus, draw_pools, streams
from fish_research.ss1.model import scales, seat
from fish_research.ss1.settings import PARTICIPATION, SEATS, Settings

WHO: Final = 1
EFFECTS: Final = 2
"""The two streams of a group's evenings, after its root, its number and ``STREAM``."""
STREAM: Final = 191
NO_EVENING: Final = -1


@dataclass(frozen=True, slots=True)
class Calendar:
    """How many games each pool plays on each of its evenings. The first ``shared`` evenings of
    both are the same ones."""

    cohort: tuple[int, ...]
    others: tuple[int, ...]
    shared: int

    def __post_init__(self) -> None:
        if not self.cohort or not self.others or min(*self.cohort, *self.others) < 1:
            raise ValueError("each pool needs evenings, and each evening a game")
        if not 0 <= self.shared <= min(len(self.cohort), len(self.others)):
            raise ValueError("the pools cannot share more evenings than they have")

    @property
    def evenings(self) -> int:
        return len(self.cohort) + len(self.others) - self.shared


@dataclass(frozen=True, slots=True)
class Turnout:
    """Who comes. ``rate`` is the average share of a pool that comes to an evening; ``uneven`` how
    much coming goes with playing much; ``together`` how alike two partners' evenings are, 0 to
    1."""

    rate: float = 0.5
    uneven: float = 0.0
    together: float = 0.0

    def __post_init__(self) -> None:
        if not 0 < self.rate < 1 or self.uneven < 0 or not 0 <= self.together <= 1:
            raise ValueError("a rate is between 0 and 1, and the others are not negative")


@dataclass(frozen=True, slots=True)
class Size:
    """Variances of the evening's effects, as multiples of those of a game's own."""

    gain: float = 0.0
    leak: float = 0.0
    position: float = 0.0

    def __post_init__(self) -> None:
        if min(self.gain, self.leak, self.position) < 0:
            raise ValueError("a variance is not negative")


@dataclass(frozen=True, slots=True)
class Played:
    """A group's tables and evenings, in the order of ``generate``'s games."""

    tables: Ints
    evening: Ints
    """Each game's evening, or ``NO_EVENING`` for the thousand extra games."""


def coming(z: Floats, evenings: int, turnout: Turnout, rng: np.random.Generator) -> np.ndarray:
    """Who of a pool comes to each evening, (evenings, people). ``z`` is each person's
    standardised log activity."""
    people = len(z)
    own = rng.standard_normal((evenings, people))
    shared = rng.standard_normal((evenings, (people + 1) // 2))
    partner = np.empty(people, dtype=np.int64)
    partner[rng.permutation(people)] = np.arange(people) // 2
    wish = np.sqrt(turnout.together) * shared[:, partner] + np.sqrt(1 - turnout.together) * own
    wish = (turnout.uneven * z + wish) / np.sqrt(1 + turnout.uneven**2)
    sixth = np.sort(wish, axis=1)[:, -SEATS][:, None]
    return wish >= np.minimum(stats.norm.ppf(1 - turnout.rate), sixth)


def play(settings: Settings, base: int, k: int, calendar: Calendar, turnout: Turnout) -> Played:
    """Group ``k``'s tables, for ``generate``'s ``seated``."""
    if (sum(calendar.cohort), sum(calendar.others)) != (
        settings.cohort_games,
        settings.other_games,
    ):
        raise ValueError("the calendar's games are not the setting's")
    cohort, z = draw_pools(settings, streams(base, k)[PARTICIPATION])
    weights = np.exp(settings.participation * z)
    rng = np.random.default_rng([base, k, STREAM, WHO])
    ours, rest = np.flatnonzero(cohort), np.flatnonzero(~cohort)
    later = np.arange(len(calendar.cohort), calendar.evenings)
    tables, evening = [], []
    for pool, games, numbers in (
        (ours, calendar.cohort, np.arange(len(calendar.cohort))),
        (rest, calendar.others, np.concatenate([np.arange(calendar.shared), later])),
    ):
        came = coming(z[pool], len(games), turnout, rng)
        for who, count in zip(came, games, strict=True):
            there = pool[who]
            tables.append(there[seat(weights[there], count, rng)])
        evening.append(np.repeat(numbers, games))
    tables.append(rest[seat(weights[rest], settings.thousand_games, rng)])
    evening.append(np.full(settings.thousand_games, NO_EVENING))
    return Played(np.concatenate(tables), np.concatenate(evening))


def moved(
    corpus: Corpus,
    played: Played,
    base: int,
    k: int,
    cohort: Size,
    others: Size,
    *,
    one_effect: bool = True,
) -> Corpus:
    """``corpus``, made from ``played``'s tables as corpus ``k`` of root ``base``, with evenings
    that matter: as much as ``cohort`` for the held-out group and ``others`` for the rest. An
    evening that both play on has one draw for both, unless ``one_effect`` is false."""
    s = corpus.settings
    if not np.array_equal(corpus.tables, played.tables):
        raise ValueError("the corpus was not made from these tables")
    if s.shift_by_kind:
        raise ValueError("the game's own part is not known if only asks shift")
    evenings = int(played.evening.max()) + 1
    rng = np.random.default_rng([base, k, STREAM, EFFECTS])
    draws = rng.standard_normal((2, 3, evenings))  # pools, kinds of effect, evenings
    if one_effect:  # the held-out group's changes, so that the training games stay as they are
        draws[0] = draws[1]
    at = np.zeros((3, len(played.evening)))
    some = played.evening != NO_EVENING
    first = np.arange(len(some)) < s.cohort_games
    for pool, size in enumerate((cohort, others)):
        mine = some & (first if pool == 0 else ~first)
        root = np.sqrt([size.gain, size.leak, size.position])[:, None]
        at[:, mine] = root * draws[pool][:, played.evening[mine]]
    sd = scales(s)
    gain, leak, position = at[0] * sd.game_rq1, at[1] * sd.game_rq2, at[2] * sd.game_rq2

    weights = s.gain_weights()
    added = np.repeat(gain, SEATS)[:, None] * corpus.counts * np.abs(weights)[None, :]
    carried = (corpus.counts @ weights).reshape(-1, SEATS).sum(axis=1)
    by_game = gain * np.abs(corpus.game_cards - carried)
    actions = corpus.obs_actions
    obs_gain, game_gain = corpus.obs_gain + added.sum(axis=1), corpus.game_gain + by_game

    # The validation split's estimates, from its scores as they are now.
    chosen = corpus.game_split == VALIDATION
    rows = np.repeat(chosen, SEATS)
    exposure = corpus.exposure + added[rows].sum(axis=0) / corpus.counts[rows].sum(axis=0)
    total = obs_gain.reshape(-1, SEATS)[chosen].sum(axis=1) + game_gain[chosen]
    cards = corpus.game_cards[chosen]
    r_val = float(total.sum() / cards.sum())
    scores = (total - r_val * cards) / cards.sum()
    n = len(cards)
    b2 = corpus.obs_b2
    return replace(
        corpus,
        obs_gain=obs_gain,
        game_gain=game_gain,
        obs_leak=corpus.obs_leak + np.repeat(leak + position, SEATS) * actions,
        obs_b2=None if b2 is None else b2 + np.repeat(position, SEATS) * actions,
        exposure=exposure,
        r_val=r_val,
        r_val_se=float(np.sqrt(n / (n - 1) * (scores**2).sum())),
    )
