"""What H1d and H2d measure (docs/timing.md §7 to §9; MMA12), on small worlds counted in full.

A world is a table: the probability of each combination of named variables. X is where a hidden
card is, C and A are public choices, W a public wait, Z who the player is. "Best" beliefs are the
world's own conditional probabilities. The identities are checked on random worlds, and each
counterexample is one world.
"""

import itertools
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from math import log2
from random import Random

import pytest

type World = dict[tuple[int, ...], float]
type Belief = Callable[[tuple[int, ...]], float]


def random_world(rng: Random, sizes: Sequence[int]) -> World:
    weights = {k: rng.random() ** 3 for k in itertools.product(*map(range, sizes))}
    total = sum(weights.values())
    return {k: w / total for k, w in weights.items()}


def marginal(p: World, names: Sequence[int]) -> dict[tuple[int, ...], float]:
    out: dict[tuple[int, ...], float] = defaultdict(float)
    for k, w in p.items():
        out[tuple(k[i] for i in names)] += w
    return out


def best(p: World, x: Sequence[int], given: Sequence[int]) -> Belief:
    """The world's own p(x | given), as a function of a full outcome."""
    joint, base = marginal(p, [*x, *given]), marginal(p, given)
    return lambda k: joint[tuple(k[i] for i in (*x, *given))] / base[tuple(k[i] for i in given)]


def loss(p: World, belief: Belief) -> float:
    return -sum(w * log2(belief(k)) for k, w in p.items() if w)


def info(p: World, x: Sequence[int], y: Sequence[int], given: Sequence[int] = ()) -> float:
    """I(x; y | given) in bits."""
    return loss(p, best(p, x, given)) - loss(p, best(p, x, [*y, *given]))


def world(outcomes: Mapping[tuple[int, ...], float]) -> World:
    assert sum(outcomes.values()) == pytest.approx(1)
    return dict(outcomes)


def even(outcomes: Sequence[tuple[int, ...]]) -> World:
    return world({k: 1 / len(outcomes) for k in outcomes})


BITS = (0, 1)
SEEDS = range(20)


# ---------------------------------------------------------------- H1d


@pytest.mark.parametrize("seed", SEEDS)
def test_the_timing_gain_is_information_plus_the_difference_in_misfit(seed: int) -> None:
    """Result 1. X, C, W = 0, 1, 2, with two wrong models."""
    rng = Random(seed)
    p = random_world(rng, (3, 2, 3))
    other = random_world(rng, (3, 2, 3))
    full, blind = best(other, [0], [1, 2]), best(other, [0], [1])
    gain = loss(p, blind) - loss(p, full)
    misfit_blind = loss(p, blind) - loss(p, best(p, [0], [1]))
    misfit_full = loss(p, full) - loss(p, best(p, [0], [1, 2]))
    assert min(misfit_blind, misfit_full) >= 0
    assert gain == pytest.approx(info(p, [0], [2], [1]) + misfit_blind - misfit_full)


@pytest.mark.parametrize("seed", SEEDS)
def test_the_timing_gain_splits_into_the_hand_and_the_player(seed: int) -> None:
    """Result 2. X, C, W, Z = 0, 1, 2, 3."""
    p = random_world(Random(seed), (2, 2, 3, 2))
    direct = info(p, [0], [2], [1, 3])
    player = info(p, [0], [3], [1]) - info(p, [0], [3], [1, 2])
    assert direct >= -1e-12
    assert info(p, [0], [2], [1]) == pytest.approx(direct + player)


def test_a_wait_can_help_only_by_saying_who_is_playing() -> None:
    """Half the players show X with their choice and half show its opposite. Each kind has its
    own speed, whatever the cards. Knowing the player, the wait says nothing; not knowing them,
    it is worth a whole bit."""
    p = even([(x, x ^ z, z, z) for x in BITS for z in BITS])  # W = Z
    assert info(p, [0], [1]) == pytest.approx(0)
    assert info(p, [0], [2], [1, 3]) == pytest.approx(0)
    assert info(p, [0], [2], [1]) == pytest.approx(1)


# ---------------------------------------------------------------- H2d


@pytest.mark.parametrize("seed", SEEDS)
def test_h2d_is_the_change_in_the_timing_gain(seed: int) -> None:
    """Result 3. X, C, V, A, W = 0..4: earlier choices C and waits V, then A and its wait W."""
    p = random_world(Random(seed), (2, 2, 2, 2, 2))
    x, c, v, a, w = ([i] for i in range(5))

    def l(*given: int) -> float:  # noqa: E743
        return loss(p, best(p, x, given))

    h2d = (l(1) - l(1, 3)) * -1 + (l(1, 2) - l(1, 2, 3, 4))
    assert h2d == pytest.approx(info(p, x, v + w, c + a) - info(p, x, v, c))
    current = info(p, x, w, c + v + a)
    interplay = info(p, x, a, c + v) - info(p, x, a, c)
    assert current >= -1e-12
    assert h2d == pytest.approx(current + interplay)
    # the wait of this action hidden from the same model: the current part alone
    assert l(1, 2, 3) - l(1, 2, 3, 4) == pytest.approx(current)


