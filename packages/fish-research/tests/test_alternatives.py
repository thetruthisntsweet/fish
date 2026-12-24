"""Tests for fish_research.alternatives (MMA2; docs/leakage.md §10)."""

import math
from collections import Counter
from collections.abc import Iterator, Sequence
from fractions import Fraction

import numpy as np
import pytest

from fish_agents.b2 import distribution
from fish_agents.layer2 import Deals, hands_now
from fish_agents.memory import FULL
from fish_research.alternatives import Alternatives, best_asks, could_ask, estimate, needed
from fish_research.leakage import actions_of, random_asks
from fish_research.synthetic import Player, play
from fish_rules.action_index import decode
from fish_rules.cards import set_cards, set_of
from fish_rules.codec import action_from_data
from fish_rules.deduce.history import Constraints, constraints
from fish_rules.deduce.solve import deduce
from fish_rules.engine import apply
from fish_rules.events import Ask, AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.rng import SplitMix64
from fish_rules.state import Phase, State, new_game
from fish_rules.view import latest_event, project

B1_GAME = 15_000_000_000


def asks(agent: str, seed: int) -> Iterator[tuple[State, Event | None, list[Event], Ask]]:
    """Each ask of a game between six of ``agent`` with full memory, before it is made."""
    state, last = new_game(seed), None
    events: list[Event] = []
    for data in actions_of(play((Player(agent, FULL),) * 6, seed)):
        action = action_from_data(data)
        if isinstance(action, Ask):
            yield state, last, list(events), action
        state, records = apply(state, action)
        last = latest_event(records, last)
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]


def public(state: State, last: Event | None, events: Sequence[Event]) -> Constraints:
    return constraints(project(state, 0, last), events, use_hand=False)


def test_alternatives_are_the_legal_hands_each_as_often_as_its_deals() -> None:
    """Against every deal that fits the public view, kept if the asker's hand then holds another
    card of the set and not the card itself."""
    checked = 0
    for seed in range(B1_GAME, B1_GAME + 20):
        for state, last, events, ask in asks("b1-v1", seed):
            if sum(map(len, state.hands)) > 18:
                continue
            c = public(state, last, events)
            deals = Deals(c)
            if not 20 <= deals.total <= 1_500:
                continue
            hands = [hands_now(c, deals.nth(n))[ask.seat] for n in range(deals.total)]
            for card in (ask.card, (ask.card + 17) % 54):
                if not c.in_play[card]:
                    continue
                want = Counter(
                    hand
                    for hand in hands
                    if card not in hand and set_of(card) in {set_of(held) for held in hand}
                )
                narrowed = could_ask(c, ask.seat, card)
                if not want:
                    assert narrowed is None or Deals(narrowed).total == 0
                    continue
                assert narrowed is not None
                legal = Deals(narrowed)
                got = Counter(
                    hands_now(narrowed, legal.nth(n))[ask.seat] for n in range(legal.total)
                )
                assert got == want
                checked += 1
            break
        if checked >= 6:
            return
    raise AssertionError


def test_draws_could_have_asked() -> None:
    rng = SplitMix64(1)
    for n, (state, last, events, ask) in enumerate(asks("b1-v1", B1_GAME)):
        if n % 25 == 0:
            others = Alternatives(public(state, last, events), ask.seat, ask.card)
            for _ in range(20):
                hand = others.draw(rng)
                assert len(hand) == len(state.hands[ask.seat])
                assert ask.card not in hand
                assert set_of(ask.card) in {set_of(card) for card in hand}


