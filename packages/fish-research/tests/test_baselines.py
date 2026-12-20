"""fish_research.baselines against brute force on small decks, and Fish's figures (C3)."""

import importlib.util
import json
from collections import Counter
from fractions import Fraction
from itertools import combinations, permutations
from pathlib import Path
from types import ModuleType

import pytest

from fish_research.baselines import (
    FISH,
    Asker,
    Shape,
    ask_null,
    ask_success,
    compositions,
    expected_whole_sets,
    first_ask_card_with_opponents,
    first_ask_success,
    hand_distribution,
    hand_holds,
    hand_holds_a_whole_set,
    named_set_distribution,
    named_set_holding,
    set_weights,
    some_team_dealt_a_whole_set,
    team_dealt_set,
)

SCRIPT = Path(__file__).parents[3] / "scripts" / "baselines.py"

TINY = Shape(sets=3, per_set=2, seats_per_team=3, hand=1)
"""Six cards, one to each seat: every one of the 720 deals can be enumerated."""

SMALL = (
    TINY,
    Shape(sets=4, per_set=3, seats_per_team=3, hand=2),
    Shape(sets=2, per_set=6, seats_per_team=3, hand=2),
    Shape(sets=6, per_set=2, seats_per_team=3, hand=2),
    Shape(sets=3, per_set=6, seats_per_team=3, hand=3),
    Shape(sets=4, per_set=3, seats_per_team=1, hand=6),
)
"""Shapes small enough to enumerate every hand and every team split, and odd enough (a hand
that can hold two whole sets; one seat per team) to catch formulas that only work for Fish."""


def set_of(card: int, shape: Shape) -> int:
    return card // shape.per_set


def counts(hand: tuple[int, ...], shape: Shape) -> tuple[int, ...]:
    held = Counter(set_of(card, shape) for card in hand)
    return tuple(held[s] for s in range(shape.sets))


def every_hand(shape: Shape) -> list[tuple[int, ...]]:
    return list(combinations(range(shape.cards), shape.hand))


def every_team(shape: Shape) -> list[tuple[int, ...]]:
    return list(combinations(range(shape.cards), shape.team_cards))


# ---------------------------------------------------------------- the deal, by brute force


@pytest.mark.parametrize("shape", SMALL, ids=str)
def test_the_hand_distribution_counts_every_hand(shape: Shape) -> None:
    hands = every_hand(shape)
    tally = Counter(counts(hand, shape)[0] for hand in hands)
    assert hand_distribution(shape) == tuple(
        Fraction(tally[k], len(hands)) for k in range(shape.per_set + 1)
    )


@pytest.mark.parametrize("shape", SMALL, ids=str)
def test_a_whole_set_in_a_hand_counts_every_hand(shape: Shape) -> None:
    hands = every_hand(shape)
    whole = sum(shape.per_set in counts(hand, shape) for hand in hands)
    assert hand_holds_a_whole_set(shape) == Fraction(whole, len(hands))


@pytest.mark.parametrize("shape", SMALL, ids=str)
def test_whole_sets_dealt_to_teams_count_every_team_split(shape: Shape) -> None:
    """Team 0's cards decide both teams': team 1 holds a set whole when team 0 holds none of it."""
    teams = every_team(shape)
    given, some, whole = 0, 0, 0
    for team in teams:
        held = counts(team, shape)
        given += held[0] == shape.per_set
        both = sum(h in (0, shape.per_set) for h in held)
        whole += both
        some += both > 0
    assert team_dealt_set(shape) == Fraction(given, len(teams))
    assert expected_whole_sets(shape) == Fraction(whole, len(teams))
    assert some_team_dealt_a_whole_set(shape) == Fraction(some, len(teams))


def test_every_deal_of_the_tiny_deck_agrees() -> None:
    """The 720 whole deals of TINY, each a permutation of the cards over the six seats."""
    deals = list(permutations(range(TINY.cards)))
    hands = Counter(counts((deal[0],), TINY)[0] for deal in deals)
    teams = sum(any(h in (0, TINY.per_set) for h in counts(deal[:3], TINY)) for deal in deals)
    assert hand_distribution(TINY) == tuple(Fraction(hands[k], len(deals)) for k in range(3))
    assert some_team_dealt_a_whole_set(TINY) == Fraction(teams, len(deals))


# ---------------------------------------------------------------- asks, by brute force


def legal_asks(hand: tuple[int, ...], shape: Shape, opponents: int) -> list[tuple[int, int]]:
    """R.3.2 listed directly: (opponent, card) for every card the hand lacks of a set it holds a
    card of, to every opponent with cards."""
    held_sets = {set_of(card, shape) for card in hand}
    wanted = [c for c in range(shape.cards) if set_of(c, shape) in held_sets and c not in hand]
    return [(opponent, card) for opponent in range(opponents) for card in wanted]


@pytest.mark.parametrize("shape", SMALL, ids=str)
@pytest.mark.parametrize("opponents", [1, 3])
def test_the_ask_null_matches_the_listed_asks(shape: Shape, opponents: int) -> None:
    for hand in every_hand(shape)[:400]:
        asks = legal_asks(hand, shape, opponents)
        if not asks:
            continue
        named = Counter(set_of(card, shape) for _, card in asks)
        assert ask_null(counts(hand, shape), shape) == tuple(
            Fraction(named[s], len(asks)) for s in range(shape.sets)
        )


