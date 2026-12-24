"""Tests for fish_research.wholeset (MMA7; docs/wholeset.md)."""

import math
from random import Random

import numpy as np
import pytest

from fish_research.features import deduced, synthetic_table
from fish_research.synthetic import Player, play, read_record
from fish_research.wholeset import (
    INSIDE,
    Holders,
    Law,
    best_call,
    bits,
    card_chances,
    exact,
    fit,
    product,
    rows,
)
from fish_rules.cards import set_cards
from fish_rules.deduce.history import Constraints


@pytest.fixture(scope="module")
def spots() -> list[tuple[Constraints, int, Holders]]:
    """Constraints, a set in play and its true holders, at positions of two bot games."""
    out: list[tuple[Constraints, int, Holders]] = []
    for agent, seed in (("b0-v1", 13_000_000_001), ("b1-v1", 15_000_000_001)):
        table, hands = synthetic_table(read_record(play([Player(agent)] * 6, seed)))
        for seen in (12, 30, 45):
            if seen < len(table.shown):
                c = deduced(table, seen, seen % 6, hands[seen][seen % 6]).constraints
                for s in range(0, 9, 2):
                    if c.in_play[set_cards(s)[0]]:
                        now = hands[seen]
                        true = tuple(next(p for p in range(6) if card in now[p])
                                     for card in set_cards(s))  # fmt: skip
                        out.append((c, s, true))
    return out


def tilted(law: Law, rng: Random) -> dict[Holders, float]:
    """Another law on the same combinations, not of the form ``fit`` gives, and away from the
    edge."""
    weights = {h: p * (0.05 + rng.random() ** 3) for h, p in law.items()}
    total = math.fsum(weights.values())
    return {h: w / total for h, w in weights.items()}


def expected(truth: Law, law: Law) -> float:
    return math.fsum(p * -math.log2(law[h]) for h, p in truth.items() if p)


def test_two_cards_split_between_two_seats() -> None:
    """The audit's example: each card is 1/2 at each seat and either split is as likely. The
    chance of the split is 1/2, not the product's 1/4, and half the product goes to splits that
    cannot happen."""
    law = {(0, 1, 2, 2, 2, 2): 0.5, (1, 0, 2, 2, 2, 2): 0.5}
    alone = product(card_chances(law), law)
    assert list(alone.values()) == [0.25, 0.25]
    assert list(fit(law, card_chances(law)).law.values()) == pytest.approx([0.5, 0.5])


def test_the_product_can_also_be_too_large() -> None:
    law = {(0, 0, 2, 2, 2, 2): 0.1, (1, 1, 2, 2, 2, 2): 0.1,
           (0, 1, 2, 2, 2, 2): 0.4, (1, 0, 2, 2, 2, 2): 0.4}  # fmt: skip
    assert product(card_chances(law), law)[0, 0, 2, 2, 2, 2] == pytest.approx(0.25)


def test_b2s_own_chances_give_b2s_law_back(spots) -> None:
    for c, s, _ in spots:
        law = exact(c, s)
        assert math.fsum(law.values()) == pytest.approx(1)
        same = fit(law, card_chances(law))
        assert same.agrees == 1
        assert same.law == pytest.approx(law)


def test_a_fit_has_the_models_card_chances_and_only_possible_combinations(spots) -> None:
    rng = Random(1)
    for c, s, _ in spots:
        law = exact(c, s)
        chances = card_chances(tilted(law, rng))
        got = fit(law, chances)
        assert got.agrees == 1
        assert got.law.keys() == law.keys()
        assert math.fsum(got.law.values()) == pytest.approx(1)
        assert card_chances(got.law) == pytest.approx(chances, abs=1e-6)


def test_right_card_chances_never_do_worse_than_b2(spots) -> None:
    """Result 2: whatever the true law is, if the card chances are its own, the fit's expected log
    loss is B2's less KL(fit, B2)."""
    rng = Random(2)
    for c, s, _ in spots:
        law = exact(c, s)
        truth = tilted(law, rng)
        got = fit(law, card_chances(truth)).law
        divergence = math.fsum(p * math.log2(p / law[h]) for h, p in got.items() if p)
        assert divergence >= -1e-9
        assert expected(truth, law) - expected(truth, got) == pytest.approx(divergence, abs=1e-5)


