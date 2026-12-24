"""Tests for fish_research.walk (MMA4; docs/placebo.md §6)."""

import math

import numpy as np
import pytest

from fish_agents.layer2 import Deals, count
from fish_agents.memory import FULL, NONE
from fish_research import walk
from fish_research.features import Table, deduced, synthetic_table
from fish_research.randomplay import log_chances, table_of
from fish_research.synthetic import Player, play, read_record
from fish_research.walk import Crowd, believe, random_askers, turns
from fish_rules.cards import CARDS, SEATS, Hand, Seat, set_of
from fish_rules.events import AskEvent, CallEvent
from fish_rules.rng import SplitMix64

type Hands = tuple[Hand, ...]


def game(agent: str, seed: int) -> tuple[Table, tuple[Hands, ...]]:
    memory = NONE if agent == "b0-v1" else FULL
    return synthetic_table(read_record(play([Player(agent, memory)] * 6, seed)))


@pytest.fixture(scope="module")
def spots() -> list[tuple[Table, int, Seat, Hand]]:
    """Late positions with between 200 and 8,000 fitting deals."""
    out: list[tuple[Table, int, Seat, Hand]] = []
    for agent, first in (("b0-v1", 13_000_000_000), ("b1-v1", 15_000_000_000)):
        for number in range(1, 5):
            table, hands = game(agent, first + number)
            for seen in range(len(table.shown) - 6, 0, -7):
                seat = (number + seen) % 6
                known = deduced(table, seen, seat, hands[seen][seat])
                if 200 <= count(known.constraints).total <= 8_000:
                    out.append((table, seen, seat, hands[seen][seat]))
                    break
    assert len(out) >= 6
    return out


def everyone(table: Table, seen: int, seat: Seat, hand: Hand) -> tuple[list[int], np.ndarray]:
    """The open cards and every deal that fits."""
    known = deduced(table, seen, seat, hand)
    deals = Deals(known.constraints)
    out = np.empty((deals.total, len(CARDS)), dtype=np.int64)
    for n, row in enumerate(out):
        for s, held in enumerate(deals.nth(n)):
            row[list(held)] = s
    return [card for card in CARDS if len(known.possible(card)) > 1], out


def by_hand(table: Table, seen: int, dealt: np.ndarray) -> np.ndarray:
    """The asks-only chance of each deal, one over the cards the asker might have asked for,
    worked out hand by hand."""
    out = np.zeros(len(dealt))
    for n, row in enumerate(dealt):
        where = {card: int(s) for card, s in enumerate(row)}
        for item in table.shown[:seen]:
            event = item.event
            if isinstance(event, AskEvent):
                mine = {card for card, s in where.items() if s == event.asker}
                sets = {set_of(card) for card in mine}
                out[n] -= math.log(sum(set_of(c) in sets and c not in mine for c in where))
                if event.success:
                    where[event.card] = event.asker
            elif isinstance(event, CallEvent):
                where = {c: s for c, s in where.items() if set_of(c) != event.set_id}
    return out