def test_an_ask_nobody_could_make_is_refused() -> None:
    """A card everyone saw the asker take. Holding it is enough to ask for the rest of its set,
    whatever else they hold."""
    for state, last, events, _ in asks("b1-v1", B1_GAME):
        taken = [e for e in events if isinstance(e, AskEvent) and e.success]
        if taken:
            c = public(state, last, events)
            holder, card = taken[-1].asker, taken[-1].card
            assert could_ask(c, holder, card) is None
            with pytest.raises(ValueError, match="could not have asked"):
                Alternatives(c, holder, card)
            others = [o for o in set_cards(set_of(card)) if o != card and c.moved[o] is None]
            narrowed = could_ask(c, holder, others[0])
            assert narrowed is not None
            assert narrowed.at_least_one == c.at_least_one
            return
    raise AssertionError


def test_the_correction_takes_off_the_first_order_bias() -> None:
    """Probabilities 0.1 and 0.5, evenly: the mean's logarithm is known exactly for every number
    of 0.5s among 20 draws, so the bias before and after is a sum, not a simulation."""
    n, low, high = 20, 0.1, 0.5
    plain = fixed = said = 0.0
    for k in range(n + 1):
        weight = math.comb(n, k) / 2**n
        e = estimate(0.3, [high] * k + [low] * (n - k))
        plain += weight * (e.score + e.bias)
        fixed += weight * e.score
        said += weight * e.bias
    truth = math.log2(0.3 / 0.3)
    relative = 0.04 / 0.09
    assert plain - truth == pytest.approx(relative / (2 * n * math.log(2)), rel=0.05)
    assert said == pytest.approx(plain - truth, rel=0.1)
    assert abs(fixed - truth) < abs(plain - truth) / 10


def test_the_error_is_the_scores_spread() -> None:
    rng = np.random.default_rng(1)
    values = rng.choice([0.05, 0.1, 0.4], size=(3_000, 200))
    found = [estimate(0.2, row) for row in values]
    spread = float(np.std([e.score for e in found]))
    assert np.mean([e.error for e in found]) == pytest.approx(spread, rel=0.05)


def test_a_two_draw_estimate_by_hand() -> None:
    """Mean 0.2 and sample variance 0.02, so half the squared mean."""
    e = estimate(0.4, [0.1, 0.3])
    assert e.bias == pytest.approx(0.5 / (4 * math.log(2)))
    assert e.score == pytest.approx(1 - e.bias)


def test_what_estimate_refuses() -> None:
    for chance, others in ((0.0, [0.1, 0.2]), (0.1, [0.0, 0.0]), (0.1, [0.2]), (0.1, [0.4, -0.1])):
        with pytest.raises(ValueError, match="positive"):
            estimate(chance, others)


def test_needed_is_the_fewest() -> None:
    n = needed(2.0, 0.00062)
    bias = 2.0 / (2 * math.log(2))
    assert bias / n < 0.00062 <= bias / (n - 1)
    assert needed(0.0, 0.00062) == 2


def test_best_asks_are_b1s() -> None:
    """Every ask B1 makes is among the best from its own hand, and there are others."""
    fewer = 0
    for n, (state, last, events, ask) in enumerate(asks("b1-v1", 15_500_000_000)):
        if n % 8 == 0:
            hand = state.hands[ask.seat]
            mine = best_asks(state, last, events, ask.seat, hand, exact=False)
            assert ask.card in mine
            assert math.fsum(mine.values()) == pytest.approx(1)
            fewer += len(mine) < len(random_asks(hand))
    assert fewer >= 5


def test_best_exact_asks_are_b2s() -> None:
    """The chances are B2's own, card by card."""
    for n, (state, last, events, ask) in enumerate(asks("b2-v1", 15_500_000_000)):
        if n % 8 == 0:
            view = project(state, ask.seat, last)
            want: dict[int, Fraction] = {}
            for index, chance in distribution(view, deduce(view, events)).items():
                action = decode(ask.seat, index, Phase.TURN)
                assert isinstance(action, Ask)
                want[action.card] = want.get(action.card, Fraction(0)) + chance
            hand = state.hands[ask.seat]
            mine = best_asks(state, last, events, ask.seat, hand, exact=True)
            assert mine == pytest.approx({card: float(chance) for card, chance in want.items()})
