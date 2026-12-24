"""Tests for fish_research.budget (C2): the bits of the deal left at each moment of a game,
against closed forms for the deal and the first ask, and a brute force that judges each deal by the
rules alone."""

import importlib.util
import sys
from collections.abc import Sequence
from fractions import Fraction
from functools import cache
from itertools import permutations
from math import comb, log2
from pathlib import Path
from types import ModuleType

import pytest

from fish_agents.layer2 import count_deals
from fish_agents.memory import FULL
from fish_research.budget import DEALS, DEALS_FROM_A_SEAT, Moment, curve, taken
from fish_research.features import Shown, Table, deduced, inputs, scored_cards, synthetic_table
from fish_research.synthetic import Player, play, read_record
from fish_rules.cards import CARDS, SEATS, Hand, set_cards, set_of
from fish_rules.events import AskEvent, CallEvent

type Game = tuple[Table, tuple[tuple[Hand, ...], ...]]


def _game(player: Player, seed: int) -> Game:
    return synthetic_table(read_record(play([player] * 6, seed)))


def _cut(game: Game, seen: int) -> Game:
    table, hands = game
    return Table(table.first, table.shown[:seen]), hands[: seen + 1]


GAMES = {
    "B0": _game(Player("b0-v1"), 18_000_000_000),
    "B1": _game(Player("b1-v1", FULL), 18_000_000_001),
}


FIRST_ASKS = (18_000_000_100, 18_000_000_106)
"""B0 games that open with an ask: a refusal and a success."""


@cache
def _whole(name: str) -> tuple[Moment, ...]:
    """The table's curve over a whole game."""
    return curve(*GAMES[name])


def test_the_deal_has_126_bits_and_five_hidden_hands_87() -> None:
    table, hands = _cut(GAMES["B0"], 0)
    ((start,), (mine,)) = curve(table, hands), curve(table, hands, 3)
    assert (start.deals, mine.deals) == (DEALS, DEALS_FROM_A_SEAT)
    assert (start.seen, start.in_play) == (0, 54)
    assert start.bits == pytest.approx(126.2, abs=0.05)
    assert mine.bits == pytest.approx(log2(DEALS / comb(54, 9)))


def test_the_first_ask_takes_what_its_chance_says() -> None:
    """The asker holds another card of the set and not this one (R.3.2), and the target holds it
    or does not: worked out by hand from an even deal."""
    another = 1 - Fraction(comb(48, 9), comb(53, 9))
    seen = set[bool]()
    for seed in FIRST_ASKS:
        table, hands = _game(Player("b0-v1"), seed)
        first = table.shown[0].event
        assert isinstance(first, AskEvent)
        seen.add(first.success)
        before, after = curve(*_cut((table, hands), 1))
        chance = another * (Fraction(1, 6) if first.success else Fraction(4, 6))
        assert Fraction(after.deals, before.deals) == chance
        assert taken((before, after))[0] == pytest.approx(-log2(chance))
    assert seen == {True, False}


@pytest.mark.parametrize("name", GAMES)
def test_the_bits_never_rise_and_the_events_account_for_them(name: str) -> None:
    table, hands = GAMES[name]
    everyone, mine = _whole(name), curve(table, hands, 2)
    for moments in (everyone, mine):
        assert [m.seen for m in moments] == list(range(len(hands)))
        bits = taken(moments)
        assert min(bits) >= 0
        assert sum(bits) == pytest.approx(moments[0].bits - moments[-1].bits)
        assert moments[-1].deals >= 1  # the true deal always fits
    # a seat's deals are the table's that give it the hand it has
    assert all(m.deals <= t.deals for m, t in zip(mine, everyone, strict=True))


def test_each_moment_stands_alone() -> None:
    """Counting only when the facts change gives what counting every moment gives."""
    table, hands = GAMES["B1"]
    whole = curve(table, hands, 4)
    assert any(b == 0 for b in taken(whole))  # some event was old news
    for seen in range(0, len(hands), 15):
        c = deduced(table, seen, 4, hands[seen][4]).constraints
        assert whole[seen].deals == count_deals(c)
        assert whole[seen].in_play == sum(map(len, hands[seen]))


def _fits(shown: Sequence[Shown], deal: Sequence[set[int]]) -> bool:
    """Would ``deal`` have shown the table exactly this? From the rules, nothing else."""
    held = [set(h) for h in deal]
    for event in (s.event for s in shown):
        if isinstance(event, AskEvent):
            asker, target = held[event.asker], held[event.target]
            if event.card in asker or not asker & set(set_cards(set_of(event.card))):
                return False
            if (event.card in target) != event.success:
                return False
            if event.success:
                target.discard(event.card)
                asker.add(event.card)
        elif isinstance(event, CallEvent):
            for card, holder in zip(set_cards(event.set_id), event.holders, strict=True):
                if card not in held[holder]:
                    return False
                held[holder].discard(card)
    return True


def _brute(game: Game, seen: int, free: Sequence[int]) -> int:
    """How many ways of handing the ``free`` cards round, hand sizes kept, fit what was shown."""
    table, hands = game
    deal = [set(h) for h in hands[0]]
    owners = [next(s for s in SEATS if c in deal[s]) for c in free]
    found = 0
    for seats in set(permutations(owners)):
        trial = [h - set(free) for h in deal]
        for card, seat in zip(free, seats, strict=True):
            trial[seat].add(card)
        found += _fits(table.shown[:seen], trial)
    return found


