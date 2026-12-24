"""Tests for fish_research.coherence (MMA8; docs/coherence.md)."""

import itertools
from dataclasses import dataclass
from random import Random

import numpy as np
import pytest

from fish_agents.layer2 import Deals, count, hands_now
from fish_research.coherence import (
    Calibration,
    Table,
    allowed,
    broken_facts,
    check,
    loss,
    scaled,
    size_gap,
    spared,
)
from fish_research.features import deduced, inputs, synthetic_table
from fish_research.synthetic import Player, play, read_record
from fish_research.wholeset import INSIDE, exact, fit
from fish_rules.cards import CARDS, Seat, set_cards
from fish_rules.deduce.scale import scale
from fish_rules.deduce.solve import Deduction
from fish_rules.rng import SplitMix64


@dataclass(frozen=True)
class Spot:
    known: Deduction
    sizes: tuple[int, ...]
    true: list[Seat | None]


@pytest.fixture(scope="module")
def spots() -> list[Spot]:
    out: list[Spot] = []
    for agent, seed in (("b0-v1", 13_000_000_001), ("b1-v1", 15_000_000_001)):
        table, hands = synthetic_table(read_record(play([Player(agent)] * 6, seed)))
        for seen in range(5, len(table.shown), 13):
            seat = seen % 6
            known = deduced(table, seen, seat, hands[seen][seat])
            where = {card: s for s, hand in enumerate(hands[seen]) for card in hand}
            sizes = inputs(table, seen, seat, None).public.hand_sizes
            if (allowed(known.holders).sum(axis=1) > 1).any():
                out.append(Spot(known, sizes, [where.get(card) for card in CARDS]))
    assert len(out) > 8
    return out


def model(spot: Spot, rng: Random) -> Table:
    """A belief that knows nothing of hand sizes: random chances where the rules leave any."""
    can = allowed(spot.known.holders)
    table = np.array([[(0.05 + rng.random() ** 2) * c for c in row] for row in can])
    return table / np.maximum(table.sum(axis=1, keepdims=True), 1e-300)


def b2(spot: Spot) -> Table:
    counted = count(spot.known.constraints)
    return np.array([[w / counted.total for w in counted.ways(card)] for card in CARDS])


def test_scaling_spares_the_same_bits_whoever_holds_the_cards(spots: list[Spot]) -> None:
    """Result 1, on the true deal and on others that fit: the loss falls by exactly the KL
    divergence between the tables, which is never negative."""
    rng, draws = Random(1), SplitMix64(1)
    for spot in spots:
        before = model(spot, rng)
        after = scaled(before, spot.known.holders, spot.sizes)
        check(after, spot.known.holders)
        assert size_gap(after, spot.sizes) == pytest.approx([0] * 6, abs=1e-8)
        won = spared(before, after)
        assert won > 0
        deals = Deals(spot.known.constraints)
        others = [hands_now(spot.known.constraints, deals.draw(draws)) for _ in range(5)]
        for true in (
            spot.true,
            *([next((s for s, h in enumerate(o) if c in h), None) for c in CARDS] for o in others),
        ):
            assert loss(before, true) - loss(after, true) == pytest.approx(won, abs=1e-6)


def test_scaling_the_floor_gives_l1(spots: list[Spot]) -> None:
    for spot in spots:
        can = allowed(spot.known.holders)
        floor = can / np.maximum(can.sum(axis=1, keepdims=True), 1)
        want = np.array(scale(spot.known.holders, spot.sizes).table)
        assert scaled(floor, spot.known.holders, spot.sizes) == pytest.approx(want, abs=1e-7)


def test_b2_fits_together_and_scaling_leaves_it_alone(spots: list[Spot]) -> None:
    for spot in spots:
        table = b2(spot)
        assert size_gap(table, spot.sizes) == pytest.approx([0] * 6, abs=1e-9)
        assert max(broken_facts(table, spot.known.constraints), default=0) < 1e-9
        assert scaled(table, spot.known.holders, spot.sizes) == pytest.approx(table)


def test_a_mean_of_tables_that_fit_together_does_too(spots: list[Spot]) -> None:
    rng = Random(2)
    for spot in spots[:4]:
        runs = [scaled(model(spot, rng), spot.known.holders, spot.sizes) for _ in range(5)]
        assert size_gap(np.mean(runs, axis=0), spot.sizes) == pytest.approx([0] * 6, abs=1e-8)