def test_the_chances_are_those_of_the_events(spots) -> None:
    """Against ``randomplay`` for B0s, and against a slow count by hand for asks alone. Both leave
    out what every deal shares."""
    for table, seen, seat, hand in spots:
        _, dealt = everyone(table, seen, seat, hand)
        dealt = dealt[:: max(1, len(dealt) // 40)]
        c = deduced(table, seen, seat, hand).constraints
        rng = np.random.default_rng(0)
        cases: list[tuple[walk.Model, np.ndarray]] = [
            ("B0", log_chances(dealt, table.first, table.shown[:seen])),
            ("ASKERS", by_hand(table, seen, dealt)),
        ]
        for model, want in cases:
            got = Crowd(c, turns(table.first, table.shown[:seen], model), dealt.copy(), rng).total()
            assert got - got[0] == pytest.approx(want - want[0], abs=1e-9)


@pytest.mark.parametrize("model", ["B0", "ASKERS"])
def test_the_crowd_finds_the_exact_belief(spots, model: walk.Model) -> None:
    for table, seen, seat, hand in spots:
        exact, again = believe(table, seen, seat, hand, model, 1, few=10**6)
        assert exact is again
        one, two = believe(table, seen, seat, hand, model, 1, few=0)
        assert one.b2 == pytest.approx(exact.b2)
        assert (one.perfect + two.perfect) / 2 == pytest.approx(exact.perfect, abs=0.05)


def test_deals_no_swap_connects_keep_their_shares() -> None:
    """Positions of a game between forgetful B1s where walking alone was wrong by up to 0.65: the
    likely deals are far apart, and only copying in the right proportions gets their shares."""
    data = play([Player("b1-v1", NONE)] * 6, 15_000_000_000)
    table, hands = synthetic_table(read_record(data))
    for seen in (149, 156, 163, 191):
        seat = seen % 6
        hand = hands[seen][seat]
        exact, _ = believe(table, seen, seat, hand, "ASKERS", 1, few=10**6)
        runs = [believe(table, seen, seat, hand, "ASKERS", n, few=0) for n in range(4)]
        mean = np.mean([part.perfect for pair in runs for part in pair], axis=0)
        assert mean == pytest.approx(exact.perfect, abs=0.03)


def test_a_walk_keeps_to_deals_that_fit_and_its_books_straight(spots) -> None:
    """After many swaps every deal still fits, and every running total equals a fresh count."""
    for table, seen, seat, hand in spots[:4]:
        c = deduced(table, seen, seat, hand).constraints
        what = turns(table.first, table.shown[:seen], "ASKERS")
        rng, draws, deals = np.random.default_rng(3), SplitMix64(3), Deals(c)
        start = np.empty((50, len(CARDS)), dtype=np.int64)
        for row in start:
            for s, held in enumerate(deals.draw(draws)):
                row[list(held)] = s
        people = Crowd(c, what, start, rng)
        moved = 0
        while people.heat < 1:
            people.warm()
            moved += sum(people.step() for _ in range(100))
        assert moved > 100
        fresh = Crowd(c, what, people.dealt.copy(), rng)
        assert (people.held == fresh.held).all()
        assert (people.met == fresh.met).all()
        assert (people.met >= 1).all()
        assert people.open_now == pytest.approx(fresh.open_now)
        assert people.logs == pytest.approx(fresh.logs)
        assert (people.held.sum(axis=2) == c.sizes).all()
        for card in CARDS:
            assert all(c.allowed[card] >> int(s) & 1 for s in people.dealt[:, card])


def test_a_cold_crowd_stays_even(spots) -> None:
    """With none of the chances in, walking leaves an even crowd even: B2's chances, though the
    belief it would warm to is far from them."""
    far = 0.0
    for table, seen, seat, hand in spots:
        cards, dealt = everyone(table, seen, seat, hand)
        exact, _ = believe(table, seen, seat, hand, "ASKERS", 1, few=10**6)
        c = deduced(table, seen, seat, hand).constraints
        rng = np.random.default_rng(2)
        start = dealt[rng.integers(len(dealt), size=4_000)]
        people = Crowd(c, turns(table.first, table.shown[:seen], "ASKERS"), start, rng)
        for _ in range(200):
            people.step()
        now = table_of(people.dealt[:, cards], np.ones(4_000))
        assert now == pytest.approx(exact.b2, abs=0.04)
        far = max(far, float(np.abs(exact.perfect - exact.b2).max()))
    assert far > 0.1


def test_random_askers_ask_at_random_and_call_right() -> None:
    """Every call they make in a window is right, and their asks fall evenly over the legal ones:
    the mean rank of an ask among them is the middle."""
    ranks: list[float] = []
    for seed in range(17_000_000_000, 17_000_000_004):
        table, hands = random_askers(seed)
        for n, item in enumerate(table.shown):
            event = item.event
            if isinstance(event, AskEvent):
                mine = hands[n][event.asker]
                sets = {set_of(card) for card in mine}
                could = [c for c in CARDS if set_of(c) in sets and c not in mine]
                ranks.append((could.index(event.card) + 0.5) / len(could))
            elif isinstance(event, CallEvent):
                assert event.correct
    assert len(ranks) > 200
    assert np.mean(ranks) == pytest.approx(0.5, abs=4 * 0.29 / len(ranks) ** 0.5)


def test_b2s_side_is_exact(spots) -> None:
    table, seen, seat, hand = spots[0]
    counted = count(deduced(table, seen, seat, hand).constraints)
    for part in believe(table, seen, seat, hand, "ASKERS", 5, few=0):
        for n, card in enumerate(part.cards):
            assert part.b2[n].tolist() == pytest.approx([float(counted.p(card, s)) for s in SEATS])
