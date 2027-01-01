"""How much players affect the scores of the others at their table, from the training games (SS1
Shared Tables Plan, subtask 6). **Not used:** it failed the mark fixed for it (``ss1x.measuring``,
D189), and since D190 the main tests do not need it. It is kept as what was tried.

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
TRIED_PAIRS: Final = (0.0, 0.5, 1.0, 2.0, 3.0, 5.0, LARGEST)
"""For pairs, whose profile is flatter, and whose fits take fifty times as long."""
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
    """The best fit at each coefficient. Each fit starts from that of the nearest coefficient on
    the way to 0, where the search begins from two places."""

    def __init__(self, likelihood: Likelihood) -> None:
        self.likelihood = likelihood
        found = optimize.minimize_scalar(
            lambda g: -likelihood.at(0.0, 0.0, float(np.exp(g))),
            bounds=(LOWEST, HIGHEST), method="bounded", options={"xatol": 0.01},
        )  # fmt: skip
        self.without = max(-float(found.fun), likelihood.at(0.0, 0.0, 0.0))
        """The best fit without habits. It is open to every coefficient."""
        game = float(found.x)
        fits = [self._fit(0.0, (start, game)) for start in (-3.0, -6.0)]
        self._known = {0.0: max(fits)}

    def _fit(self, c: float, start: tuple[float, float]) -> tuple[float, tuple[float, float]]:
        """The best likelihood near ``start``, good to a few thousandths, and where it is."""
        x, y = start
        found = optimize.minimize(
            lambda v: -self.likelihood.at(c, float(np.exp(v[0])), float(np.exp(v[1]))),
            start, method="Nelder-Mead", bounds=[(LOWEST, HIGHEST)] * 2,
            options={"xatol": 0.03, "fatol": 1e-3,
                     "initial_simplex": [(x, y), (x - 0.4, y), (x, y - 0.3)]},
        )  # fmt: skip
        return -float(found.fun), (float(found.x[0]), float(found.x[1]))

    def __call__(self, c: float) -> float:
        if c not in self._known:
            inner = [k for k in self._known if k == 0 or (k * c > 0 and abs(k) < abs(c))]
            near = max(inner, key=abs)
            self._known[c] = self._fit(c, self._known[near][1])
        return max(self._known[c][0], self.without)


def _grid(kind: Influence) -> list[float]:
    """The coefficients to look at first, in order. Only the size of pairs' counts."""
    if kind == "pairs":
        return list(TRIED_PAIRS)
    return sorted({c * sign for sign in (1, -1) for c in TRIED})


def measure(t: Tables, teams: Ints, kind: Influence) -> Measured:
    """The coefficient of ``kind`` and the upper end of its interval."""
    profile = Profile(Likelihood(t, teams, kind))
    grid = _grid(kind)
    values = {c: profile(c) for c in sorted(grid, key=abs)}
    top = max(grid, key=lambda c: values[c])
    at = grid.index(top)
    found = optimize.minimize_scalar(
        lambda c: -profile(float(c)), method="bounded", options={"xatol": 0.01},
        bounds=(grid[max(at - 1, 0)], grid[min(at + 1, len(grid) - 1)]),
    )  # fmt: skip
    estimate, best = top, values[top]
    if -float(found.fun) > best:
        estimate, best = float(found.x), -float(found.fun)
    floor = best - DROP
    if values[LARGEST] >= floor:  # as it always is if a fit without habits is that good
        return Measured(kind, estimate, float("inf"))
    # The last coefficient tried that is not ruled out, and the next, which is.
    inside = max([c for c in grid if values[c] >= floor] + [estimate])
    outside = min(c for c in grid if c > inside)
    upper = optimize.brentq(lambda c: profile(c) - floor, inside, outside, xtol=2e-3)
    return Measured(kind, estimate, float(np.asarray(upper)))


def lead(t: Tables, teams: Ints, kind: Influence, end: float) -> float:
    """How much better the best fit of all is than the best with a coefficient of ``end`` or more,
    in log likelihood. It is above ``DROP`` just when ``measure``'s upper end is below ``end``, so
    it says what an interval of any other level would have said too."""
    profile = Profile(Likelihood(t, teams, kind))
    grid = sorted({*_grid(kind), end})
    values = {c: profile(c) for c in sorted(grid, key=abs)}

    def best(points: list[float]) -> float:
        """The highest of ``points``, and between the highest and the two beside it."""
        at = max(range(len(points)), key=lambda i: values[points[i]])
        top = values[points[at]]
        if at == 0 and profile(points[0] + 0.05) <= top:
            return top  # it falls from the first point on
        found = optimize.minimize_scalar(
            lambda c: -profile(float(c)), method="bounded", options={"xatol": 0.03},
            bounds=(points[max(at - 1, 0)], points[min(at + 1, len(points) - 1)]),
        )  # fmt: skip
        return max(top, -float(found.fun))

    beyond = best([c for c in grid if c >= end])
    return max(best(grid), beyond) - beyond  # every fit made for one is there for the other


def uppers(fits: Sequence[Sequence[Measured]]) -> dict[Influence, float]:
    """What the rule is given for one question: each kind's upper end, the larger one if the
    question has more than one measure (RQ2 has the choice gain and leakage)."""
    if not fits or any(sorted(m.kind for m in fit) != sorted(KINDS) for fit in fits):
        raise ValueError(f"each measure needs each of {KINDS} once")
    return {kind: max(m.upper for fit in fits for m in fit if m.kind == kind) for kind in KINDS}