def test_wrong_card_chances_cost_their_distance(spots) -> None:
    """Result 2 for a model that is wrong: B2's loss less the fit's is KL(right, B2) less
    KL(right, fit), where ``right`` is the fit of the true card chances."""
    rng = Random(3)
    for c, s, _ in spots[::3]:
        law = exact(c, s)
        truth, model = tilted(law, rng), tilted(law, rng)
        got, right = fit(law, card_chances(model)).law, fit(law, card_chances(truth)).law
        want = expected(right, law) - expected(right, got)
        assert expected(truth, law) - expected(truth, got) == pytest.approx(want, abs=1e-5)


def test_chances_that_fit_no_law_are_moved_towards_b2s() -> None:
    """Two cards, one place for them at seat 0: both cannot be likelier than not to be there."""
    law = {(0, 1, 2, 2, 2, 2): 0.25, (1, 0, 2, 2, 2, 2): 0.25, (1, 1, 2, 2, 2, 2): 0.5}
    chances = card_chances(law)
    chances[:2, :2] = [[0.75, 0.25], [0.75, 0.25]]
    got = fit(law, chances)
    # 0.25 + t (0.75 - 0.25) reaches 0.5, the most both can have, at t = 1/2
    assert got.agrees == pytest.approx(INSIDE / 2)
    assert min(got.law.values()) > 0
    assert card_chances(got.law)[0, 0] == pytest.approx(0.25 + 0.5 * INSIDE / 2)


def test_the_least_likely_allowed_chances_still_fit(spots) -> None:
    """One combination nearly certain: at the edge, where the fit keeps nearly all of it."""
    for c, s, true in spots:
        law = exact(c, s)
        nearly = {h: 1e-7 * p + (1 - 1e-7) * (h == true) for h, p in law.items()}
        got = fit(law, card_chances(nearly))
        assert got.agrees >= INSIDE
        assert got.law[true] > 0.99
        assert min(got.law.values()) >= 0


def test_a_chance_of_zero_leaves_its_combinations_out() -> None:
    law = {(0, 1, 2, 2, 2, 2): 0.2, (1, 0, 2, 2, 2, 2): 0.3, (1, 1, 2, 2, 2, 2): 0.5}
    chances = card_chances(law)
    chances[0, :2] = [0, 1]
    chances[1, :2] = [0.5, 0.5]
    assert list(fit(law, chances).law.values()) == pytest.approx([0, 0.5, 0.5])


def test_the_best_call_is_the_likeliest_for_the_team(spots) -> None:
    law = {(0, 1, 2, 2, 2, 2): 0.2, (1, 0, 2, 2, 2, 2): 0.3, (3, 0, 2, 2, 2, 2): 0.5}
    assert best_call(law, 0) == ((1, 0, 2, 2, 2, 2), 0.3)
    assert best_call(law, 1) is None
    for c, s, true in spots:
        assert bits(exact(c, s), true) >= 0


def test_the_mean_chance_of_the_truth_rewards_overconfidence() -> None:
    """When a set is one of two ways with chances 0.6 and 0.4, a model that says so averages 0.52
    on the truth; one that is certain of the likelier way averages 0.6. The log loss is not
    fooled."""
    honest = 0.6 * 0.6 + 0.4 * 0.4
    assert honest == pytest.approx(0.52)
    nearly_sure = 0.6 * 0.999 + 0.4 * 0.001
    assert nearly_sure > honest
    assert -(0.6 * math.log2(0.999) + 0.4 * math.log2(0.001)) > -(
        0.6 * math.log2(0.6) + 0.4 * math.log2(0.4)
    )


def test_what_is_refused(spots) -> None:
    c, s, _ = spots[0]
    law = exact(c, s)
    good = card_chances(law)
    for bad in (good[:5], good * np.nan, -good):
        with pytest.raises(ValueError, match="six rows"):
            fit(law, bad)
    with pytest.raises(ValueError, match="sum to 1"):
        fit(law, good * 0.9)
    split = {(0, 1, 2, 2, 2, 2): 0.5, (1, 0, 2, 2, 2, 2): 0.5}
    wrong = card_chances(split)
    wrong[0] = [0, 0, 0, 1, 0, 0]
    with pytest.raises(ValueError, match="exclude"):
        fit(split, wrong)
    sure = card_chances(split)
    sure[:2, :2] = [[1, 0], [1, 0]]
    with pytest.raises(ValueError, match="no combination"):
        fit(split, sure)
    assert rows(s, lambda card, seat: card * 10 + seat)[1, 2] == set_cards(s)[1] * 10 + 2