@pytest.mark.parametrize("shape", SMALL, ids=str)
def test_the_named_set_distribution_averages_every_hand(shape: Shape) -> None:
    """For each kind of asker, averaging over every hand that can ask, weighted equally."""
    hands = [hand for hand in every_hand(shape) if legal_asks(hand, shape, 1)]
    for asker in Asker:
        out = [Fraction(0)] * (shape.per_set + 1)
        for hand in hands:
            held = counts(hand, shape)
            for s, w in enumerate(set_weights(held, asker, shape)):
                out[held[s]] += w
        assert named_set_distribution(asker, shape) == tuple(x / len(hands) for x in out)


def test_set_weights_list_the_three_askers_for_one_hand() -> None:
    """A Fish hand holding 1, 2, 6 and 0 of the first sets, the rest spread."""
    held = (1, 2, 6, 0, 0, 0, 0, 0, 0)
    assert set_weights(held, Asker.UNIFORM_ASKS, FISH)[:4] == (Fraction(5, 9), Fraction(4, 9), 0, 0)
    assert set_weights(held, Asker.UNIFORM_HELD_SETS, FISH)[:4] == (
        Fraction(1, 2),
        Fraction(1, 2),
        0,
        0,
    )
    assert set_weights(held, Asker.HAND_COUNT, FISH)[:4] == (Fraction(1, 3), Fraction(2, 3), 0, 0)


def test_the_tiny_decks_first_ask_succeeds_as_often_as_hand_over_unseen() -> None:
    """Every deal of TINY, seat 0 asking: each legal ask to an opponent (seats 3 to 5)
    succeeds in 1/5 of deals, as ask_success says."""
    tries = hits = 0
    for deal in permutations(range(TINY.cards)):
        hand = (deal[0],)
        for opponent, card in legal_asks(hand, TINY, 3):
            tries += 1
            hits += deal[3 + opponent] == card
    assert Fraction(hits, tries) == first_ask_success(TINY) == Fraction(1, 5)


# ---------------------------------------------------------------- Fish's figures


def test_fish_hand_distribution() -> None:
    """The row's figures: none 0.315, one 0.426, two 0.208; a hand holds one card of a set on
    average."""
    dist = hand_distribution()
    assert dist[:3] == (Fraction(77572, 245973), Fraction(174537, 409955), Fraction(17028, 81991))
    assert [round(float(p), 3) for p in dist[:3]] == [0.315, 0.426, 0.208]
    assert sum(dist) == 1
    assert sum(k * p for k, p in enumerate(dist)) == 1
    assert hand_holds(6) == Fraction(4, 1229865)
    assert hand_holds_a_whole_set() == 9 * hand_holds(6) == Fraction(36, 1229865)


def test_fish_whole_sets_at_the_deal() -> None:
    assert team_dealt_set() == Fraction(506, 44149)
    assert expected_whole_sets() == 18 * Fraction(506, 44149)
    assert round(float(some_team_dealt_a_whole_set()), 4) == 0.1841


def test_fish_first_ask() -> None:
    assert first_ask_success() == Fraction(1, 5)
    assert first_ask_card_with_opponents() == Fraction(3, 5)
    assert ask_success(9, 45) == Fraction(1, 5)


def test_fish_ask_direction_null() -> None:
    """docs/baselines.md §3: a uniform asker names a set it holds 1.402 cards of, a uniform
    choice of held set 1.495, the hand-count policy 1.755."""
    assert [round(float(named_set_holding(a)), 3) for a in Asker] == [1.402, 1.495, 1.755]
    assert sum(named_set_distribution(Asker.UNIFORM_ASKS)) == 1
    assert named_set_distribution(Asker.UNIFORM_ASKS)[0] == 0
    assert named_set_distribution(Asker.UNIFORM_ASKS)[6] == 0


def test_fish_has_23905_hand_compositions() -> None:
    every = list(compositions())
    assert len(every) == 23905
    assert sum(chance for _, chance in every) == 1


# ---------------------------------------------------------------- refusals


def test_impossible_shapes_and_inputs_are_refused() -> None:
    with pytest.raises(ValueError, match="positive"):
        Shape(sets=0)
    with pytest.raises(ValueError, match="does not deal"):
        Shape(hand=8)
    with pytest.raises(ValueError, match="impossible"):
        ask_success(10, 9)
    with pytest.raises(ValueError, match="impossible"):
        ask_success(0, 0)
    with pytest.raises(ValueError, match="each of 9 sets"):
        ask_null((9,))
    with pytest.raises(ValueError, match="no legal ask"):
        ask_null((0,) * 9)
    with pytest.raises(ValueError, match="no legal ask"):
        set_weights((6, 0, 0, 0, 0, 0, 0, 0, 0), Asker.HAND_COUNT)


def test_a_deck_where_no_hand_can_ask_has_no_named_set() -> None:
    """With one card per set and one card per hand, no hand can ask (R.3.2): every hand is left
    out, and the distribution is undefined."""
    with pytest.raises(ZeroDivisionError):
        named_set_distribution(
            Asker.UNIFORM_ASKS, Shape(sets=6, per_set=1, seats_per_team=3, hand=1)
        )


# ---------------------------------------------------------------- scripts/baselines.py


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("baselines_script", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_script_prints_the_tables_and_writes_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "baselines.json"
    assert load_script().main(["--json", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "| hand holds none of a given set | 77,572 / 245,973 | 0.3154 |" in printed
    assert "| first ask succeeds | 1 / 5 | 0.2000 |" in printed
    assert "| hand holds all six of a given set | 4 / 1,229,865 | 3.25e-06 |" in printed
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["a given team is dealt a given whole set"]["exact"] == "506/44149"
    assert len(data["named set distribution, uniform-asks"]) == 7
