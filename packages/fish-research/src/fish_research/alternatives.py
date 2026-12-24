"""RQ2's alternative hands, and the error from drawing only some of them (MMA2; docs/leakage.md
§10).

The leakage of an ask compares its probability with the acting player's hand to its mean over
the hands that fit what everyone saw and could legally make the ask. ``hands_for`` draws those
hands evenly and independently. ``estimate`` turns ``n`` probabilities into the score, less the
first-order bias of a finite sample. ``needed`` is how many draws keep that bias small.
"""

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np
from numpy.typing import NDArray

from fish_agents.b1 import hit_chance
from fish_agents.layer2 import Deals, hands_now, layer2
from fish_rules.cards import (
    CARDS,
    Card,
    Hand,
    Seat,
    opponent_team,
    set_cards,
    set_of,
    team_of,
    team_seats,
)
from fish_rules.deduce.history import AtLeastOne, Constraints
from fish_rules.deduce.solve import deduce
from fish_rules.events import Event
from fish_rules.rng import SplitMix64
from fish_rules.state import State
from fish_rules.view import project

type Floats = NDArray[np.float64]


def could_ask(c: Constraints, seat: Seat, card: Card) -> Constraints | None:
    """``c`` narrowed to the deals in which ``seat`` may now ask for ``card`` (R.3.2): it holds
    another card of the set and not this one. None if there is no such deal."""
    if c.moved[card] == seat:
        return None
    allowed = list(c.allowed)
    if c.moved[card] is None:
        allowed[card] &= ~(1 << seat)
        if not allowed[card]:
            return None
    others = [other for other in set_cards(set_of(card)) if other != card]
    narrowed = replace(c, allowed=tuple(allowed))
    if any(c.moved[other] == seat for other in others):
        return narrowed
    pool = tuple(o for o in others if c.moved[o] is None and allowed[o] >> seat & 1)
    if not pool:
        return None
    return replace(narrowed, at_least_one=(*c.at_least_one, AtLeastOne(seat, pool)))


class Alternatives:
    """The hands with which ``seat`` could have asked for ``card``, given ``c`` (the public
    view), each deal counted once."""

    def __init__(self, c: Constraints, seat: Seat, card: Card) -> None:
        narrowed = could_ask(c, seat, card)
        if narrowed is None:
            raise ValueError(f"seat {seat} could not have asked for card {card}")
        self.c, self.seat, self.deals = narrowed, seat, Deals(narrowed)

    def draw(self, rng: SplitMix64) -> Hand:
        """One of them, evenly over deals."""
        return hands_now(self.c, self.deals.draw(rng))[self.seat]


@dataclass(frozen=True, slots=True)
class Estimate:
    """An action's score in bits. ``bias`` is the first-order bias taken off, and ``error`` the
    standard error from the draws."""

    score: float
    bias: float
    error: float


def estimate(chance: float, others: Sequence[float] | Floats) -> Estimate:
    """The score of an action with probability ``chance`` under the player's hand and ``others``
    under independent alternative hands."""
    values = np.asarray(others, dtype=np.float64)
    n, mean = len(values), float(values.mean())
    if n < 2 or not (chance > 0 and mean > 0 and (values >= 0).all()):
        raise ValueError("needs two draws or more and positive probabilities")
    relative = float(values.var(ddof=1)) / mean**2
    bias = relative / (2 * n * math.log(2))
    return Estimate(math.log2(chance / mean) - bias, bias, math.sqrt(relative / n) / math.log(2))


def needed(relative: float, bias: float) -> int:
    """The fewest draws whose first-order bias is under ``bias`` bits, when the probabilities'
    variance over their squared mean is ``relative`` on average over actions."""
    return max(2, math.floor(relative / (2 * math.log(2) * bias)) + 1)


def best_asks(
    state: State,
    last: Event | None,
    events: Sequence[Event],
    seat: Seat,
    hand: Hand,
    *,
    exact: bool,
) -> dict[Card, float]:
    """The chance of asking for each card if ``seat`` held ``hand`` and asked as B1 does, by Layer
    1's chances, or, if ``exact``, as B2 does, by Layer 2's: evenly among the likeliest asks. The
    sharpest ways of asking we have."""
    view = replace(project(state, seat, last), hand=hand)
    targets = [t for t in team_seats(opponent_team(team_of(seat))) if state.hands[t]]
    held = {set_of(card) for card in hand}
    cards = [card for card in CARDS if set_of(card) in held and card not in hand]
    if exact:
        counted = layer2(view, events)
        chances = {(t, card): counted.ways(card)[t] for card in cards for t in targets}
    else:
        known = deduce(view, events)
        chances = {(t, card): hit_chance(known, t, card) for card in cards for t in targets}
    top = max(chances.values())
    best = Counter(card for (_, card), chance in chances.items() if chance == top)
    return {card: n / best.total() for card, n in best.items()}
