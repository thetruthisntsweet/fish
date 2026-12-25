"""How long a game takes, from how long each action takes (F2; docs/length.md).

A game on the website is cut into parts that follow one another:

- **an ask**: one turn wait;
- **a call**: one press wait, which ends the turn's wait and so is not added to it; the 1-second
  window (R.8.3); one assignment; and the choice after it, except after the last call (R.7.2);
- **a choice**: a vote ends with the last of three votes, so it takes the longest of three waits.
  In the pilot nearly every choice was a vote (``CALLS`` below), so here every one is.

Every wait is drawn on its own, from the pilot's percentiles for its kind (``fish_agents.delays``),
with every time between two percentiles equally likely, as the website's bots read them. The length
is their sum. The distribution of a sum is a convolution, which Fourier transforms turn into a
product: a hundred turns are one power, and a random number of turns is an average of powers.

**The grid.** Times are whole numbers of steps. A wait between two grid points is split between them
so that its average is kept, which keeps the average of the sum exactly and widens its variance by
at most a quarter of a step squared for each wait.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fish_agents.delays import load

type Floats = NDArray[np.float64]
type Counts = Mapping[int, float]
"""A whole number -> its chance."""

GAMES: Final = 17
"""Finished games in the pilot (docs/runbooks/pilot.md §6)."""
MEDIAN_MIN: Final = 24.2
"""Their median length, in minutes."""
WIDTH_MIN: Final = 27.5 - 22.1
"""How wide the middle half of their lengths is, in minutes."""
TURNS: Final = 1_895
"""Turn waits timed in them."""
CALLS: Final = 142
"""Calls in them. 141 assignments were timed, and 375 choices and votes. A game's last call has no
choice, so 141 calls leave at most 124 choices and 372 votes: one more call, whose assignment ran
out of time, is the fewest that fits, and then every choice was a vote. R.7 allows at most 153."""

WINDOW_S: Final = 1.0
"""R.8.3."""
ASSIGN_LIMIT_S: Final = 30.0
"""R.4.3."""
CHOICE_LIMIT_S: Final = 15.0
"""R.5.2."""
TURN_LIMIT_S: Final = 60.0
"""R.8.4."""


@dataclass(frozen=True, slots=True)
class Grid:
    """Times 0, ``step``, 2 ``step``, ..., ``size`` of them, in seconds. A sum must fit in it: the
    transform wraps round what does not (``length`` checks)."""

    step: float = 0.05
    size: int = 1 << 18

    @property
    def times(self) -> Floats:
        return np.arange(self.size, dtype=np.float64) * self.step


@dataclass(frozen=True, slots=True)
class Wait:
    """A wait. ``at``: its percentiles 0, 1, ..., 100 (or any evenly spaced quantiles) in seconds.
    ``limit``: longer waits end there. ``longest_of``: the longest of that many such waits."""

    at: tuple[float, ...]
    limit: float | None = None
    longest_of: int = 1

    def __post_init__(self) -> None:
        if (
            len(self.at) < 2
            or self.at[0] < 0
            or any(b < a for a, b in zip(self.at, self.at[1:], strict=False))
        ):
            raise ValueError("quantiles are at least two, from 0 up, in order")
        if self.longest_of not in (1, 2, 3):
            raise ValueError("the longest of one, two or three")

    def below(self, x: Floats) -> Floats:
        """The chance that the wait is at most each of ``x``, jumps taken from the right."""
        at = np.asarray(self.at)
        n = len(at) - 1
        i = np.clip(np.searchsorted(at, x, side="right") - 1, 0, n - 1)
        width = at[i + 1] - at[i]
        inside = np.divide(x - at[i], width, out=np.ones_like(x), where=width > 0)
        chance = np.where(
            x < at[0], 0.0, np.where(x >= at[-1], 1.0, (i + np.clip(inside, 0, 1)) / n)
        )
        if self.limit is not None:
            chance = np.where(x >= self.limit, 1.0, chance)
        return chance**self.longest_of


def on_grid(wait: Wait, grid: Grid) -> Floats:
    """The chance of each grid time, a wait between two of them split so its average is kept: the
    chance of point k is the second difference at k of the area under ``wait.below``, over the
    step."""
    top = wait.at[-1] if wait.limit is None else min(wait.at[-1], wait.limit)
    if top > grid.step * (grid.size - 2):
        raise ValueError("the wait does not fit on the grid")
    last = int(np.ceil(top / grid.step)) + 1
    points = np.arange(last + 1) * grid.step
    breaks = [*wait.at, *([] if wait.limit is None else [wait.limit])]
    cuts = np.union1d(points, np.clip(breaks, 0, points[-1]))
    # Between cuts the chance is a line to a power of at most 3. Milne's rule adds that up exactly
    # from three points inside, so a jump that sits on a cut does not matter.
    a, b = cuts[:-1], cuts[1:]
    middle = wait.below((a + b) / 2)
    quarter = wait.below(a + (b - a) / 4)
    three = wait.below(a + 3 * (b - a) / 4)
    area = np.concatenate([[0.0], np.cumsum((b - a) * (2 * quarter - middle + 2 * three) / 3)])
    under = area[np.searchsorted(cuts, points)]
    slope = np.diff(under) / grid.step  # the average chance over each step
    out = np.zeros(grid.size)
    out[0] = slope[0]
    out[1:last] = np.diff(slope)
    out[last] = 1.0 - slope[-1]
    return out


@dataclass(frozen=True, slots=True)
class Model:
    """A game's parts, in seconds, and how many turns (asks) and calls it has, independently."""

    turn: Wait
    press: Wait
    assign: Wait
    choice: Wait
    turns: Counts
    calls: Counts
    window: float = WINDOW_S

    def __post_init__(self) -> None:
        for counts in (self.turns, self.calls):
            if abs(sum(counts.values()) - 1) > 1e-9 or min(counts) < 0:
                raise ValueError("chances of whole numbers from 0 up, adding to 1")
        if min(self.calls) < 1:
            raise ValueError("a game has at least one call")


