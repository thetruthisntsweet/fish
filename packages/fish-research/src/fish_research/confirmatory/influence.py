"""How much players affect the scores of the others at their table, from the training games (SS1
Shared Tables Plan, subtask 6). By D183 it decides whether the main tests may support a conclusion.

A score is the rate times its denominator d, plus d times (the player's own habit + c times the
others' habits + the game's effect), plus noise whose variance goes with |d|. c is the coefficient.
Who "the others" are makes five kinds, each fitted alone, as in ``ss1.model.others``:

- ``table``, ``teammates``, ``opponents``: the mean habit of those five, two or three people;
- ``opposite``: the teammates' mean less the opponents';
- ``pairs``: the mean of what the player shares with each of the other five. Each two people have
  an effect of their own, which varies as much as a habit does, so only c's size counts.

The fit is by restricted likelihood with normal habits, games and noise. ``upper`` is the upper end
of the 95% profile-likelihood interval: the largest c whose best fit is within half of chi-squared's
95% point of the best of all. If a fit without any habits is that close too, no c can be ruled out
and it is infinite. So it is if c is not ruled out by ``LARGEST``.

No matrix over all scores is made. Within a game the covariance is a small block, and habits link
the games through one matrix over people (and over the pairs who met in more than one game).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from scipy import linalg, optimize, stats

from fish_research.confirmatory.observations import Floats, Ints
from fish_research.confirmatory.shared import SEATS, Tables
from fish_research.ss1.settings import Influence

KINDS: Final[tuple[Influence, ...]] = ("table", "teammates", "opponents", "opposite", "pairs")
DROP: Final = float(stats.chi2.ppf(0.95, 1)) / 2
LARGEST: Final = 10.0
"""A coefficient not ruled out up to here has no upper end."""
TRIED: Final = (0.0, 0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.5, 5.0, LARGEST)
"""Where the profile is looked at before it is refined, on either side of 0."""
LOWEST: Final = -14.0
HIGHEST: Final = 7.0
"""The range of the logarithms of the habits' and games' variances, in units of the noise's."""


@dataclass(frozen=True, slots=True)
class Measured:
    """One kind's coefficient."""

    kind: Influence
    estimate: float
    upper: float


