"""How long a game takes (``fish_research.length``; F2; docs/length.md).

- **One wait** on the grid: its average exactly, limits, the longest of three, and tables whose
  percentiles are far from evenly spaced in time, against averages worked out by hand.
- **Sums known exactly**: whole games of nothing but even waits against the Irwin-Hall formula.
- **A small game added up by hand**, part by part, with its average and variance.
- **A game drawn at random**, 200,000 times, from the pilot's waits by a simulation that shares no
  code with the module and reads the table as the website's bots do.
- The grid halved changes nothing that matters, and a grid too short is refused.
"""

import math
import statistics

import numpy as np
import pytest

from fish_agents.delays import load
from fish_research.length import (
    CALLS,
    GAMES,
    TURNS,
    Grid,
    Model,
    Wait,
    length,
    limited,
    near,
    of_games,
    on_grid,
    pilot,
    poisson,
    scaled,
)
from fish_rules.rng import SplitMix64

NOTHING = Wait((0.0, 0.0))
SMALL = Grid(step=0.01, size=1 << 13)


def average(wait: Wait, grid: Grid = SMALL) -> float:
    chance = on_grid(wait, grid)
    assert chance.sum() == pytest.approx(1)
    assert chance.min() > -1e-12
    return float(chance @ grid.times)


def test_one_wait() -> None:
    assert average(Wait((1.0, 1.0))) == pytest.approx(1)
    assert average(Wait((1.234567, 1.234567))) == pytest.approx(1.234567)
    assert average(Wait((0.0, 1.0))) == pytest.approx(1 / 2)
    # Half the waits are up to 1 second and half from 1 to 9: 1/2 * 1/2 + 1/2 * 5.
    assert average(Wait((0.0, 1.0, 9.0))) == pytest.approx(2.75)
    # A quarter wait exactly 2 seconds.
    assert average(Wait((0.0, 2.0, 2.0, 2.0, 4.0))) == pytest.approx((1 + 2 + 2 + 3) / 4)


def test_a_limit_and_the_longest_of_three() -> None:
    # Cut at 6: of the slower half, 5/8 are below it, 3.5 on average, and 3/8 are at it.
    cut = 0.25 + 0.5 * (5 / 8 * 3.5 + 3 / 8 * 6)
    assert average(Wait((0.0, 1.0, 9.0), limit=6)) == pytest.approx(cut)
    assert average(Wait((0.0, 1.0), limit=5)) == pytest.approx(1 / 2)
    assert average(Wait((0.0, 1.0), longest_of=3)) == pytest.approx(3 / 4)
    assert average(Wait((0.0, 1.0), longest_of=2)) == pytest.approx(2 / 3)
    # The longest of three, each cut at 1/2: 1/2 less the area under x^3 up to it.
    assert average(Wait((0.0, 1.0), limit=0.5, longest_of=3)) == pytest.approx(1 / 2 - 1 / 64)
    rng = np.random.default_rng(1)
    wait = Wait((0.5, 1.0, 4.0, 9.0, 30.0), limit=15, longest_of=3)
    drawn = np.interp(rng.random((400_000, 3)), np.linspace(0, 1, 5), wait.at)
    longest = np.minimum(drawn, 15).max(axis=1)
    assert average(wait) == pytest.approx(longest.mean(), abs=5 * longest.std() / 400_000**0.5)


def even(n: int, limit: float | None = None) -> Model:
    """``n`` turns, each evenly anywhere from 0 to 1 second, and nothing else."""
    return Model(Wait((0.0, 1.0), limit), NOTHING, NOTHING, NOTHING, near(n), near(1), window=0.0)


@pytest.mark.parametrize("n", [1, 2, 5, 12])
def test_the_sum_of_even_waits_is_irwin_hall(n: int) -> None:
    r = length(even(n), SMALL)
    upto = np.cumsum(r.chance)
    for x in np.linspace(0.2, n - 0.2, 9):
        k = round(x / SMALL.step)
        at = k * SMALL.step
        exact = sum(
            (-1) ** j * math.comb(n, j) * (at - j) ** n for j in range(math.floor(at) + 1)
        ) / math.factorial(n)
        # A point's chance stands for the times half a step either side of it. What is left is the
        # grid's widening, which falls fourfold when the step is halved.
        assert upto[k] - r.chance[k] / 2 == pytest.approx(exact, abs=4e-5)
    assert r.mean == pytest.approx(n / 2)
    assert r.variance == pytest.approx(n / 12, abs=n * SMALL.step**2 / 4)


def test_a_small_game_added_up_by_hand() -> None:
    """Three turns of 2 s. Two calls: a 5 s press, the 1 s window and a 7 s assignment each, and one
    choice of 3 s between them: 3 * 2 + 2 * (5 + 1 + 7) + 3 = 35 s, always."""

    def always(seconds: float) -> Wait:
        return Wait((seconds, seconds))

    game = Model(always(2), always(5), always(7), always(3), near(3), near(2))
    r = length(game, SMALL)
    assert r.mean == pytest.approx(35)
    assert r.variance == pytest.approx(0, abs=1e-6)
    assert r.quantile(0.5) == pytest.approx(35)
    # Two turns or four, and one call or two: 6 s and 16 s apart, independently.
    mixed = Model(always(2), always(5), always(7), always(3), {2: 0.5, 5: 0.5}, near(1.5))
    r = length(mixed, SMALL)
    assert r.mean == pytest.approx(7 + 13 + 8)
    assert r.variance == pytest.approx(3**2 + 8**2, abs=1e-6)
    assert [r.quantile(q) for q in (0.2, 0.4, 0.6, 0.9)] == pytest.approx([17, 23, 33, 39])


