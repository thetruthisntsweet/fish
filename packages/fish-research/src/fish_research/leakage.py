"""What RQ2's leakage score measures, on decisions small enough to be exact, and what a player
who asks at random scores at real ones (MMA2; docs/leakage.md).

``Decision`` is one decision with its hands, actions and probabilities written out as fractions.
Its properties are the quantities of docs/leakage.md, each computed from its own definition, so
the document's results are statements that tests can check.

``ask_leakage`` scores a known way of asking at a real position: the mean score, over the asks it
might make with the asker's true hand, against the hands the public view allows. That is how
D143 scores B2's policy at people's decisions. Three ways of asking are here: ``random_asks``,
B0's; ``hand_count_asks``, which leans to the sets it holds most of; and ``chasing_asks``,
which follows the last ask and uses the hand only for what is legal.
"""

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from functools import cached_property
from typing import Final, cast

from fish_agents.layer2 import Deals, hands_now
from fish_research.l1score import STAGES
from fish_rules.cards import Card, Hand, SetId, set_cards, set_of
from fish_rules.codec import action_from_data
from fish_rules.deduce.history import constraints
from fish_rules.engine import apply
from fish_rules.events import Ask, AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.rng import SplitMix64
from fish_rules.state import State, new_game
from fish_rules.view import latest_event, project


def _log2(x: Fraction) -> float:
    return math.log2(x.numerator) - math.log2(x.denominator)


type Row = tuple[Fraction, ...]


@dataclass(frozen=True)
class Decision:
    """One decision. ``rules[h]`` is hand h's probability under the rules alone (q),
    ``truth[h]`` its true one (p), ``policy[h][a]`` the chance that hand h takes action a (π),
    and ``legal[h][a]`` whether it may. ``model`` is a policy model (π̂); by default, π."""

    rules: Row
    truth: Row
    policy: tuple[Row, ...]
    legal: tuple[tuple[bool, ...], ...]
    model: tuple[Row, ...] = field(default=())

    def __post_init__(self) -> None:
        if not self.model:
            object.__setattr__(self, "model", self.policy)
        rows = [self.rules, self.truth, *self.policy, *self.model]
        if any(sum(row) != 1 or min(row) < 0 for row in rows):
            raise ValueError("every row of probabilities is nonnegative and sums to 1")
        if any(p and not q for p, q in zip(self.truth, self.rules, strict=True)):
            raise ValueError("a hand that occurs is possible under the rules")
        for policy in (self.policy, self.model):
            for chances, may in zip(policy, self.legal, strict=True):
                if any(chance and not ok for chance, ok in zip(chances, may, strict=True)):
                    raise ValueError("an illegal action has probability 0")
        if any(self.policy[h][a] and not self.model[h][a] for h, a in self._pairs):
            raise ValueError("the model gives every action that occurs a positive probability")

    @cached_property
    def _pairs(self) -> tuple[tuple[int, int], ...]:
        """Every hand with every action that occurs with it."""
        return tuple(
            (h, a)
            for h, p in enumerate(self.truth)
            for a, chance in enumerate(self.policy[h])
            if p and chance
        )

    def _mean(self, value: Callable[[int, int], float]) -> float:
        """The mean of ``value`` over hands and actions as they occur."""
        return math.fsum(
            float(self.truth[h] * self.policy[h][a]) * value(h, a) for h, a in self._pairs
        )

    def _legal_share(self, a: int) -> Fraction:
        """q(L_a)."""
        return sum((q for q, may in zip(self.rules, self.legal, strict=True) if may[a]), Fraction())

    def _expected(self, a: int, policy: Sequence[Row]) -> Fraction:
        """The chance of ``a`` if hands followed the rules' distribution."""
        return sum((q * row[a] for q, row in zip(self.rules, policy, strict=True)), Fraction())

    def _occurs(self, a: int) -> Fraction:
        """P(a): how often ``a`` occurs."""
        return sum((p * row[a] for p, row in zip(self.truth, self.policy, strict=True)), Fraction())

    def score(self, h: int, a: int) -> float:
        """The registered score, in bits: the action's probability under the model with hand h,
        over its average with the hands the rules allow that could legally take it."""
        average = self._expected(a, self.model) / self._legal_share(a)
        return _log2(self.model[h][a] / average)

    def update(self, h: int, a: int) -> float:
        """The gain in log probability of hand h, from an observer told only that ``a`` was legal
        to one who sees ``a`` and believes the model; both start from the rules."""
        sees = self.rules[h] * self.model[h][a] / self._expected(a, self.model)
        told = self.rules[h] / self._legal_share(a)
        return _log2(sees) - _log2(told)

    @cached_property
    def mean_score(self) -> float:
        return self._mean(self.score)

    @cached_property
    def information(self) -> float:
        """I(H; A): the mutual information between hand and action."""
        return self._mean(lambda h, a: _log2(self.policy[h][a] / self._occurs(a)))

    @cached_property
    def mismatch(self) -> float:
        """KL(P ‖ q̄): the actions that occur against those expected under the rules."""
        return self._mean(lambda _, a: _log2(self._occurs(a) / self._expected(a, self.policy)))

    @cached_property
    def legality(self) -> float:
        """What learning that the action was legal reveals, starting from the rules."""
        return self._mean(lambda _, a: -_log2(self._legal_share(a)))

    def _posterior(self, h: int, a: int) -> Fraction:
        return self.truth[h] * self.policy[h][a] / self._occurs(a)

    @cached_property
    def ceiling(self) -> float:
        """How far the true posterior is from the rules and legality alone."""
        return self._mean(
            lambda h, a: _log2(self._posterior(h, a) * self._legal_share(a) / self.rules[h])
        )

    @cached_property
    def shortfall(self) -> float:
        """How far the true posterior is from the belief of the observer who trusts the model."""

        def gap(h: int, a: int) -> float:
            believed = self.rules[h] * self.model[h][a] / self._expected(a, self.model)
            return _log2(self._posterior(h, a) / believed)

        return self._mean(gap)

    def hand_blind(self, weights: Row) -> tuple[Row, ...]:
        """The policy that uses the hand only to see what is legal: from each hand, the legal
        actions in proportion to ``weights``, which are positive and the same for every hand."""
        rows: list[Row] = []
        for may in self.legal:
            total = sum((w for w, ok in zip(weights, may, strict=True) if ok), Fraction())
            rows.append(
                tuple(w / total if ok else Fraction() for w, ok in zip(weights, may, strict=True))
            )
        return tuple(rows)

    def choice_gain(self, weights: Row) -> float:
        """How much better the model, which sees the hand, predicts the action than the hand-blind
        policy with ``weights``, in bits. The rules' distribution of hands plays no part."""
        blind = self.hand_blind(weights)
        return self._mean(lambda h, a: _log2(self.model[h][a] / blind[h][a]))