def weights(teams: Ints, kind: Influence) -> Floats:
    """How much of each seat's habit each other seat's score carries, (games, 6 scores, 6 habits),
    for every kind but pairs. ``teams`` is 0 or 1 for each seat, three of each."""
    if teams.shape[1:] != (SEATS,) or not np.isin(teams, (0, 1)).all():
        raise ValueError("each game needs six seats, each on team 0 or 1")
    if (teams.sum(axis=1) != SEATS // 2).any():
        raise ValueError("each game needs three players a team")
    others = ~np.eye(SEATS, dtype=bool)[None]
    same = teams[:, :, None] == teams[:, None, :]
    mates, against = same & others, ~same
    if kind == "table":
        return np.broadcast_to(others / (SEATS - 1), mates.shape).copy()
    if kind == "teammates":
        return mates / 2
    if kind == "opponents":
        return against / 3
    if kind == "opposite":
        return mates / 2 - against / 3
    raise ValueError("pairs have effects of their own and not weights")


class Likelihood:
    """The restricted likelihood of one kind, for scores laid out by table."""

    def __init__(self, t: Tables, teams: Ints, kind: Influence) -> None:
        if teams.shape != t.roster.shape:
            raise ValueError("each game needs a team for each seat")
        if ((t.d == 0) & (t.y != 0)).any():
            raise ValueError("a score without a denominator")
        games, width = t.d.shape
        self.games, self.people = games, int(t.roster.max()) + 1
        root = np.sqrt(np.abs(t.d))
        scale = np.divide(1.0, root, out=np.zeros_like(root), where=root > 0)
        self.scores = int((t.d != 0).sum())
        self.z, self.x = t.y * scale, t.d * scale  # noise of variance 1
        self.squares = (self.x**2).sum(axis=1)
        self.own = np.zeros((games, width, SEATS))
        self.own[:, np.arange(SEATS), np.arange(SEATS)] = self.x[:, :SEATS]
        self.pairs = kind == "pairs"
        self.columns = t.roster
        self.size = self.people
        if self.pairs:
            self._lay_out_pairs(t.roster)
        else:
            self.carried = np.zeros_like(self.own)
            self.carried[:, :SEATS] = self.x[:, :SEATS, None] * weights(teams, kind)

    def _lay_out_pairs(self, roster: Ints) -> None:
        """A pair's effect goes into the matrix over people and pairs if they met in two games or
        more. Otherwise it stays inside its game's block."""
        first, second = np.triu_indices(SEATS, 1)
        low = np.minimum(roster[:, first], roster[:, second])
        high = np.maximum(roster[:, first], roster[:, second])
        _, name, met = np.unique(low * self.people + high, return_inverse=True, return_counts=True)
        name = name.reshape(low.shape)
        again = met[name] > 1
        number = np.cumsum(met > 1) - 1
        shared = np.zeros((self.games, self.own.shape[1], len(first)))
        each = np.arange(len(first))
        shared[:, first, each] = self.x[:, first] / (SEATS - 1)
        shared[:, second, each] = self.x[:, second] / (SEATS - 1)
        # A pair that met once has an empty column, put under the first person: it adds nothing.
        columns = np.where(again, self.people + number[name], 0)
        self.columns = np.concatenate([roster, columns], axis=1)
        self.size = self.people + int((met > 1).sum())
        self.carried = np.concatenate([np.zeros_like(self.own), shared * again[:, None]], axis=2)
        self.own = np.concatenate([self.own, np.zeros_like(shared)], axis=2)
        once = shared * ~again[:, None]
        self.once = once @ once.transpose(0, 2, 1)

    def at(self, c: float, habits: float, game: float) -> float:
        """The log restricted likelihood, without constants, at coefficient ``c`` and at variances
        of the habits and the games in units of the noise's, which is at its best."""
        both = np.concatenate(
            [self.own + c * self.carried, self.x[:, :, None], self.z[:, :, None]], axis=2
        )
        if self.pairs:
            block = np.eye(self.x.shape[1]) + game * self.x[:, :, None] * self.x[:, None, :]
            block += habits * c * c * self.once
            _, logs = np.linalg.slogdet(block)
            inner = both.transpose(0, 2, 1) @ np.linalg.solve(block, both)
        else:
            logs = np.log1p(game * self.squares)
            along = np.einsum("gi,gij->gj", self.x, both)
            less = (game / (1 + game * self.squares))[:, None, None]
            inner = both.transpose(0, 2, 1) @ both - less * along[:, :, None] * along[:, None, :]
        k = self.columns.shape[1]
        ends = inner[:, k:, k:].sum(axis=0)
        det = float(logs.sum())
        if habits > 0:
            places = self.columns[:, :, None] * self.size + self.columns[:, None, :]
            link = np.bincount(places.ravel(), inner[:, :k, :k].ravel(), self.size**2)
            link = np.eye(self.size) + habits * link.reshape(self.size, self.size)
            sides = np.column_stack(
                [np.bincount(self.columns.ravel(), inner[:, :k, k + j].ravel(), self.size)
                 for j in range(2)]
            )  # fmt: skip
            low = linalg.cholesky(link, lower=True, check_finite=False, overwrite_a=True)
            half = linalg.solve_triangular(low, sides, lower=True, check_finite=False)
            ends = ends - habits * half.T @ half
            det += 2 * float(np.log(np.diag(low)).sum())
        left = ends[1, 1] - ends[0, 1] ** 2 / ends[0, 0]
        if left <= 0:
            raise ValueError("the scores leave no noise to measure against")
        return -0.5 * ((self.scores - 1) * float(np.log(left)) + det + float(np.log(ends[0, 0])))


class Profile:
    """The best fit at each coefficient."""

    def __init__(self, likelihood: Likelihood) -> None:
        self.likelihood = likelihood
        found = optimize.minimize_scalar(
            lambda g: -likelihood.at(0.0, 0.0, float(np.exp(g))),
            bounds=(LOWEST, HIGHEST), method="bounded",
        )  # fmt: skip
        self.without = max(-float(found.fun), likelihood.at(0.0, 0.0, 0.0))
        """The best fit without habits. It is open to every coefficient."""
        self._starts = [(-3.0, float(found.x)), (-6.0, float(found.x))]
        self._known: dict[float, float] = {}

    def __call__(self, c: float) -> float:
        if c not in self._known:
            best = self.without
            for start in self._starts:
                found = optimize.minimize(
                    lambda v: -self.likelihood.at(c, float(np.exp(v[0])), float(np.exp(v[1]))),
                    start, method="Nelder-Mead", bounds=[(LOWEST, HIGHEST)] * 2,
                    options={"xatol": 1e-3, "fatol": 1e-5},
                )  # fmt: skip
                if -float(found.fun) > best:
                    best = -float(found.fun)
                    self._starts[0] = (float(found.x[0]), float(found.x[1]))
            self._known[c] = best
        return self._known[c]


def measure(t: Tables, teams: Ints, kind: Influence) -> Measured:
    """The coefficient of ``kind`` and the upper end of its interval."""
    profile = Profile(Likelihood(t, teams, kind))
    grid = sorted({c * sign for c in TRIED for sign in ((1,) if kind == "pairs" else (1, -1))})
    values = [profile(c) for c in grid]
    top = int(np.argmax(values))
    low, high = grid[max(top - 1, 0)], grid[min(top + 1, len(grid) - 1)]
    found = optimize.minimize_scalar(
        lambda c: -profile(float(c)), bounds=(low, high), method="bounded",
        options={"xatol": 1e-3},
    )  # fmt: skip
    estimate, best = grid[top], values[top]
    if -float(found.fun) > best:
        estimate, best = float(found.x), -float(found.fun)
    floor = best - DROP
    if values[-1] >= floor:  # as it always is if a fit without habits is that good
        return Measured(kind, estimate, float("inf"))
    # The last coefficient tried that is not ruled out, and the next, which is.
    inside = max([c for c, v in zip(grid, values, strict=True) if v >= floor] + [estimate])
    outside = min(c for c in grid if c > inside)
    upper = optimize.brentq(  # an upper bound within a thousandth, never short by more
        lambda c: profile(c) - floor, inside, outside, xtol=1e-3, full_output=False
    )
    return Measured(kind, estimate, float(np.asarray(upper)))


def uppers(fits: Sequence[Sequence[Measured]]) -> dict[Influence, float]:
    """What the rule is given for one question: each kind's upper end, the larger one if the
    question has more than one measure (RQ2 has the choice gain and leakage)."""
    if not fits or any(sorted(m.kind for m in fit) != sorted(KINDS) for fit in fits):
        raise ValueError(f"each measure needs each of {KINDS} once")
    return {kind: max(m.upper for fit in fits for m in fit if m.kind == kind) for kind in KINDS}
