"""Tests for fish_research.randomplay (MMA4; docs/placebo.md)."""

import math
from dataclasses import replace

import numpy as np
import pytest

from fish_agents.b0 import B0, DECLARE_ODDS
from fish_agents.layer2 import count
from fish_research.features import Shown, Table, deduced, synthetic_table
from fish_research.randomplay import (
    QUIET,
    WINS,
    asks_open,
    believe,
    draw,
    gain,
    gain_on,
    log_chances,
    unbiased,
)
from fish_research.synthetic import Player, play, read_record
from fish_rules.action_index import decode
from fish_rules.cards import CARDS, SEATS, Hand
from fish_rules.engine import apply, legal_actions
from fish_rules.events import (
    Action,
    Ask,
    AskEvent,
    CallEvent,
    ChoiceEvent,
    CloseWindow,
    OpenWindow,
)
from fish_rules.rng import SplitMix64
from fish_rules.state import CallSource, Phase, new_game
from fish_rules.view import project

GAME = 13_000_000_001


@pytest.fixture(scope="module")
def played() -> tuple[Table, tuple[tuple[Hand, ...], ...], tuple[Action, ...]]:
    game = read_record(play([Player("b0-v1")] * 6, GAME))
    return *synthetic_table(game), game.actions


def row(hands: tuple[Hand, ...]) -> np.ndarray:
    out = np.empty((1, len(CARDS)), dtype=np.int64)
    for seat, hand in enumerate(hands):
        out[0, list(hand)] = seat
    return out


def test_two_legal_asks_against_eight() -> None:
    """The audit's example: evenly likely hands with 2 and 8 legal actions, one of which was seen.
    The first is then four times as likely, 0.8 to 0.2."""
    weights = np.array([1 / 2, 1 / 8])
    assert (weights / weights.sum()).tolist() == [0.8, 0.2]


