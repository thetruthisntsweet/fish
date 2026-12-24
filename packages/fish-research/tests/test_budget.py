"""Tests for fish_research.budget (C2): the bits of the deal left at each moment of a game,
against closed forms for the deal and the first ask, and a brute force that judges each deal by the
rules alone."""

from collections.abc import Sequence
from fractions import Fraction
from functools import cache
from itertools import permutations
from math import comb, log2

import pytest

from fish_agents.layer2 import count_deals
from fish_agents.memory import FULL
from fish_research.budget import DEALS, DEALS_FROM_A_SEAT, Moment, curve, taken
from fish_research.features import Shown, Table, deduced, synthetic_table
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
