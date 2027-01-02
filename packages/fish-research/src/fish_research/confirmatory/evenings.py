"""How much of a score's variance the evening has, from the training games (D191;
docs/shared-tables.md §7, "Do evenings matter?"). The main tests do not allow for games of one
evening being alike, so nothing is confirmed unless this is safely small.

**The model.** A score is the rate times its denominator d, plus d times (the player's habit + the
evening's effect + the game's effect), plus noise whose variance goes with |d|. All four are
normal and independent. Denominators are in units of their average size over the scores. So for a
score of average denominator, with the noise's variance as 1 and h, e and g for the others',

    share = e / (h + e + g + 1).

**The fit** is by restricted likelihood. At each share the best h and g are found, which gives the
share's profile. ``Profile.upper`` is the upper end of its 95% interval: the largest share whose
best fit is within half of chi-squared's 95% point of the best of all. It is 1 if no share can be
ruled out, as when all games are of one evening.

The caller says which evening each game belongs to, by any numbers. Only which games go together
counts. The same code measures the real games and the simulated ones.

No matrix over all scores is made: within a game the covariance is a number for each game, and
players and evenings link the games through one matrix over both.

**The condition** is ``Evenings``. It holds what the simulations settled (``Settled``, read from
their three results) and each hypothesis's measured share. All three have to be at most half the
tolerated share. ``procedure.analyse`` asks it why nothing may be confirmed, if nothing may.
"""

import csv
import json
from collections.abc import Hashable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np
from scipy import linalg, optimize, stats

from fish_research.confirmatory.family import FAMILY, Hypothesis
from fish_research.confirmatory.observations import Ints, Observations, ObservationsError
from fish_research.confirmatory.shared import SEATS, Rosters, Tables, tables

LEVEL: Final = 0.95
TRIED: Final = (0.0, 0.005, 0.01, 0.02, 0.035, 0.05, 0.07, 0.1, 0.15, 0.2, 0.3, 0.5, 0.8, 0.95)
"""Where the profile is looked at before it is refined. A share not ruled out at the last of these
has no upper end but 1."""
LOWEST: Final = -14.0
HIGHEST: Final = 7.0
"""The range of the logarithms of h and g."""


@dataclass(frozen=True, slots=True)
class Measured:
    """The evening's share of one score's variance."""

    estimate: float
    upper: float


def drop(level: float) -> float:
    """How far below the best fit of all a share's best fit may be and still be in the interval."""
    return float(stats.chi2.ppf(level, 1)) / 2


class Likelihood:
    """The restricted likelihood of one measure's scores, laid out by table."""

    def __init__(self, t: Tables, evening: Ints) -> None:
        games = len(t.roster)
        if evening.shape != (games,) or not np.issubdtype(evening.dtype, np.integer):
            raise ValueError("each game needs the number of its evening")
        seen = t.d != 0
        if (t.y[~seen] != 0).any():
            raise ValueError("a score without a denominator")
        self.scores = int(seen.sum())
        if self.scores < 2:
            raise ValueError("there are not enough scores")
        d = t.d / np.abs(t.d[seen]).mean()
        root = np.sqrt(np.abs(d))
        scale = np.divide(1.0, root, out=np.zeros_like(root), where=root > 0)
        x, z = d * scale, t.y * scale  # noise of variance 1
        _, night = np.unique(evening, return_inverse=True)
        self.people = int(t.roster.max()) + 1
        self.evenings = int(night.max()) + 1
        size = self.people + self.evenings
        night = night + self.people
        own, each = x[:, :SEATS] ** 2, np.arange(games)
        self.squares = (x**2).sum(axis=1)
        # By game: what its scores have of each player and evening, and of the rate and the scores.
        self.of_games = np.zeros((games, size))
        self.of_games[each[:, None], t.roster] = own
        self.of_games[each, night] = self.squares
        self.sides = np.column_stack([self.squares, (x * z).sum(axis=1)])
        # And the same summed over scores.
        self.link, self.ends = np.zeros((size, size)), np.zeros((size, 2))
        np.add.at(self.link, (t.roster, t.roster), own)
        np.add.at(self.link, (night, night), self.squares)
        np.add.at(self.link, (t.roster, night[:, None]), own)
        self.link[self.people :, : self.people] = self.link[: self.people, self.people :].T
        np.add.at(self.ends[:, 0], t.roster, own)
        np.add.at(self.ends[:, 1], t.roster, (x * z)[:, :SEATS])
        np.add.at(self.ends, night, self.sides)
        cross = float(self.sides[:, 1].sum())
        self.total = np.array([[self.squares.sum(), cross], [cross, (z**2).sum()]])

    def at(self, share: float, habits: float, game: float) -> float:
        """The log restricted likelihood, without constants, at variances ``habits`` and ``game`` in
        units of the noise's, which is at its best, and at an evening's variance that makes its
        share ``share``."""
        evening = share / (1 - share) * (habits + game + 1)
        less = (game / (1 + game * self.squares))[:, None]
        link = self.link - self.of_games.T @ (self.of_games * less)
        ends = self.ends - self.of_games.T @ (self.sides * less)
        total = self.total - self.sides.T @ (self.sides * less)
        sd = np.sqrt(np.repeat([habits, evening], [self.people, self.evenings]))[:, None]
        low = linalg.cholesky(
            np.eye(len(sd)) + sd * link * sd.T, lower=True, check_finite=False, overwrite_a=True
        )
        half = linalg.solve_triangular(low, sd * ends, lower=True, check_finite=False)
        total = total - half.T @ half
        left = total[1, 1] - total[0, 1] ** 2 / total[0, 0]
        if left <= 0:
            raise ValueError("the scores leave no noise to measure against")
        det = float(np.log1p(game * self.squares).sum() + 2 * np.log(np.diag(low)).sum())
        return -0.5 * ((self.scores - 1) * float(np.log(left)) + det + float(np.log(total[0, 0])))