def test_the_chances_are_b0s_own() -> None:
    """At every ask of eight games, the chance used is one over the engine's own number of legal
    actions, for the true deal. In some an opponent has run out of cards."""
    asks = empty = 0
    for seed in range(GAME, GAME + 8):
        game = read_record(play([Player("b0-v1")] * 6, seed))
        table, hands = synthetic_table(game)
        state, seen, before = new_game(seed), 0, 0.0
        for action in game.actions:
            legal = None
            if state.phase is Phase.TURN:
                assert state.current is not None
                legal = len(legal_actions(state, state.current))
                others = [s for s in SEATS if s // 3 != state.current // 3]
                empty += isinstance(action, Ask) and not all(state.hands[s] for s in others)
            state, records = apply(state, action)
            seen += sum(isinstance(r, AskEvent | CallEvent | ChoiceEvent) for r in records)
            now = float(log_chances(row(hands[0]), table.first, table.shown[:seen])[0])
            if isinstance(action, Ask):
                assert legal is not None
                assert now - before == pytest.approx(-math.log(legal))
                asks += 1
            before = now
    assert asks > 100
    assert empty


def test_a_call_by_the_player_to_move_counts_both_ways(played) -> None:
    """From the turn, one over the legal actions if nobody declared; from the window, the same for
    every hand. Anyone else's call, and one in run-out, says nothing of a hand."""
    table, hands, _ = played
    state = new_game(GAME)
    dealt = row(hands[0])
    call = CallEvent(
        0, table.first, 4, CallSource.WINDOW, None, (0,) * 6, correct=False, scored_by=1
    )
    legal = len(legal_actions(state, table.first))

    def chance(event: CallEvent) -> float:
        return math.exp(float(log_chances(dealt, table.first, [Shown(event, None, None)])[0]))

    assert chance(call) == pytest.approx(WINS / 9 + QUIET / legal)
    assert chance(replace(call, caller=(table.first + 1) % 6)) == 1
    assert chance(replace(call, source=CallSource.RUNOUT)) == 1


def test_windows_come_out_as_said() -> None:
    """QUIET and WINS against 40,000 windows of real B0s: nobody declares in 94%, and each seat's
    call comes out as often as another's."""
    rng, b0 = SplitMix64(4), B0()
    wins, tries = [0] * 6, 40_000
    for n in range(tries):
        state, _ = apply(new_game(n % 997), OpenWindow())
        for seat in SEATS:
            index = b0.act(project(state, seat, None), rng)
            state, _ = apply(state, decode(seat, index, state.phase))
        state, _ = apply(state, CloseWindow())
        if state.call is not None:
            wins[state.call.caller] += 1
    assert pytest.approx((1 - 1 / DECLARE_ODDS) ** 6) == QUIET
    assert 1 - sum(wins) / tries == pytest.approx(QUIET, abs=0.005)
    assert all(abs(w / tries - WINS) < 0.003 for w in wins)


def test_asks_open_is_the_engines_count(played) -> None:
    table, hands, _ = played
    for seen in range(0, len(table.shown), 5):
        held = np.zeros((1, 6, 9), dtype=np.int64)
        for seat, hand in enumerate(hands[seen]):
            for card in hand:
                held[0, seat, card // 6] += 1
        for seat in SEATS:
            sets = {card // 6 for card in hands[seen][seat]}
            missing = [c for c in CARDS if c // 6 in sets and c not in hands[seen][seat]]
            assert asks_open(held, seat).tolist() == [len(missing)]


def test_the_even_draws_give_b2(played) -> None:
    table, hands, _ = played
    known = deduced(table, 12, 2, hands[12][2])
    exact = count(known.constraints)
    whole, *_ = believe(table, 12, 2, hands[12][2], 4_000, SplitMix64(1))
    for n, card in enumerate(whole.cards):
        for s in SEATS:
            assert whole.b2[n, s] == pytest.approx(float(exact.p(card, s)), abs=0.04)


def test_the_perfect_belief_is_the_posterior(played) -> None:
    """Weighed by hand from the same draws: each deal played forward by its own chance."""
    table, hands, _ = played
    seen, seat = 10, 4
    known = deduced(table, seen, seat, hands[seen][seat])
    dealt = draw(known.constraints, 200, SplitMix64(9))
    weights = np.exp(log_chances(dealt, table.first, table.shown[:seen]))
    whole, *_ = believe(table, seen, seat, hands[seen][seat], 200, SplitMix64(9))
    card = whole.cards[0]
    want = [weights[dealt[:, card] == s].sum() / weights.sum() for s in SEATS]
    assert whole.perfect[0].tolist() == pytest.approx(want)
    assert whole.worth == pytest.approx(weights.sum() ** 2 / (weights**2).sum())


def test_more_draws_are_not_needed_once_the_bias_is_out(played) -> None:
    """The plain gain falls towards the truth as draws grow; the corrected one is there sooner."""
    table, hands, _ = played
    seen, seat = 14, 1
    hand = hands[seen][seat]
    truth = unbiased(believe(table, seen, seat, hand, 24_000, SplitMix64(77)), gain)
    small = [believe(table, seen, seat, hand, 500, SplitMix64(n)) for n in range(40)]
    plain = np.mean([gain(p[0]) for p in small])
    corrected = np.mean([unbiased(p, gain) for p in small])
    assert abs(corrected - truth) < abs(plain - truth) / 2


def test_the_gain_on_real_cards_averages_to_the_expected_one(played) -> None:
    """Over holders drawn from the perfect belief itself, card by card."""
    table, hands, _ = played
    whole, *_ = believe(table, 14, 1, hands[14][1], 2_000, SplitMix64(3))
    rng = np.random.default_rng(1)
    picks = [[int(rng.choice(6, p=row / row.sum())) for row in whole.perfect] for _ in range(4_000)]
    assert np.mean([gain_on(whole, p) for p in picks]) == pytest.approx(gain(whole), abs=0.05)


def test_nothing_seen_means_nothing_gained(played) -> None:
    table, hands, _ = played
    parts = believe(table, 0, 0, hands[0][0], 100, SplitMix64(1))
    assert [gain(part) for part in parts] == pytest.approx([0, 0, 0])
    assert [part.worth for part in parts] == pytest.approx([100, 50, 50])
