"""N1 (``fish_research.n1``; docs/framing.md §4-§5).

- The bound's closed forms: 0.12 at a gain of 0.01 bits, 0.26 at 0.05.
- Pinsker on random distributions, and the accuracy gap within twice the total variation, with
  the factor 2 approached.
- The identity: L1's measured gain over the floor equals its KL from the floor on real games,
  to rounding, while the KL the other way round does not; and the check scores the same cards
  as RQ1.
"""

import math
from typing import cast

from hypothesis import given
from hypothesis import strategies as st

from fish_agents.b0 import B0
from fish_agents.play import play_game
from fish_research.l1score import score_game
from fish_research.n1 import (
    accuracy_bound,
    chance_right,
    check_game,
    floor,
    kl_bits,
    l1,
    total_variation,
    tv_bound,
)

SEEDS = (1_000_000, 1_000_001, 1_000_002)


def test_the_bounds_closed_forms() -> None:
    assert math.isclose(accuracy_bound(0.01), 0.1177, abs_tol=1e-4)
    assert math.isclose(accuracy_bound(0.05), 0.2633, abs_tol=1e-4)
    assert math.isclose(tv_bound(0.01), accuracy_bound(0.01) / 2)
    assert accuracy_bound(0.0) == 0.0
    assert accuracy_bound(-1.0) == 0.0
    assert accuracy_bound(5.0) == 1.0


distributions = st.lists(st.floats(0.01, 1.0), min_size=2, max_size=6)


def _normal(xs: list[float]) -> list[float]:
    total = sum(xs)
    return [x / total for x in xs]


@given(distributions, st.data())
def test_pinsker_and_the_accuracy_gap(raw: list[float], data: st.DataObject) -> None:
    p = _normal(raw)
    q = _normal(data.draw(st.lists(st.floats(0.01, 1.0), min_size=len(p), max_size=len(p))))
    kl = kl_bits(p, q)
    tv = total_variation(p, q)
    assert tv <= tv_bound(kl) + 1e-12
    gap = chance_right(p, p) - chance_right(q, p)
    assert gap <= 2 * tv + 1e-12
    assert gap <= accuracy_bound(kl) + 1e-12


def test_the_factor_two_is_approached() -> None:
    """p certain of seat 0; q nearly even, leaning to seat 1. The gap is 1 and the total
    variation 0.51, so the gap is 1.96 times it."""
    p, q = [1.0, 0.0], [0.49, 0.51]
    gap = chance_right(p, p) - chance_right(q, p)
    assert gap == 1.0
    assert math.isclose(total_variation(p, q), 0.51)
    assert gap > 1.9 * total_variation(p, q)


def test_kl_and_ties() -> None:
    assert kl_bits([0.5, 0.5], [0.5, 0.5]) == 0.0
    assert kl_bits([1.0, 0.0], [0.5, 0.5]) == 1.0
    assert kl_bits([0.5, 0.5], [1.0, 0.0]) == math.inf
    assert chance_right([0.5, 0.5, 0.0], [1.0, 0.0, 0.0]) == 0.5


def _actions(seed: int) -> list[dict[str, object]]:
    return cast("list[dict[str, object]]", play_game([B0()] * 6, seed)["actions"])


def test_the_identity_on_real_games() -> None:
    """L1 meets the hand sizes, so its measured gain over the floor is its KL from the floor,
    summed over each decision point, to rounding: the check passes whether or not L1 is the
    truth. The other way round it is not an identity."""
    for seed in SEEDS:
        actions = _actions(seed)
        c = check_game(seed, actions)
        assert c.cards > 0
        assert abs(c.gain - c.kl) <= 1e-6 * c.cards
        reverse = check_game(seed, actions, floor, l1)
        assert reverse.gain - reverse.kl < -0.01 * reverse.cards  # a loss, against a KL >= 0
        assert c.right_p - c.right_q <= accuracy_bound(c.gain / c.cards) * c.cards


def test_the_check_scores_rq1s_cards() -> None:
    """The same cards, gain and floor as L1's scoring (docs/l1.md §5)."""
    seed = SEEDS[0]
    actions = _actions(seed)
    c = check_game(seed, actions)
    s = score_game(seed, actions)
    assert c.cards == s.total.cards
    assert math.isclose(c.gain, s.total.floor - s.total.l1, rel_tol=1e-9)
