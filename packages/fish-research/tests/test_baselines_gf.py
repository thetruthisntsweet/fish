"""X1 (fish_research.baselines_gf) against C3 (fish_research.baselines), and the sum over roots
of unity itself."""

from fractions import Fraction
from math import comb

import pytest

from fish_research import baselines as c3
from fish_research import baselines_gf as x1
from fish_research.baselines import Shape

SHAPES = (
    Shape(),
    Shape(sets=3, per_set=2, seats_per_team=3, hand=1),
    Shape(sets=4, per_set=3, seats_per_team=3, hand=2),
    Shape(sets=2, per_set=6, seats_per_team=3, hand=2),
    Shape(sets=6, per_set=2, seats_per_team=3, hand=2),
    Shape(sets=3, per_set=6, seats_per_team=3, hand=3),
    Shape(sets=4, per_set=3, seats_per_team=1, hand=6),
)
"""Fish and C3's small decks."""


def deck(shape: Shape) -> x1.Deck:
    return x1.Deck(shape.sets, shape.per_set, shape.seats_per_team, shape.hand)


@pytest.mark.parametrize("shape", SHAPES, ids=str)
def test_x1_gives_c3s_numbers_exactly(shape: Shape) -> None:
    d = deck(shape)
    assert x1.hand_distribution(d) == c3.hand_distribution(shape)
    assert x1.hand_holds_a_whole_set(d) == c3.hand_holds_a_whole_set(shape)
    assert x1.team_dealt_set(d) == c3.team_dealt_set(shape)
    assert x1.some_team_dealt_a_whole_set(d) == c3.some_team_dealt_a_whole_set(shape)
    assert x1.expected_whole_sets(d) == c3.expected_whole_sets(shape)
    assert x1.first_ask_success(d) == c3.first_ask_success(shape)


def test_the_distribution_of_whole_sets_in_fish() -> None:
    """What X1 adds: how many sets are dealt whole, not just whether any is. Exactly one set
    in about one deal in six; two or more in about one in 47."""
    dist = x1.whole_sets_distribution()
    assert sum(dist) == 1
    assert [round(float(p), 4) for p in dist[:3]] == [0.8159, 0.1633, 0.0196]
    assert dist[0] == 1 - c3.some_team_dealt_a_whole_set()


def test_fish_deck_is_c3s_default() -> None:
    assert deck(c3.FISH) == x1.FISH


# ---------------------------------------------------------------- the sum over roots of unity


def test_every_coefficient_of_a_binomial_power() -> None:
    """Every coefficient of (1 + y)^54, and a two-variable one, against the binomials."""
    series = x1.hands(x1.FISH)
    assert [x1.coefficient(series, n, 54) for n in range(55)] == [comb(54, n) for n in range(55)]
    by_set = x1.hands_by_set(x1.FISH)
    assert x1.coefficient2(by_set, 2, 9, 6, 54) == comb(6, 2) * comb(48, 7)


def test_a_coefficient_that_could_reach_the_prime_is_refused() -> None:
    """(1 + y)^70 is 2^70 at 1, above the prime, so a residue need not be the count."""
    with pytest.raises(ValueError, match="not below the prime"):
        x1.coefficient(lambda y, mod: pow(1 + y, 70, mod) if mod else (1 + y) ** 70, 35, 70)
    with pytest.raises(ValueError, match="not below the prime"):
        x1.coefficient2(
            lambda x, y, mod: pow(1 + x * y, 70, mod) if mod else (1 + x * y) ** 70, 1, 1, 70, 70
        )


def test_roots_of_unity_exist_only_for_divisors_of_p_minus_1() -> None:
    assert pow(x1._root(64), 32, x1.PRIME) == x1.PRIME - 1  # pyright: ignore[reportPrivateUsage]
    with pytest.raises(ValueError, match="roots of unity"):
        x1._root(2**33)  # pyright: ignore[reportPrivateUsage]


def test_7_generates_the_group() -> None:
    """7 has order p - 1: no proper divisor (p - 1) / q, q a prime factor, sends it to 1."""
    factors = (2, 3, 5, 17, 257, 65537)
    rest = x1.PRIME - 1
    for q in factors:
        while rest % q == 0:
            rest //= q
    assert rest == 1
    assert all(pow(x1.GENERATOR, (x1.PRIME - 1) // q, x1.PRIME) != 1 for q in factors)


# ---------------------------------------------------------------- the integral in floating point


def test_the_integral_in_floating_point_agrees_where_its_error_is_small() -> None:
    """Small enough that the rounding error stays below one half: every coefficient of
    (1 + y)^20 and the no-whole-set count of a small deck."""
    for n in range(21):
        assert x1.coefficient_by_integral(lambda y: (1 + y) ** 20, 2**20, n, 20) == comb(20, n)
    small = x1.Deck(4, 3, 3, 2)
    exact = x1.coefficient(x1.hands_without_a_whole_set(small), 2, 12)
    integral = x1.coefficient_by_integral(lambda y: ((1 + y) ** 3 - y**3) ** 4, 7**4, 2, 12)
    assert integral == exact


def test_the_integral_in_floating_point_is_refused_at_fishs_size() -> None:
    """A team's 27 cards of 54: (1 + y)^54 reaches 2^54 on the circle, and the error bound is
    far above one half."""
    with pytest.raises(ValueError, match="floating point cannot"):
        x1.coefficient_by_integral(lambda y: (1 + y) ** 54, 2**54, 27, 54)


def test_whole_set_marking_counts_both_teams() -> None:
    """At z = 1 the marked series is (1 + y)^cards: every team's cards, once."""
    series = x1.teams_by_whole_sets(x1.FISH)
    assert series(1, 3, None) == 4**54
    assert Fraction(x1.coefficient(x1.hands(x1.FISH), 27, 54)) == comb(54, 27)