def test_numbers_of_turns() -> None:
    assert near(4) == {4: 1.0}
    assert near(4.25) == pytest.approx({4: 0.75, 5: 0.25})
    p = poisson(TURNS / GAMES)
    mean = sum(n * x for n, x in p.items())
    assert sum(p.values()) == pytest.approx(1)
    assert mean == pytest.approx(TURNS / GAMES)
    assert sum((n - mean) ** 2 * x for n, x in p.items()) == pytest.approx(TURNS / GAMES)
    assert p[111] == pytest.approx(
        math.exp(111 * math.log(TURNS / GAMES) - TURNS / GAMES - math.lgamma(112))
    )
    s = scaled([10, 20, 30], 10)
    assert s == pytest.approx({5: 1 / 3, 10: 1 / 3, 15: 1 / 3})
    assert scaled([10, 10, 40], 20) == pytest.approx({10: 2 / 3, 40: 1 / 3})
    s = scaled([1, 2], 2.25)
    assert sum(n * x for n, x in s.items()) == pytest.approx(2.25)


def test_the_pilot_against_a_simulation() -> None:
    """Games drawn wait by wait with ``DelayTable.draw``, as a bot's are, with the site's limits."""
    table = load("pilot-2026-12-v1")
    rng = SplitMix64(20261225)
    pool = {
        kind: np.array([table.draw(rng, kind) for _ in range(60_000)]) / 1e6
        for kind in ("turn", "press", "assign", "choice")
    }
    pick = np.random.default_rng(7)
    games = 200_000
    total = np.zeros(games)

    def add(kind: str, how_many: np.ndarray, limit: float, longest: int = 1) -> None:
        for n in range(int(how_many.max())):
            waits = np.minimum(pick.choice(pool[kind], (games, longest)), limit).max(axis=1)
            total[:] += np.where(n < how_many, waits, 0.0)

    turns = 111 + (pick.random(games) < TURNS / GAMES - 111)
    calls = 8 + (pick.random(games) < CALLS / GAMES - 8)
    add("turn", turns, 60)
    add("press", calls, 1e9)
    add("assign", calls, 30)
    add("choice", calls - 1, 15, longest=3)
    total += calls  # the 1-second windows
    r = length(pilot())
    # The pool is 60,000 waits of each kind, so its own average is off by a little.
    assert r.mean == pytest.approx(total.mean(), rel=0.01)
    assert r.variance**0.5 == pytest.approx(total.std(), rel=0.02)
    for q in (0.025, 0.25, 0.5, 0.75, 0.975):
        assert r.quantile(q) == pytest.approx(np.quantile(total, q), rel=0.01)


def test_the_median_and_middle_half_of_a_few_games() -> None:
    """Against the pilot report's own way of working them out, on games drawn the same way."""
    r = length(even(3), SMALL)
    middle, width = of_games(r, 17, 5, np.random.default_rng(3))
    upto = np.cumsum(r.chance)
    for n, row in enumerate(np.random.default_rng(3).random((5, 17))):
        games = [float(np.argmax(upto >= x)) * SMALL.step for x in row]
        q1, q2, q3 = statistics.quantiles(games, n=4, method="inclusive")
        assert (middle[n], width[n]) == pytest.approx((q2, q3 - q1))
    many, wide = of_games(r, 2_001, 200, np.random.default_rng(4))
    assert many.mean() == pytest.approx(r.quantile(0.5), abs=0.01)
    assert wide.mean() == pytest.approx(r.quantile(0.75) - r.quantile(0.25), abs=0.01)


def test_limits_only_shorten() -> None:
    usual = length(pilot())
    assert length(limited(pilot())).mean == usual.mean
    for shorter in (
        limited(pilot(), turn=30),
        limited(pilot(), assign=20),
        limited(pilot(), choice=10),
    ):
        assert length(shorter).mean < usual.mean


def test_the_grid() -> None:
    coarse, fine = length(pilot()), length(pilot(), Grid(step=0.025, size=1 << 19))
    assert coarse.mean == pytest.approx(fine.mean, abs=1e-6)
    for q in (0.025, 0.25, 0.5, 0.75, 0.975):
        assert coarse.quantile(q) == pytest.approx(fine.quantile(q), abs=0.06)
    with pytest.raises(ValueError, match="too short"):
        length(pilot(), Grid(step=0.05, size=1 << 15))
    with pytest.raises(ValueError, match="does not fit"):
        length(pilot(), Grid(step=0.05, size=1 << 9))


def test_what_is_refused() -> None:
    for at in ((1.0,), (2.0, 1.0), (-1.0, 1.0)):
        with pytest.raises(ValueError, match="quantiles"):
            Wait(at)
    with pytest.raises(ValueError, match="longest"):
        Wait((0.0, 1.0), longest_of=4)
    with pytest.raises(ValueError, match="adding to 1"):
        Model(NOTHING, NOTHING, NOTHING, NOTHING, {1: 0.5}, {1: 1.0})
    with pytest.raises(ValueError, match="at least one call"):
        Model(NOTHING, NOTHING, NOTHING, NOTHING, {1: 1.0}, {0: 1.0})
