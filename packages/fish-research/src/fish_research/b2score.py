"""B2 scored beside Layer 1's floor and L1: what each step of belief is worth (T5.3; docs/b2.md).

The floor weighs Layer 1's possible holders equally. L1 scales them to the hand sizes. B2
counts whole consistent deals, so it also uses what is joint: a seat that asked holds a card of
the set, and a deal gives each card to one seat. Scored on the same cards, floor - L1 is what
the hand sizes are worth and L1 - B2 what whole deals add, in bits per card.

The cards and decision points are RQ1's, as ``fish_research.l1score`` scores them: at the deal
and after every event, for every seat, every card in play that the seat does not hold and whose
place is not public. Bot games only: nothing here reads the corpus or a locked test set.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final, Literal, cast

import numpy as np

from fish_agents.b0 import B0
from fish_agents.b1 import b1
from fish_agents.b2 import b2
from fish_agents.layer2 import count
from fish_agents.memory import MemorySetting
from fish_agents.play import play_game
from fish_research.l1score import BOOTSTRAP_SEED, RESAMPLES, STAGES
from fish_rules.cards import SEATS
from fish_rules.codec import action_from_data
from fish_rules.deduce.scale import belief
from fish_rules.deduce.solve import deduce
from fish_rules.engine import apply
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.state import State, new_game
from fish_rules.view import latest_event, project

type Bot = Literal["b0", "b1", "b2"]

COMPARISONS: Final = {"hand sizes": (0, 1), "whole deals": (1, 2), "both": (0, 2)}
"""What each gain is the difference of: indices into (floor, L1, B2)."""


@dataclass(frozen=True, slots=True)
class Losses:
    """Summed log loss in bits over ``cards`` scored cards."""

    floor: float = 0.0
    l1: float = 0.0
    b2: float = 0.0
    cards: int = 0

    def __add__(self, other: Losses) -> Losses:
        return Losses(
            self.floor + other.floor,
            self.l1 + other.l1,
            self.b2 + other.b2,
            self.cards + other.cards,
        )

    @property
    def bits(self) -> tuple[float, float, float]:
        """The three losses, in the order ``COMPARISONS`` counts them."""
        return self.floor, self.l1, self.b2


def score_position(
    state: State, last: Event | None, events: Sequence[Event], remembered: int | None = None
) -> Losses:
    """The three models' loss at one decision point, over every seat, each seat's belief using
    its last ``remembered`` events (None: all of them)."""
    public = deduce(project(state, 0, last), events, use_hand=False)
    holder = {card: seat for seat, hand in enumerate(state.hands) for card in hand}
    hidden = [card for card in sorted(holder) if public.known(card) is None]
    recent = events if remembered is None else events[-remembered:] if remembered else ()
    floor = l1 = exact = 0.0
    cards = 0
    for seat in SEATS:
        view = project(state, seat, last)
        mine = deduce(view, recent)
        scaled = belief(view, mine)
        counted = count(mine.constraints)
        for card in hidden:
            if holder[card] != seat:
                floor += math.log2(len(mine.possible(card)))
                l1 -= math.log2(scaled.p(card, holder[card]))
                exact -= math.log2(counted.ways(card)[holder[card]] / counted.total)
                cards += 1
    return Losses(floor, l1, exact, cards)


def score_game(
    seed: int, actions: Sequence[Mapping[str, object]], remembered: int | None = None
) -> tuple[Losses, ...]:
    """The losses by stage (``fish_research.l1score.STAGES``) over the game dealt from ``seed``
    with ``actions``, at the deal and after every action that produces an event."""
    state, last = new_game(seed), None
    events: list[Event] = []
    stages = [Losses() for _ in STAGES]

    def add() -> None:
        in_play = sum(map(len, state.hands))
        stage = next(i for i, (low, high) in enumerate(STAGES) if low <= in_play <= high)
        stages[stage] = stages[stage] + score_position(state, last, events, remembered)

    add()
    for data in actions:
        state, records = apply(state, action_from_data(data))
        last = latest_event(records, last)
        produced = [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
        if produced:
            events += produced
            add()
    return tuple(stages)


def play_and_score(bot: Bot, memory: MemorySetting, seed: int) -> tuple[Losses, ...]:
    """Play six ``bot``s with ``memory`` (B0 has none) from ``seed`` and score the game, each
    seat remembering what the bots do (everything, for B0)."""
    make = {"b0": lambda: B0(), "b1": lambda: b1(memory), "b2": lambda: b2(memory)}[bot]
    record = play_game([make() for _ in SEATS], seed)
    actions = cast("list[Mapping[str, object]]", record["actions"])
    return score_game(seed, actions, None if bot == "b0" else memory.remembered)


@dataclass(frozen=True, slots=True)
class Gain:
    """A gain in bits per card with its 95% game-level bootstrap interval, and by stage (None
    for a stage with no scored cards)."""

    gain: float
    interval: tuple[float, float]
    stages: tuple[float | None, ...]


@dataclass(frozen=True, slots=True)
class Summary:
    """Bits per card for the floor, L1 and B2, the gains between them, and the share of B2's
    whole gain that the hand sizes give, with its interval (None if B2 gains nothing)."""

    games: int
    cards: int
    stage_cards: tuple[int, ...]
    loss: tuple[float, float, float]
    gains: dict[str, Gain]
    hand_size_share: float | None
    share_interval: tuple[float, float] | None


def summarize(
    scores: Sequence[tuple[Losses, ...]], resamples: int = RESAMPLES, seed: int = BOOTSTRAP_SEED
) -> Summary:
    """Pool the games as ratios of totals (bits over cards), as RQ1 pools; the intervals
    resample whole games, the same ones for every gain."""
    if not scores:
        raise ValueError("nothing to summarize")
    stages = [sum((game[i] for game in scores), Losses()) for i in range(len(STAGES))]
    whole = [sum(game, Losses()) for game in scores]
    bits = np.array([game.bits for game in whole])
    cards = np.array([game.cards for game in whole], dtype=float)
    picks = np.random.default_rng(seed).integers(0, len(scores), size=(resamples, len(scores)))
    drawn = bits[picks].sum(axis=1)
    drawn_cards = cards[picks].sum(axis=1)
    total, total_cards = bits.sum(axis=0), cards.sum()

    def interval(values: np.ndarray[tuple[int], np.dtype[np.float64]]) -> tuple[float, float]:
        low, high = np.quantile(values, [0.025, 0.975])
        return float(low), float(high)

    gains = {
        name: Gain(
            gain=float((total[a] - total[b]) / total_cards),
            interval=interval((drawn[:, a] - drawn[:, b]) / drawn_cards),
            stages=tuple((s.bits[a] - s.bits[b]) / s.cards if s.cards else None for s in stages),
        )
        for name, (a, b) in COMPARISONS.items()
    }
    share = share_interval = None
    both = drawn[:, 0] - drawn[:, 2]
    if total[0] > total[2] and both.min() > 0:
        share = float((total[0] - total[1]) / (total[0] - total[2]))
        share_interval = interval((drawn[:, 0] - drawn[:, 1]) / both)
    return Summary(
        games=len(scores),
        cards=int(total_cards),
        stage_cards=tuple(s.cards for s in stages),
        loss=(
            float(total[0] / total_cards),
            float(total[1] / total_cards),
            float(total[2] / total_cards),
        ),
        gains=gains,
        hand_size_share=share,
        share_interval=share_interval,
    )
