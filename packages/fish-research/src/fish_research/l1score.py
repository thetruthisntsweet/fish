"""L1 scored against Layer 1's floor (L1 Belief Scaling Plan §3; docs/l1.md; D154).

**What is scored** is exactly what RQ1's floor scores (``fish_server.mde``, docs/mde.md): at
the deal and after every event, for every seat, every card in play that the seat does not
hold and whose place is not public, the log loss in bits of the seat's belief about who holds
it. The floor's belief weights Layer 1's possible holders equally, so its loss for a card is
log2 of their number. L1's is -log2 of the probability ``fish_rules.deduce.scale`` gives the
true holder. Both read the same Layer 1 deduction, so the paired difference is what the hand
sizes add, and nothing else.

**Memory.** By default every seat remembers every event, as the floor does. With
``remembered`` k, each seat's deduction uses only the last k events (0: its view alone); which
cards are scored does not change, since whether a card's place is public does not depend on
any one seat's memory.

**Seats that gained cards.** ``gainers_game`` measures one way L1 can lose: with no memory,
a seat's deduction cannot tell the cards a seat was dealt from the cards it gained by asking,
but every gained card has moved in public, so it is never scored. For each stage it sums,
over the scored cards, the probability L1 and the floor put on seats (other than the scorer)
that have gained cards, beside how often such a seat really holds the card.

**Stages.** Each decision point is put in a stage by how many cards are in play there (all
54 at the deal), so a reader can see where the hand sizes start to matter: hand sizes differ
only after cards change hands.
"""

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final, Literal, cast

import numpy as np

from fish_agents.b0 import B0
from fish_agents.b1 import b1
from fish_agents.memory import MemorySetting
from fish_agents.play import play_game
from fish_rules.cards import SEATS
from fish_rules.codec import action_from_data
from fish_rules.deduce.scale import belief
from fish_rules.deduce.solve import deduce
from fish_rules.engine import apply
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.state import State, new_game
from fish_rules.view import latest_event, project

STAGES: Final = ((37, 54), (19, 36), (0, 18))
"""Stages by cards in play at the decision point, inclusive: the first third of the deck
still in play, the middle, the end."""

BOOTSTRAP_SEED: Final = 20261220
RESAMPLES: Final = 2_000

type Bot = Literal["b0", "b1"]


@dataclass(frozen=True, slots=True)
class Totals:
    """Summed log loss in bits over ``cards`` scored cards."""

    floor: float = 0.0
    l1: float = 0.0
    cards: int = 0

    def __add__(self, other: Totals) -> Totals:
        return Totals(self.floor + other.floor, self.l1 + other.l1, self.cards + other.cards)


@dataclass(frozen=True, slots=True)
class GameScore:
    """One game's totals, overall and by stage, and how many passes L1's scaling took at each
    seat's every decision point (passes -> how often)."""

    total: Totals
    stages: tuple[Totals, ...]
    passes: tuple[tuple[int, int], ...]


def _stage(in_play: int) -> int:
    return next(i for i, (low, high) in enumerate(STAGES) if low <= in_play <= high)


def holder_cards(state: State) -> list[int]:
    """The cards in play."""
    return [card for hand in state.hands for card in hand]


def _recent(events: Sequence[Event], remembered: int | None) -> Sequence[Event]:
    if remembered is None:
        return events
    return events[-remembered:] if remembered else ()


def score_position(
    state: State, last: Event | None, events: Sequence[Event], remembered: int | None = None
) -> tuple[Totals, list[int]]:
    """The floor's and L1's loss at one decision point, over every seat, and L1's passes."""
    public = deduce(project(state, 0, last), events, use_hand=False)
    holder = {card: seat for seat, hand in enumerate(state.hands) for card in hand}
    hidden = [card for card in sorted(holder) if public.known(card) is None]
    floor = l1 = 0.0
    cards = 0
    passes: list[int] = []
    for seat in SEATS:
        view = project(state, seat, last)
        mine = deduce(view, _recent(events, remembered))
        scaled = belief(view, mine)
        passes.append(scaled.passes)
        for card in hidden:
            if holder[card] != seat:
                floor += math.log2(len(mine.possible(card)))
                l1 -= math.log2(scaled.p(card, holder[card]))
                cards += 1
    return Totals(floor, l1, cards), passes