# Real positions.

type Asks = Mapping[Card, float]
"""The chance of asking for each card. A way of asking here picks its target evenly among the
opponents who hold cards, whatever its hand, so the target cancels in the score."""


def _askable(hand: Hand) -> dict[int, list[Card]]:
    """R.3.2: for each set ``hand`` holds a card of, the cards of it that it does not hold."""
    held = frozenset(hand)
    sets = {set_of(card) for card in hand}
    missing = {s: [card for card in set_cards(s) if card not in held] for s in sorted(sets)}
    return {s: cards for s, cards in missing.items() if cards}


def random_asks(hand: Hand) -> Asks:
    """B0's asks: every legal one equally likely."""
    cards = [card for missing in _askable(hand).values() for card in missing]
    return dict.fromkeys(cards, 1 / len(cards)) if cards else {}


def hand_count_asks(hand: Hand) -> Asks:
    """A set in proportion to how many of its cards the hand holds, then a missing card of it
    evenly: the hand-count idea of RQ2's simpler policy model, with no fitted weights."""
    missing = _askable(hand)
    held = {s: 6 - len(cards) for s, cards in missing.items()}
    total = sum(held.values())
    return {c: held[s] / total / len(cards) for s, cards in missing.items() for c in cards}


def chasing_asks(hand: Hand, latest: SetId | None) -> Asks:
    """Fifty times as likely to ask for a card of the set asked for last as for another. It uses
    the hand only for what is legal: what it favours, everyone can see."""
    cards = random_asks(hand)
    weights = {card: 50 if set_of(card) == latest else 1 for card in cards}
    total = sum(weights.values())
    return {card: weight / total for card, weight in weights.items()}


POLICIES: Final[tuple[str, ...]] = ("random", "hand count", "chases last set")


def _policies(events: Sequence[Event]) -> Mapping[str, Callable[[Hand], Asks]]:
    """Each of ``POLICIES`` after ``events``."""
    asked = [set_of(event.card) for event in events if isinstance(event, AskEvent)]
    latest = asked[-1] if asked else None
    ways = (random_asks, hand_count_asks, lambda hand: chasing_asks(hand, latest))
    return dict(zip(POLICIES, ways, strict=True))


DRAWS: Final = 1_000
"""Alternative deals drawn at a position; all of them are used if there are no more than this."""
MIN_HITS: Final = 50
"""Drawing goes on until each ask the asker might make is legal in this many drawn deals ..."""
MAX_DRAWS: Final = 20_000
"""... or this many deals are drawn."""


