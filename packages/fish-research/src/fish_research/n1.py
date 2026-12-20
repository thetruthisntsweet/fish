"""N1: what a gain in bits buys for one card (docs/framing.md §4-§5; GT1 and N1 Framing Plan).

For one card at one decision point, let p be the stronger model's belief about who holds it
(B3's) and q the weaker's (B2's).

- **The bound.** If p is the true distribution of the holder given p's inputs, and those inputs
  include everything q uses, the expected gain of p over q is KL(p ‖ q). Pinsker's inequality,
  with the divergence in nats (g bits times ln 2), gives a total variation of at most
  √(g ln 2 / 2) (``tv_bound``). Naming the most likely seat from p rather than q changes the
  chance of being right by at most twice that, √(2 g ln 2) (``accuracy_bound``): the gap is
  p(a) - p(b) for p's choice a and q's b, of which p(a) - q(a) and q(b) - p(b) are each at most
  the total variation, and q(a) ≤ q(b). The factor 2 is approached when q splits almost evenly
  between a and b and p puts all its mass on a. By concavity the bound holds for the average
  over cards with g the average gain.
- **The check** (``check_game``). Over the cards RQ1 scores (``fish_research.l1score``), the
  measured gain against the true holders, beside the average KL(p ‖ q) computed from the two
  beliefs alone. Under the assumption they agree up to sampling error. **The identity**: if p
  is a(card) · b(seat) on Layer 1's allowed entries and meets the hand sizes, as L1 does, and
  log q is likewise a card term plus a seat term there, as the floor's is, p's measured gain
  over q equals its summed KL(p ‖ q) at every decision point exactly, because the truth also
  gives every seat its hand size. So the check can refute the assumption but cannot confirm
  it; L1 against the floor is the example.

A **belief** here is a function from a seat's view and its Layer 1 deduction to each card's
probability for each seat; ``l1`` and ``floor`` are the two built in.
"""

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from fish_rules.cards import SEATS, Card, Seat
from fish_rules.codec import action_from_data
from fish_rules.deduce.scale import belief
from fish_rules.deduce.solve import Deduction, deduce
from fish_rules.engine import apply
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.state import State, new_game
from fish_rules.view import PlayerView, latest_event, project

type Belief = Callable[[PlayerView, Deduction], Callable[[Card, Seat], float]]

TIE: float = 1e-12
"""Probabilities this close count as tied when naming the most likely seat."""


def tv_bound(gain_bits: float) -> float:
    """Pinsker: the largest total variation a gain of ``gain_bits`` allows."""
    return math.sqrt(max(gain_bits, 0.0) * math.log(2) / 2)


def accuracy_bound(gain_bits: float) -> float:
    """The most a gain of ``gain_bits`` can change the chance of naming the holder right:
    twice ``tv_bound``, and never more than 1."""
    return min(1.0, 2 * tv_bound(gain_bits))


def kl_bits(p: Sequence[float], q: Sequence[float]) -> float:
    """KL(p ‖ q) in bits; infinite if p puts mass where q puts none."""
    total = 0.0
    for a, b in zip(p, q, strict=True):
        if a > 0:
            if b <= 0:
                return math.inf
            total += a * math.log2(a / b)
    return total


def total_variation(p: Sequence[float], q: Sequence[float]) -> float:
    return sum(abs(a - b) for a, b in zip(p, q, strict=True)) / 2


def chance_right(named_from: Sequence[float], truth: Sequence[float]) -> float:
    """The chance of naming the holder right by picking the likeliest under ``named_from``,
    ties broken at random, when the holder is distributed as ``truth``."""
    top = max(named_from)
    picks = [i for i, x in enumerate(named_from) if x >= top - TIE]
    return sum(truth[i] for i in picks) / len(picks)


def l1(view: PlayerView, d: Deduction) -> Callable[[Card, Seat], float]:
    """L1 (``fish_rules.deduce.scale``)."""
    return belief(view, d).p


def floor(view: PlayerView, d: Deduction) -> Callable[[Card, Seat], float]:
    """RQ1's floor: Layer 1's possible holders weighted equally."""

    def p(card: Card, seat: Seat) -> float:
        possible = d.possible(card)
        return 1 / len(possible) if seat in possible else 0.0

    return p


@dataclass(frozen=True, slots=True)
class Check:
    """Summed over the scored cards: the measured gain (bits), KL(p ‖ q) (bits), the chance
    of naming the holder right from p and from q, each under the truth, and the cards."""

    gain: float = 0.0
    kl: float = 0.0
    right_p: float = 0.0
    right_q: float = 0.0
    cards: int = 0

    def __add__(self, other: Check) -> Check:
        return Check(
            self.gain + other.gain,
            self.kl + other.kl,
            self.right_p + other.right_p,
            self.right_q + other.right_q,
            self.cards + other.cards,
        )


def check_position(
    state: State, last: Event | None, events: Sequence[Event], p: Belief, q: Belief
) -> Check:
    """At one decision point, every seat with full memory, over the cards RQ1 scores: each
    card in play the seat does not hold and whose place is not public."""
    public = deduce(project(state, 0, last), events, use_hand=False)
    holder = {card: seat for seat, hand in enumerate(state.hands) for card in hand}
    hidden = [card for card in sorted(holder) if public.known(card) is None]
    total = Check()
    for seat in SEATS:
        view = project(state, seat, last)
        d = deduce(view, events)
        bp, bq = p(view, d), q(view, d)
        for card in hidden:
            if holder[card] == seat:
                continue
            ps = [bp(card, s) for s in SEATS]
            qs = [bq(card, s) for s in SEATS]
            true = holder[card]
            truth = [1.0 if s == true else 0.0 for s in SEATS]
            total = total + Check(
                math.log2(ps[true] / qs[true]),
                kl_bits(ps, qs),
                chance_right(ps, truth),
                chance_right(qs, truth),
                1,
            )
    return total


def check_game(
    seed: int, actions: Sequence[Mapping[str, object]], p: Belief = l1, q: Belief = floor
) -> Check:
    """``check_position`` at the deal and after every event of the game dealt from ``seed``
    with ``actions`` (as a record stores them)."""
    state, last = new_game(seed), None
    events: list[Event] = []
    total = check_position(state, last, events, p, q)
    for data in actions:
        state, records = apply(state, action_from_data(data))
        last = latest_event(records, last)
        produced = [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
        if produced:
            events += produced
            total = total + check_position(state, last, events, p, q)
    return total