def score_game(
    seed: int, actions: Sequence[Mapping[str, object]], remembered: int | None = None
) -> GameScore:
    """Score the game dealt from ``seed`` with ``actions`` (as a record stores them) at the
    deal and after every action that produces an event (T1.1 §1)."""
    state, last = new_game(seed), None
    events: list[Event] = []
    stages = [Totals() for _ in STAGES]
    passes: Counter[int] = Counter()

    def add() -> None:
        totals, used = score_position(state, last, events, remembered)
        stage = _stage(len(holder_cards(state)))
        stages[stage] = stages[stage] + totals
        passes.update(used)

    add()
    for data in actions:
        state, records = apply(state, action_from_data(data))
        last = latest_event(records, last)
        produced = [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
        if produced:
            events += produced
            add()
    total = Totals()
    for t in stages:
        total = total + t
    return GameScore(total, tuple(stages), tuple(sorted(passes.items())))


@dataclass(frozen=True, slots=True)
class GainerMass:
    """Summed over scored cards: the probability L1 and the floor put on seats that have
    gained cards, how many such cards those seats really hold, and the number of cards."""

    l1: float = 0.0
    floor: float = 0.0
    actual: int = 0
    cards: int = 0

    def __add__(self, other: GainerMass) -> GainerMass:
        return GainerMass(
            self.l1 + other.l1,
            self.floor + other.floor,
            self.actual + other.actual,
            self.cards + other.cards,
        )


def gainer_mass(
    state: State,
    last: Event | None,
    events: Sequence[Event],
    dealt: Mapping[int, int],
    remembered: int | None = 0,
) -> GainerMass:
    """At one decision point, over every seat's scored cards (as ``score_position`` scores
    them): the mass L1 and the floor put on other seats holding cards they were not dealt."""
    public = deduce(project(state, 0, last), events, use_hand=False)
    holder = {card: seat for seat, hand in enumerate(state.hands) for card in hand}
    hidden = [card for card in sorted(holder) if public.known(card) is None]
    gained = {seat for seat, hand in enumerate(state.hands) if any(dealt[c] != seat for c in hand)}
    total = GainerMass()
    for seat in SEATS:
        view = project(state, seat, last)
        mine = deduce(view, _recent(events, remembered))
        scaled = belief(view, mine)
        others = [t for t in sorted(gained) if t != seat]
        for card in hidden:
            if holder[card] != seat:
                possible = mine.possible(card)
                total = total + GainerMass(
                    sum(scaled.p(card, t) for t in others),
                    sum(1 / len(possible) for t in others if t in possible),
                    int(holder[card] in others),
                    1,
                )
    return total


def gainers_game(seed: int, remembered: int | None = 0) -> tuple[GainerMass, ...]:
    """``gainer_mass`` by stage over a B0 game from ``seed``, every seat remembering
    ``remembered`` events (none by default)."""
    actions = cast("list[Mapping[str, object]]", play_game([B0()] * 6, seed)["actions"])
    state, last = new_game(seed), None
    dealt = {card: seat for seat, hand in enumerate(state.hands) for card in hand}
    events: list[Event] = []
    stages = [GainerMass() for _ in STAGES]

    def add() -> None:
        stage = _stage(len(holder_cards(state)))
        stages[stage] = stages[stage] + gainer_mass(state, last, events, dealt, remembered)

    add()
    for data in actions:
        state, records = apply(state, action_from_data(data))
        last = latest_event(records, last)
        produced = [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
        if produced:
            events += produced
            add()
    return tuple(stages)


def play_and_score(bot: Bot, memory: MemorySetting, seed: int) -> GameScore:
    """Play one game of six ``bot``s with ``memory`` (B0 has none) from ``seed`` and score it
    with each seat remembering what the bots remember."""
    agents = [B0()] * 6 if bot == "b0" else [b1(memory) for _ in SEATS]
    record = play_game(agents, seed)
    actions = cast("list[Mapping[str, object]]", record["actions"])
    remembered = None if bot == "b0" else memory.remembered
    return score_game(seed, actions, remembered)


@dataclass(frozen=True, slots=True)
class Summary:
    """Bits per card for the floor and L1, the gain (floor - L1) with a 95% game-level
    bootstrap interval, the gain by stage, and the distribution of L1's passes."""

    games: int
    cards: int
    floor: float
    l1: float
    gain: float
    interval: tuple[float, float]
    stage_gain: tuple[float | None, ...]
    stage_cards: tuple[int, ...]
    passes: tuple[tuple[int, int], ...]


def summarize(
    scores: Sequence[GameScore], resamples: int = RESAMPLES, seed: int = BOOTSTRAP_SEED
) -> Summary:
    """Pool ``scores`` as ratios of totals (bits over cards), as RQ1 pools, and resample games
    for the interval."""
    if not scores:
        raise ValueError("nothing to summarize")
    floor = np.array([s.total.floor for s in scores])
    l1 = np.array([s.total.l1 for s in scores])
    cards = np.array([s.total.cards for s in scores], dtype=float)
    diff = floor - l1
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(scores), size=(resamples, len(scores)))
    gains = diff[picks].sum(axis=1) / cards[picks].sum(axis=1)
    low, high = np.quantile(gains, [0.025, 0.975])
    stage = [Totals() for _ in STAGES]
    passes: Counter[int] = Counter()
    for s in scores:
        stage = [a + b for a, b in zip(stage, s.stages, strict=True)]
        passes.update(dict(s.passes))
    total_cards = int(cards.sum())
    return Summary(
        games=len(scores),
        cards=total_cards,
        floor=float(floor.sum()) / total_cards,
        l1=float(l1.sum()) / total_cards,
        gain=float(diff.sum()) / total_cards,
        interval=(float(low), float(high)),
        stage_gain=tuple((t.floor - t.l1) / t.cards if t.cards else None for t in stage),
        stage_cards=tuple(t.cards for t in stage),
        passes=tuple(sorted(passes.items())),
    )


def quantile(passes: Sequence[tuple[int, int]], q: float) -> int:
    """The smallest pass count with at least a share ``q`` of decision points at or below."""
    total = sum(n for _, n in passes)
    running = 0
    for value, n in passes:
        running += n
        if running >= q * total:
            return value
    raise ValueError("no passes recorded")