class Profile:
    """The best fit at each share. Each starts from that of the nearest share below it, and at 0
    the search begins from two places."""

    def __init__(self, t: Tables, evening: Ints) -> None:
        self.likelihood = Likelihood(t, evening)
        fits = [self._fit(0.0, (start, -1.5)) for start in (-3.0, -7.0)]
        self._known = {0.0: max(fits)}
        values = [self(s) for s in TRIED]
        at = int(np.argmax(values))
        self.estimate, self.best = TRIED[at], values[at]
        found = optimize.minimize_scalar(
            lambda s: -self(float(s)), method="bounded", options={"xatol": 1e-3},
            bounds=(TRIED[max(at - 1, 0)], TRIED[min(at + 1, len(TRIED) - 1)]),
        )  # fmt: skip
        if -float(found.fun) > self.best:
            self.estimate, self.best = float(found.x), -float(found.fun)

    def _fit(self, share: float, start: tuple[float, float]) -> tuple[float, tuple[float, float]]:
        """The best likelihood near ``start``, good to a few thousandths, and where it is."""
        x, y = start
        found = optimize.minimize(
            lambda v: -self.likelihood.at(share, float(np.exp(v[0])), float(np.exp(v[1]))),
            start, method="Nelder-Mead", bounds=[(LOWEST, HIGHEST)] * 2,
            options={"xatol": 0.02, "fatol": 1e-3,
                     "initial_simplex": [(x, y), (x - 0.4, y), (x, y - 0.3)]},
        )  # fmt: skip
        return -float(found.fun), (float(found.x[0]), float(found.x[1]))

    def __call__(self, share: float) -> float:
        """The best log likelihood at ``share``."""
        if not 0 <= share < 1:
            raise ValueError(f"a share is at least 0 and below 1, got {share}")
        if share not in self._known:
            near = max(s for s in self._known if s < share)
            self._known[share] = self._fit(share, self._known[near][1])
        return self._known[share][0]

    def lead(self, share: float) -> float:
        """How much better the best fit of all is than the best with a share of ``share`` or more.
        It is above ``drop(level)`` just when ``upper(level)`` is below ``share``, so it says at
        once what an interval of any level would say."""
        if share <= self.estimate:
            return 0.0
        return max(0.0, self.best - max(self(s) for s in {share, *TRIED} if s >= share))

    def upper(self, level: float = LEVEL) -> float:
        """The upper end of the interval."""
        floor = self.best - drop(level)
        if self(TRIED[-1]) >= floor:
            return 1.0
        inside = max([s for s in TRIED if self(s) >= floor] + [self.estimate])
        outside = min(s for s in TRIED if s > inside)
        end = optimize.brentq(lambda s: self(float(s)) - floor, inside, outside, xtol=1e-4)
        return float(np.asarray(end))


def measure(t: Tables, evening: Ints, level: float = LEVEL) -> Measured:
    """The evening's share of a score's variance and the upper end of its interval."""
    profile = Profile(t, evening)
    return Measured(profile.estimate, profile.upper(level))


def small_enough(t: Tables, evening: Ints, most: float, level: float = LEVEL) -> bool:
    """Whether the evening's share is shown to be at most ``most``: D191's condition for one score.
    It is that the interval's upper end is at most ``most``, without working the end out."""
    return Profile(t, evening).lead(most) >= drop(level)


# ---------------------------------------------------------------- the condition