def test_right_hand_sizes_are_not_enough() -> None:
    """Four cards, two for seat 0 and two for seat 1, and seat 0 asked holding the first or the
    second. Chances 0.4, 0.4, 0.6, 0.6 for seat 0 have the right sizes, yet expect only 0.8 of the
    first two with it. No law gives that; half the way from B2's 0.6, 0.6, 0.4, 0.4 is the edge."""
    ways = [
        (*tuple(0 if card in held else 1 for card in range(4)), 2, 2)
        for held in itertools.combinations(range(4), 2)
        if held != (2, 3)
    ]
    law = dict.fromkeys(ways, 1 / len(ways))
    chances = np.zeros((6, 6))
    chances[:4, 0] = [0.4, 0.4, 0.6, 0.6]
    chances[:4, 1] = 1 - chances[:4, 0]
    chances[4:, 2] = 1
    assert chances.sum(axis=0) == pytest.approx([2, 2, 2, 0, 0, 0])
    assert fit(law, chances).agrees == pytest.approx(INSIDE / 2)


def test_facts_are_broken_by_a_model_that_ignores_them(spots: list[Spot]) -> None:
    """The floor breaks some; every fact is judged by the cards it names."""
    broken = 0
    for spot in spots:
        c = spot.known.constraints
        can = allowed(spot.known.holders)
        floor = can / np.maximum(can.sum(axis=1, keepdims=True), 1)
        got = broken_facts(floor, c)
        assert len(got) == len(c.at_least_one)
        for short, fact in zip(got, c.at_least_one, strict=True):
            assert short == pytest.approx(max(0, 1 - floor[list(fact.cards), fact.seat].sum()))
        broken += sum(short > 0 for short in got)
    assert broken


def test_whole_sets_of_b2_fit(spots: list[Spot]) -> None:
    for spot in spots[:4]:
        table = b2(spot)
        for s in range(9):
            law = exact(spot.known.constraints, s)
            if law:
                assert fit(law, table[list(set_cards(s))]).agrees == 1


def test_calibration_by_hand() -> None:
    """Cards 0 and 1 at seat 0 or 1, said 0.72 and 0.78 for seat 0; card 0 is there and card 1 is
    not. Bin 7 says 0.75 on average and comes true half the time; bin 2 the same the other way."""
    table = np.zeros((54, 6))
    table[0, :2], table[1, :2], table[2, 3] = [0.72, 0.28], [0.78, 0.22], 1
    holders = [0b11, 0b11, 0b1000] + [0] * 51
    true: list[Seat | None] = [0, 1, 3] + [None] * 51
    mark = Calibration()
    mark.add(table, holders, true)
    assert mark.count.tolist() == [0, 0, 2, 0, 0, 0, 0, 2, 0, 0]
    assert mark.error == pytest.approx(0.25)
    only = Calibration()
    only.add(table, holders, true, seats=(1,))
    assert only.count.sum() == 2
    sure = Calibration()
    table[0, :2] = [1, 0]
    sure.add(table, holders, true, seats=(0,))
    assert sure.count[9] == 1


def test_an_even_spread_is_calibrated_by_construction(spots: list[Spot]) -> None:
    """The floor gives a card the same chance at each seat, so all fall in one bin and add up to
    the one seat that has it: an error of 0 for the model that knows least. Counting some seats
    only does not cancel."""
    every, some = Calibration(), Calibration()
    for spot in spots:
        can = allowed(spot.known.holders)
        floor = can / np.maximum(can.sum(axis=1, keepdims=True), 1)
        every.add(floor, spot.known.holders, spot.true)
        some.add(floor, spot.known.holders, spot.true, seats=(0, 1, 2))
    assert every.error == pytest.approx(0, abs=1e-12)
    assert some.error > 0


def test_what_is_refused(spots: list[Spot]) -> None:
    spot = spots[0]
    holders = spot.known.holders
    good = model(spot, Random(3))
    can = allowed(holders)
    card = int(np.flatnonzero(can.sum(axis=1) > 1)[0])
    seat = int(np.flatnonzero(can[card])[0])
    out = int(np.flatnonzero(~can[card])[0])
    for change, message in (
        ({(card, out): 0.1}, "leave none"),
        ({(card, seat): 0.0}, "floor first"),
        ({(card, seat): 5.0}, "sum to 1"),
        ({(card, seat): np.nan}, "a number"),
    ):
        bad = good.copy()
        for cell, value in change.items():
            bad[cell] = value
        with pytest.raises(ValueError, match=message):
            check(bad, holders)
    with pytest.raises(ArithmeticError, match="do not fit"):
        scaled(good, holders, [spot.sizes[0] + 1, *spot.sizes[1:]])