def ask_leakage(
    state: State,
    last: Event | None,
    events: Sequence[Event],
    rng: SplitMix64,
    draws: int = DRAWS,
) -> dict[str, float]:
    """The mean score, in bits, of each of ``POLICIES`` asking from the current player's true
    hand in ``state``, against hands drawn uniformly from the deals that fit the public view
    (all of them, if at most ``draws``). ``events`` are the game's events so far. A finite sample
    overstates each score; the first-order part of that is taken off, as Research Questions §3.1
    does."""
    asker = state.current
    if asker is None:
        raise ValueError("no one is to act")
    c = constraints(project(state, 0, last), events, use_hand=False)
    deals = Deals(c)
    policies = _policies(events)
    mine = {name: asks(state.hands[asker]) for name, asks in policies.items()}
    wanted = mine["random"].keys()
    hits = dict.fromkeys(wanted, 0)
    sums = {name: dict.fromkeys(wanted, 0.0) for name in POLICIES}
    squares = {name: dict.fromkeys(wanted, 0.0) for name in POLICIES}

    def add(deal: tuple[Hand, ...]) -> None:
        hand = hands_now(c, deal)[asker]
        for name, asks in policies.items():
            for card, chance in asks(hand).items():
                if card in hits:
                    hits[card] += name == "random"
                    sums[name][card] += chance
                    squares[name][card] += chance * chance

    exact = deals.total <= draws
    if exact:
        for number in range(deals.total):
            add(deals.nth(number))
    else:
        drawn = 0
        while drawn < draws or (min(hits.values()) < MIN_HITS and drawn < MAX_DRAWS):
            add(deals.draw(rng))
            drawn += 1
    scores: dict[str, float] = {}
    for name, asks in mine.items():
        bits = 0.0
        for card, chance in asks.items():
            n = hits[card]
            if not n:
                # Too rare to have been drawn: legal with almost no hand but this one.
                continue
            mean = sums[name][card] / n
            bits += chance * math.log2(chance / mean)
            if not exact:
                spread = max(0.0, squares[name][card] / n / mean**2 - 1)
                bits -= chance * spread / (2 * n * math.log(2))
        scores[name] = bits
    return scores


@dataclass(frozen=True, slots=True)
class AskScores:
    """Bits per policy and the number of decisions, for one stage of one game."""

    bits: Mapping[str, float]
    asks: int


def score_game(
    seed: int, actions: Sequence[Mapping[str, object]], every: int = 1, draws: int = DRAWS
) -> tuple[AskScores, ...]:
    """``ask_leakage`` at every ``every``-th ask of the game dealt from ``seed`` with
    ``actions``, before the ask, summed by stage (``fish_research.l1score.STAGES``)."""
    state, last = new_game(seed), None
    events: list[Event] = []
    bits: list[dict[str, float]] = [dict.fromkeys(POLICIES, 0.0) for _ in STAGES]
    counts = [0 for _ in STAGES]
    asks = 0
    for data in actions:
        action = action_from_data(data)
        if isinstance(action, Ask):
            if asks % every == 0:
                in_play = sum(map(len, state.hands))
                stage = next(i for i, (low, high) in enumerate(STAGES) if low <= in_play <= high)
                scores = ask_leakage(state, last, events, SplitMix64(seed ^ asks << 40), draws)
                for name, value in scores.items():
                    bits[stage][name] += value
                counts[stage] += 1
            asks += 1
        state, records = apply(state, action)
        last = latest_event(records, last)
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
    return tuple(AskScores(b, n) for b, n in zip(bits, counts, strict=True))


def first_ask_score(hand: Hand) -> float:
    """What ``ask_leakage`` gives a random asker with ``hand`` at the first ask of a game, exactly
    (docs/leakage.md, Result 5): log2 of the mean number of legal asks over this hand's."""
    held = len({set_of(card) for card in hand})
    return math.log2(sum(p * (6 * k - 9) for k, p in _SETS_TOUCHED.items()) / (6 * held - 9))


def _sets_touched() -> dict[int, float]:
    """How many sets nine cards from 54 touch, with the probability of each number."""
    ways = {(0, 0): 1}
    for _ in range(9):
        following: dict[tuple[int, int], int] = {}
        for (cards, sets), n in ways.items():
            for more in range(min(6, 9 - cards) + 1):
                key = (cards + more, sets + (more > 0))
                following[key] = following.get(key, 0) + n * math.comb(6, more)
        ways = following
    return {k: n / math.comb(54, 9) for (cards, k), n in ways.items() if cards == 9}


_SETS_TOUCHED: Final = _sets_touched()


def first_ask_mean() -> float:
    """The mean of ``first_ask_score`` over deals: 0.029 bits."""
    asks = {k: 6 * k - 9 for k in _SETS_TOUCHED}
    mean = math.fsum(p * asks[k] for k, p in _SETS_TOUCHED.items())
    return math.log2(mean) - math.fsum(p * math.log2(asks[k]) for k, p in _SETS_TOUCHED.items())


def actions_of(record: Mapping[str, object]) -> Sequence[Mapping[str, object]]:
    """A game record's actions."""
    return cast("Sequence[Mapping[str, object]]", record["actions"])