SCORE_OF: Final[dict[Hypothesis, str]] = {
    "H1a": "gain",
    "H2a": "leakage",
    "H2c": "difference",
}
"""The simulated score whose tolerated share each hypothesis's is held against. Leakage stands for
H2a's choice gain."""


@dataclass(frozen=True, slots=True)
class Settled:
    """What the simulations settled before any evening's share was measured in people's games."""

    tolerated: Mapping[Hypothesis, float] | None
    """The tolerated share of each hypothesis's score. None if the tests stand no effect."""
    level: float | None
    """The interval's level. None if none was right often enough."""
    passed: bool
    """Whether the whole procedure kept its errors."""

    def refusal(self) -> str | None:
        """Why nothing may be confirmed whatever is measured."""
        if self.tolerated is None:
            return "the tests were not shown to stand any evening effect"
        if self.level is None:
            return "no interval for the evening's share was right often enough"
        if not self.passed:
            return "the whole procedure did not keep its errors in simulation"
        return None

    @classmethod
    def read(cls, tolerated: Path, interval: Path, whole: Path) -> Settled:
        """From the results of scripts/evenings_tolerated.py, evenings_interval.py and
        evenings_whole.py. The last has no result if one of the others left nothing to run."""
        first = json.loads(tolerated.read_text(encoding="utf-8"))
        second = json.loads(interval.read_text(encoding="utf-8"))
        shares, level = first["tolerated share"], second["level"]
        if not first["tolerated size"] or level is None:
            return cls(
                None if not first["tolerated size"] else _by_hypothesis(shares), level, False
            )
        third = json.loads(whole.read_text(encoding="utf-8"))
        if third["tolerated share"] != shares or third["level"] != level:
            raise ValueError("the whole procedure was simulated under another rule")
        return cls(_by_hypothesis(shares), float(level), bool(third["passes"]))


def _by_hypothesis(shares: Mapping[str, float]) -> dict[Hypothesis, float]:
    return {h: float(shares[SCORE_OF[h]]) for h in FAMILY}


@dataclass(frozen=True, slots=True)
class Evenings:
    """The evening's share of each hypothesis's score in the training games."""

    settled: Settled
    shares: Mapping[Hypothesis, Measured | None]
    """None if it cannot be worked out, or was not because nothing may be confirmed anyway."""
    games: frozenset[Hashable]
    """The games measured. None of them may be a game that is tested."""

    def refusal(self) -> str | None:
        """Why no test may support a conclusion, if none may."""
        why = self.settled.refusal()
        if why is not None or self.settled.tolerated is None:
            return why
        for h in FAMILY:
            found, most = self.shares[h], self.settled.tolerated[h] / 2
            if found is None:
                return f"the evening's share of {h}'s score cannot be worked out"
            if not found.upper <= most:
                return (
                    f"an evening may have up to {found.upper:.2%} of the variance of {h}'s score, "
                    f"and at most {most:.2%} is allowed"
                )
        return None


def read_evenings(path: Path) -> dict[int, int]:
    """Each game's evening by its deal seed, from the private file that
    ``python -m fish_server.evenings --out`` wrote (D192)."""
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))
    if not rows or rows[0] != ["seed", "evening"]:
        raise ValueError(f"{path} is not a file of evenings")
    found = {int(seed): int(evening) for seed, evening in rows[1:]}
    if len(found) != len(rows) - 1:
        raise ValueError(f"{path} has a seed twice")
    return found


def measure_evenings(
    training: Mapping[Hypothesis, Observations],
    rosters: Rosters,
    evening_of: Mapping[Hashable, int],
    settled: Settled,
) -> Evenings:
    """Measure the condition on the training games' observations of each hypothesis's score.
    ``evening_of`` and ``rosters`` are by the games' names there. A game without an evening is a
    fault, and stops the analysis."""
    if set(training) != set(FAMILY):
        raise ValueError(f"the training games need observations for {FAMILY}")
    games = frozenset(name for obs in training.values() for name in obs.game_ids)
    missing = [name for name in games if name not in evening_of]
    if missing:
        raise ObservationsError(f"{len(missing)} training games have no evening: {missing[0]}")
    shares: dict[Hypothesis, Measured | None] = dict.fromkeys(FAMILY)
    if settled.refusal() is None and settled.level is not None:
        for h in FAMILY:
            obs = training[h]
            laid_out = tables(obs, rosters)
            evening = np.array([evening_of[name] for name in obs.game_ids], dtype=np.int64)
            try:
                shares[h] = measure(laid_out, evening, settled.level)
            except ValueError:  # too few scores, or no noise: it cannot be worked out
                shares[h] = None
    return Evenings(settled, shares, games)