@pytest.mark.parametrize("name", GAMES)
def test_a_brute_force_from_the_rules_alone_agrees(name: str) -> None:
    """Every way to hand round the cards Layer 1 leaves open, and two it says are settled, so a
    card it settled wrongly would show."""
    table, hands = GAMES[name]
    checked = 0
    for seen in range(len(hands) - 1, 0, -1):
        allowed = deduced(table, seen, 0, None).constraints.allowed
        unsure = [c for c in CARDS if allowed[c].bit_count() > 1]
        if 2 <= len(unsure) <= 6 and _whole(name)[seen].deals > 1:
            settled = [c for c in CARDS if allowed[c].bit_count() == 1]
            free = [*unsure, settled[seen % 7], settled[-1 - seen % 7]]
            assert _whole(name)[seen].deals == _brute(GAMES[name], seen, free), seen
            checked += 1
            if checked == 8:
                break
    assert checked


def test_a_moment_for_every_set_of_hands() -> None:
    table, hands = _cut(GAMES["B0"], 5)
    with pytest.raises(ValueError, match="5 events have 5"):
        curve(table, hands[:-1])


# ---------------------------------------------------------------- scripts/budget.py


def _script() -> ModuleType:
    path = Path(__file__).resolve().parents[3] / "scripts" / "budget.py"
    spec = importlib.util.spec_from_file_location("budget_script", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["budget_script"] = module  # its dataclass looks itself up
    spec.loader.exec_module(module)
    return module


def test_the_script_adds_a_game_up_by_stage_and_kind() -> None:
    script = _script()
    number = 3
    found = script.measure("B0", number)
    table, hands = script.table_of("B0", number)
    everyone, mine = curve(table, hands), curve(table, hands, number)
    assert found.events == len(table.shown) == sum(found.times) == sum(found.times_by_kind)
    lost = everyone[0].bits - everyone[-1].bits
    assert sum(found.took) == pytest.approx(lost)
    assert sum(found.took_by_kind) == pytest.approx(lost)
    opening = [n for n, m in enumerate(everyone[:-1]) if m.in_play >= 37]
    assert found.times[0] == len(opening)  # an event counts in the stage it happened in
    assert found.took[0] == pytest.approx(sum(taken(everyone)[n] for n in opening))
    refused = [n for n, s in enumerate(table.shown)
               if isinstance(s.event, AskEvent) and not s.event.success]  # fmt: skip
    assert found.times_by_kind[1] == len(refused)
    assert found.took_by_kind[1] == pytest.approx(sum(taken(everyone)[n] for n in refused))
    early = [n for n in range(1, len(everyone) - 1) if everyone[n].in_play >= 37]
    assert found.moments[0] == len(early)
    assert found.table_bits[0] == pytest.approx(sum(everyone[n].bits for n in early))
    assert found.seat_bits[0] == pytest.approx(sum(mine[n].bits for n in early))
    assert found.cards[0] == sum(
        len(scored_cards(inputs(table, n, number, None).public, hands[n][number])) for n in early
    )
    assert found.half is not None
    assert everyone[found.half].bits <= everyone[0].bits / 2 < everyone[found.half - 1].bits
    assert [left for left, _, _ in found.reached] == sorted(
        {m.in_play for m in everyone}, reverse=True
    )
    assert all(everyone[at].bits == bits for _, bits, at in found.reached)


def test_the_summary_is_totals_over_totals() -> None:
    script = _script()
    ones, blank = (1, 1, 1), (0, 0, 0)
    parts = {"moments": ones, "seat_bits": blank, "cards": blank, "took": (3.0, 0.0, 0.0),
             "times": (2, 0, 0), "took_by_kind": (1.0, 2.0, 0.0, 0.0),
             "times_by_kind": (1, 1, 0, 0)}  # fmt: skip
    a = script.GameBudget(2, 0.0, 1, ((54, 126.0, 0), (48, 60.0, 1)), table_bits=(4, 2, 0), **parts)
    b = script.GameBudget(6, 4.0, None, ((54, 126.0, 0),), table_bits=(8, 2, 0), **parts)
    found = script.summary([a, b])
    assert found["events a game"][0] == 4
    assert found["games that end with one deal left"] == 1
    assert (found["games that lose half the bits"], found["share of the game by then, median"]) == (
        1,
        0.5,
    )
    assert found["bits left for the table"]["54 to 37"] == [6.0, 4.0, 8.0]
    assert found["bits left for a seat, per scored card"]["18 to 0"] is None
    assert found["bits an event takes"]["54 to 37"] == [1.5] * 3
    assert found["bits an event takes"]["36 to 19"] is None
    assert script.ratio([1, 8], [1, 2])[0] == 3  # totals: not the mean of 1 and 4
    assert found["bits by kind of event"]["card refused"]["an event"][0] == 2
    assert found["when this many cards are first in play"]["48"] == {"games": 1, "bits": [60.0] * 3}