def _h2d(p: World) -> tuple[float, float]:
    """H2d, and the part from the current wait, for X, V, A, W = 0..3."""
    h2d = info(p, [0], [1, 3], [2]) - info(p, [0], [1])
    return h2d, info(p, [0], [3], [1, 2])


def test_h2d_can_be_negative_when_every_wait_was_informative() -> None:
    """The first wait gives X away; then the choice does, openly. H2d is -1 bit, because the
    timing-blind model catches up."""
    p = even([(x, x, x, x) for x in BITS])
    assert _h2d(p) == pytest.approx((-1, 0))


def test_h2d_can_be_positive_when_the_current_wait_is_noise() -> None:
    """The choice is X scrambled by the earlier wait, so it means something only to a model that
    saw that wait. H2d is 1 bit though the action's own wait is a coin toss."""
    p = even([(x, v, x ^ v, w) for x in BITS for v in BITS for w in BITS])
    assert _h2d(p) == pytest.approx((1, 0))


def test_scoring_only_the_cards_the_actor_holds_rewards_a_bias() -> None:
    """X = 1 if the actor holds the card, as likely as not, and nothing is informative. A model
    that always says 0.9 looks 0.85 bits better on the cards the actor holds, and is 0.74 worse
    over every card. So H2d scores every hidden card on whether the actor holds it."""
    said = {1: 0.9, 0: 0.1}
    assert log2(said[1] / 0.5) == pytest.approx(0.848, abs=1e-3)
    assert sum(0.5 * log2(q / 0.5) for q in said.values()) == pytest.approx(-0.737, abs=1e-3)


# ---------------------------------------------------------------- what neither measures


def test_a_policy_given_the_wait_answers_another_question() -> None:
    """H, A, W = 0, 1, 2. The wait gives the hand away and the choice is always the same: what
    the choice says given the wait is 0, what the wait says given the choice is 1 bit."""
    p = even([(h, 0, h) for h in BITS])
    assert info(p, [0], [1], [2]) == pytest.approx(0)
    assert info(p, [0], [2], [1]) == pytest.approx(1)


@pytest.mark.parametrize("seed", SEEDS)
def test_what_the_wait_adds_is_both_less_the_choice(seed: int) -> None:
    p = random_world(Random(seed), (3, 2, 3))
    assert info(p, [0], [2], [1]) == pytest.approx(info(p, [0], [1, 2]) - info(p, [0], [1]))


# ---------------------------------------------------------------- the shuffled control


def test_shuffling_a_players_waits_can_hurt_when_waits_only_show_the_player() -> None:
    """X, C, D1, D2, W1, W2, Z = 0..6. As in the player example, but a player's speed is relative
    to how hard each decision is: W = D xor Z. Given the player the waits say nothing of X, yet
    swapping a player's two waits, half the time, costs the best model bits. So a loss from
    shuffling does not show that waits follow the hand."""
    p = even(
        [(x, x ^ z, d, e, d ^ z, e ^ z, z) for x in BITS for z in BITS for d in BITS for e in BITS]
    )
    assert info(p, [0], [4, 5], [1, 2, 3, 6]) == pytest.approx(0)
    assert info(p, [0], [4, 5], [1, 2, 3]) == pytest.approx(1)
    swapped: World = defaultdict(float)
    for (x, c, d, e, v, w, z), weight in p.items():
        swapped[x, c, d, e, v, w, z] += weight / 2
        swapped[x, c, d, e, w, v, z] += weight / 2
    assert info(swapped, [0], [4, 5], [1, 2, 3]) < 1 - 0.1


def test_shuffling_changes_nothing_if_only_the_pace_matters() -> None:
    """If a model's belief depends on a player's waits only as a collection, not on which came
    when, shuffling them leaves its loss as it was. X, W1, W2 = 0, 1, 2."""
    p = random_world(Random(1), (2, 3, 3))
    pace = {(x, total): (1 + x * total) / (2 + total) for x in BITS for total in range(5)}
    swapped: World = {}
    for (x, v, w), weight in p.items():
        swapped[x, w, v] = weight

    def belief(k: tuple[int, ...]) -> float:
        return pace[k[0], k[1] + k[2]]

    assert loss(p, belief) == pytest.approx(loss(swapped, belief))
