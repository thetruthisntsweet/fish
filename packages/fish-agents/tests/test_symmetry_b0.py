"""A smoke test, over many B0 games, of the seat symmetry in distribution (A1 Symmetry Plan §5;
docs/symmetry.md).

fish-rules checks the argument exactly: the steps no draw decides, the laws of the draws and
the code around each draw. If it holds, a history and its image under any of the 18 seat maps
are equally likely under B0, which chooses uniformly and so is seat-equivariant in
distribution. The 18 maps reach every seat from every other (R.1.1, R.8.1), so any statistic
of one seat must then be the same for all six, and of one team the same for both.

This checks two such statistics with a chi-square test: the seat of the game's first caller
(R.4.1, R.4.3), and the winning team (R.7.1). A pass only fails to reject: a smoke test, not a
proof. It plays thousands of games, so it is marked ``statistical`` and runs only when asked
(``uv run pytest -m statistical``) and nightly.
"""

from collections import Counter
from math import erfc, exp, pi, sqrt

import pytest

from fish_agents.b0 import B0
from fish_agents.play import play_game
from fish_rules.cards import NUM_SEATS, NUM_TEAMS

GAMES = 3_000
ALPHA = 0.001
"""Reject only at this level: the test runs every night, and a false alarm costs a look."""


def chi_square(counts: list[int]) -> float:
    """Pearson's statistic for ``counts`` against equal expected counts."""
    expected = sum(counts) / len(counts)
    return sum((count - expected) ** 2 / expected for count in counts)


def survival(statistic: float, df: int) -> float:
    """P(X >= statistic) for X chi-square with 1 or 5 degrees of freedom, in closed form."""
    x = statistic
    if df == 1:
        return erfc(sqrt(x / 2))
    if df == 5:
        return erfc(sqrt(x / 2)) + sqrt(2 * x / pi) * exp(-x / 2) * (1 + x / 3)
    raise ValueError(f"no closed form here for {df} degrees of freedom")


def test_survival_matches_known_quantiles() -> None:
    """The 95th and 99.9th percentiles of chi-square with 1 and 5 degrees of freedom."""
    assert survival(3.841459, 1) == pytest.approx(0.05, abs=1e-6)
    assert survival(10.827566, 1) == pytest.approx(0.001, abs=1e-7)
    assert survival(11.070498, 5) == pytest.approx(0.05, abs=1e-6)
    assert survival(20.515006, 5) == pytest.approx(0.001, abs=1e-7)
    assert survival(0.0, 5) == pytest.approx(1.0)
    with pytest.raises(ValueError, match="degrees of freedom"):
        survival(1.0, 2)


def first_caller(record: dict[str, object]) -> int | None:
    """The seat that made the game's first call: the first assignment's seat (R.4.4). The
    environment has no timers, so every call is assigned."""
    actions = record["actions"]
    assert isinstance(actions, list)
    for action in actions:  # pyright: ignore[reportUnknownVariableType]
        assert isinstance(action, dict)
        if action["type"] == "Assign":
            seat = action["seat"]  # pyright: ignore[reportUnknownVariableType]
            assert isinstance(seat, int)
            return seat
    return None


@pytest.mark.statistical
def test_b0_treats_every_seat_and_team_alike() -> None:
    """Over GAMES B0 games, the first caller's seat is uniform over the six seats and the
    winner uniform over the two teams, by chi-square at level ALPHA."""
    agents = [B0()] * NUM_SEATS
    callers: Counter[int] = Counter()
    winners: Counter[int] = Counter()
    for seed in range(GAMES):
        record = play_game(agents, seed)
        if (seat := first_caller(record)) is not None:
            callers[seat] += 1
        if isinstance(winner := record["winner"], int):
            winners[winner] += 1
    seats = [callers[s] for s in range(NUM_SEATS)]
    teams = [winners[t] for t in range(NUM_TEAMS)]
    assert sum(seats) > 0.9 * GAMES
    assert survival(chi_square(seats), NUM_SEATS - 1) > ALPHA, seats
    assert survival(chi_square(teams), NUM_TEAMS - 1) > ALPHA, teams