def near(mean: float) -> dict[int, float]:
    """The two whole numbers either side of ``mean``, with chances that average to it."""
    low = int(np.floor(mean))
    share = mean - low
    return {low: 1 - share, low + 1: share} if share else {low: 1.0}


def poisson(mean: float) -> dict[int, float]:
    """Poisson chances, without the numbers whose chance is below 1e-15 of the largest."""
    n = np.arange(int(mean + 40 * np.sqrt(mean) + 40))
    logs = n * np.log(mean) - np.cumsum(np.log(np.maximum(n, 1)))
    chances = np.exp(logs - logs.max())
    kept = chances > 1e-15
    return dict(zip(n[kept].tolist(), (chances[kept] / chances[kept].sum()).tolist(), strict=True))


def scaled(counts: Sequence[int], mean: float) -> dict[int, float]:
    """``counts``, each equally likely, multiplied to average ``mean``. A product between two whole
    numbers is split between them so the average is kept."""
    out: dict[int, float] = {}
    for count in counts:
        for n, chance in near(count * mean / (sum(counts) / len(counts))).items():
            out[n] = out.get(n, 0.0) + chance / len(counts)
    return out


def pilot(turns: Counts | None = None) -> Model:
    """The pilot's waits, limits and average numbers of turns and calls. ``turns``: the chances of
    each number of turns, by default the whole numbers either side of the average."""
    table = load("pilot-2026-12-v1").percentiles
    assert table is not None
    seconds = {kind: tuple(us / 1e6 for us in at) for kind, at in table.items()}
    return Model(
        turn=Wait(seconds["turn"], TURN_LIMIT_S),
        press=Wait(seconds["press"]),
        assign=Wait(seconds["assign"], ASSIGN_LIMIT_S),
        choice=Wait(seconds["choice"], CHOICE_LIMIT_S, longest_of=3),
        turns=near(TURNS / GAMES) if turns is None else turns,
        calls=near(CALLS / GAMES),
    )


def limited(
    model: Model,
    turn: float | None = None,
    assign: float | None = None,
    choice: float | None = None,
) -> Model:
    """The same game with shorter limits: a wait over a new limit is cut to it."""
    return replace(
        model,
        turn=replace(model.turn, limit=turn) if turn is not None else model.turn,
        assign=replace(model.assign, limit=assign) if assign is not None else model.assign,
        choice=replace(model.choice, limit=choice) if choice is not None else model.choice,
    )


@dataclass(frozen=True, slots=True)
class Length:
    """The chance of each grid time being a game's length."""

    grid: Grid
    chance: Floats

    @property
    def mean(self) -> float:
        return float(self.chance @ self.grid.times)

    @property
    def variance(self) -> float:
        return float(self.chance @ (self.grid.times - self.mean) ** 2)

    def quantile(self, q: float) -> float:
        """The first grid time with at least ``q`` of the chance at or below it."""
        return float(np.searchsorted(np.cumsum(self.chance), q) * self.grid.step)


def _average_of_powers(base: NDArray[np.complex128], counts: Counts) -> NDArray[np.complex128]:
    """The transform of a sum of a random number of the same wait."""
    out = np.zeros_like(base)
    for n, chance in counts.items():
        out += chance * base**n
    return out


def length(model: Model, grid: Grid | None = None) -> Length:
    """The distribution of a game's length. Raises ``ValueError`` if a game could be so long that
    more than a millionth of the chance would wrap round the end of the grid."""
    grid = grid or Grid()

    def transform(wait: Wait) -> NDArray[np.complex128]:
        return np.fft.rfft(on_grid(wait, grid))

    window = transform(Wait((model.window, model.window)))
    call = transform(model.press) * window * transform(model.assign)
    choice = transform(model.choice)
    calls = np.zeros_like(call)
    for n, chance in model.calls.items():
        calls += chance * call**n * choice ** (n - 1)
    chance = np.fft.irfft(_average_of_powers(transform(model.turn), model.turns) * calls, grid.size)
    if chance[-grid.size // 8 :].sum() > 1e-6:
        raise ValueError("the grid is too short for the games")
    return Length(grid, np.maximum(chance, 0.0))


def of_games(r: Length, games: int, times: int, rng: np.random.Generator) -> tuple[Floats, Floats]:
    """The median, and the width of the middle half, of ``games`` games drawn from ``r``, for each
    of ``times`` draws, in seconds. Quartiles are worked out as the pilot report's are."""
    drawn = np.searchsorted(np.cumsum(r.chance), rng.random((times, games))) * r.grid.step
    low, middle, high = np.quantile(drawn, (0.25, 0.5, 0.75), axis=1)
    return middle, high - low
