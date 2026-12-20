"""The engine's deal and B0's asks against what the rules alone predict (C3; docs/baselines.md).

C3's numbers are exact, so the engine and B0 can be checked against them. The checks are
statistical smoke tests, as A1's chi-square check is: a pass fails to reject. They are marked
``statistical``, left out of the default run and run nightly (``pytest -m statistical``), each
at level ALPHA:

- **The deal**: one (seat, set) pair per deal, rotating with the seed so the deals stay
  independent, against the hand distribution; and how often some team is dealt a whole set.
- **B0's choice of set, at every ask**: given its hand B0 asks uniformly among its legal asks,
  so the set it names follows that hand's ask-direction null at every ask (the number of
  opponents with cards multiplies every set alike and cancels). Each ask's own null is summed
  into expected counts by how many cards of the named set B0 held.
- **The first ask's success**: before any call, the target holds the named card with chance
  exactly 1/5, whatever the asker holds, so whether B0 asks or calls (which does depend on its
  hand) does not bias it.

One check is exact and runs by default: at every B0 ask, the view lists (6 - h) asks per
opponent with cards for each set held h times, 0 < h < 6 (R.3.2), which the null assumes.
"""

from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from fractions import Fraction

import pytest
from scipy.stats import binomtest, chisquare  # pyright: ignore[reportMissingTypeStubs]

from fish_agents.b0 import B0
from fish_agents.base import PolicyStreams
from fish_env.env import FishEnv, seat_of
from fish_research.baselines import (
    FISH,
    ask_null,
    first_ask_success,
    hand_distribution,
    some_team_dealt_a_whole_set,
)
from fish_rules.action_index import decode
from fish_rules.cards import NUM_SETS, SEATS, SETS, team_of
from fish_rules.events import Ask
from fish_rules.state import Phase, new_game
from fish_rules.view import PlayerView

ALPHA = 0.001
DEALS = 20_000
GAMES = 2_000
FIRST_ASKS = 10_000


def held_counts(hand: tuple[int, ...]) -> tuple[int, ...]:
    held = Counter(card // FISH.per_set for card in hand)
    return tuple(held[s] for s in SETS)


@dataclass(frozen=True)
class B0Ask:
    """One of B0's asks: what it held, the set it named, and whether the target held the card
    (the game's first ask, before any call, only)."""

    held: tuple[int, ...]
    named: int
    first_hit: bool | None


def b0_asks(seeds: range, *, first_only: bool = False) -> Iterator[tuple[PlayerView, B0Ask]]:
    """B0's asks in the environment games of ``seeds``, every seat B0, with the view each was
    made from. With ``first_only`` each game stops after its first ask."""
    b0 = B0()
    for seed in seeds:
        game = FishEnv()
        game.reset(seed=seed)
        streams = PolicyStreams(seed)
        first = True
        while game.agents:
            agent = game.agent_selection
            if game.terminations[agent] or game.truncations[agent]:
                game.step(None)
                continue
            seat, view, state = seat_of(agent), game.view(agent), game.game
            index = b0.act(view, streams.for_decision(seat, state.events))
            action = decode(seat, index, view.phase)
            if isinstance(action, Ask):
                clean = first and all(s is None for s in state.scored_by)
                hit = state.holder(action.card) == action.target if clean else None
                yield view, B0Ask(held_counts(view.hand), action.card // FISH.per_set, hit)
                if first_only:
                    break
                first = False
            game.step(index)


def p_value(observed: list[int], expected: list[float]) -> float:
    return float(chisquare(observed, expected).pvalue)  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType, reportAttributeAccessIssue]


def pooled(values: list[float] | list[int], top: int) -> list[float]:
    """Bins 0 to top - 1, and top and above pooled, so no expected count is tiny."""
    return [float(v) for v in values[:top]] + [float(sum(values[top:]))]


# ---------------------------------------------------------------- exact, by default


def test_b0_sees_exactly_the_asks_the_null_counts() -> None:
    """R.3.2: at every ask in 20 games, the view lists (6 - h) asks per opponent with cards for
    each set held h times, 0 < h < 6, and none for other sets."""
    asks = 0
    for view, _ in b0_asks(range(20)):
        asks += 1
        opponents = sum(
            1 for s in SEATS if team_of(s) != team_of(view.seat) and view.hand_sizes[s] > 0
        )
        listed = Counter(
            a.card // FISH.per_set
            for a in (decode(view.seat, i, Phase.TURN) for i in view.legal)
            if isinstance(a, Ask)
        )
        held = held_counts(view.hand)
        assert [listed[s] for s in SETS] == [
            (FISH.per_set - h) * opponents if 0 < h < FISH.per_set else 0 for h in held
        ]
    assert asks > 500


# ---------------------------------------------------------------- statistical, nightly


@pytest.mark.statistical
def test_the_deal_matches_the_hand_distribution() -> None:
    """DEALS deals: the cards of one set in one hand (the pair rotating with the seed) against
    hand_distribution, four or more pooled; and how often some team is dealt a whole set
    against some_team_dealt_a_whole_set (0.184)."""
    tally: Counter[int] = Counter()
    whole = 0
    for seed in range(DEALS):
        hands = new_game(seed).hands
        seat, set_id = seed % len(SEATS), (seed // len(SEATS)) % NUM_SETS
        tally[held_counts(hands[seat])[set_id]] += 1
        team = held_counts(tuple(card for s in (0, 1, 2) for card in hands[s]))
        whole += any(h in (0, FISH.per_set) for h in team)
    expected = [DEALS * float(p) for p in hand_distribution()]
    observed = [tally[k] for k in range(FISH.per_set + 1)]
    assert p_value(pooled(observed, 4), pooled(expected, 4)) > ALPHA, observed  # type: ignore[arg-type]
    chance = float(some_team_dealt_a_whole_set())
    assert binomtest(whole, DEALS, chance).pvalue > ALPHA, whole  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]


@pytest.mark.statistical
def test_b0_names_sets_as_the_ask_direction_null_says() -> None:
    """Every ask in GAMES games: how many cards of the named set B0 held, against the sum of
    each ask's own null; holdings of four or more pooled."""
    observed: Counter[int] = Counter()
    expected = [Fraction(0)] * (FISH.per_set + 1)
    for _, ask in b0_asks(range(GAMES)):
        observed[ask.held[ask.named]] += 1
        for s, p in enumerate(ask_null(ask.held)):
            expected[ask.held[s]] += p
    counts = [observed[h] for h in range(1, FISH.per_set)]
    means = [float(e) for e in expected[1 : FISH.per_set]]
    assert p_value(pooled(counts, 3), pooled(means, 3)) > ALPHA, counts  # type: ignore[arg-type]


@pytest.mark.statistical
def test_the_first_ask_succeeds_one_time_in_five() -> None:
    """The first ask of FIRST_ASKS games, where no call came before it (about 84% of games:
    B0's first turn includes calls, and each seat declares 1 time in 100), against 1/5."""
    hits = [ask.first_hit for _, ask in b0_asks(range(FIRST_ASKS), first_only=True)]
    clean = [hit for hit in hits if hit is not None]
    assert len(clean) > 0.8 * FIRST_ASKS  # B0 calls or declares first in about 16% of games
    chance = float(first_ask_success())
    assert binomtest(sum(clean), len(clean), chance).pvalue > ALPHA, sum(clean) / len(clean)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]
