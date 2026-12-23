"""Does the hand help predict a player's choice, beyond which asks it makes legal? (MMA2;
docs/leakage.md §8.)

At the asks of six-B1 games, a choice is sampled from a known way of asking (``ASKERS``): some
use the hand only for what is legal, some use more. Two models of the choice are fitted on some
games and compared on others. Both know which asks are legal and see the public features; one
also sees the hand's. The mean of the log ratio of their probabilities for the choice made is
the choice gain, in bits per ask.

The models are nested logits over the cards that may be asked for: a set, then a card of it. One
number, ``nesting`` between 0 and 1, says how much a set's chance grows with how many of its
cards may be asked for: at 1 every card competes with every other, at 0 the set is chosen first.
Both are ways of playing that use the hand only for what is legal. The legal asks enter only as
the list of what can be chosen, never as a feature, since they give most of the hand away. The
models stand in for B3's policy head only to show what the comparison measures.
"""

import math
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, cast

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import minimize

from fish_agents.b1 import certain_calls, hit_chance
from fish_agents.memory import FULL
from fish_research.leakage import Asks, actions_of, hand_count_asks, random_asks
from fish_research.synthetic import Player, play
from fish_rules.cards import Card, Hand, Seat, opponent_team, set_cards, set_of, team_of, team_seats
from fish_rules.codec import action_from_data
from fish_rules.deduce.solve import Deduction, deduce
from fish_rules.engine import apply
from fish_rules.events import Ask, AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.state import State, new_game
from fish_rules.view import latest_event, project

PUBLIC: Final = (
    "set asked for last",
    "asks for the set",
    "own asks for the set",
    "card asked for before",
    "card asked for last",
    "chance, public",
    "certain, public",
    "chance squared, public",
    *(f"set {s}" for s in range(8)),
)
"""What both models see of each card, besides that it may be asked for."""
OWN: Final = ("cards held", "cards held squared", "chance", "chance squared", "certain")
"""What only the model that sees the hand sees."""

HIDDEN: Final[Mapping[str, tuple[str, ...]]] = {
    "nothing": (),
    "last ask": ("set asked for last", "card asked for last"),
    "all asks": PUBLIC[:5],
}
"""Public features taken from both models, to see what happens when they cannot see a habit."""


def _favouring(hand: Hand, weight: Callable[[Card], float]) -> Asks:
    cards = random_asks(hand)
    total = math.fsum(map(weight, cards))
    return {card: weight(card) / total for card in cards}


def _set_first(hand: Hand) -> Asks:
    """One of the sets it may ask for, evenly, then a card of it, evenly."""
    cards = random_asks(hand)
    missing = Counter(map(set_of, cards))
    return {card: 1 / len(missing) / missing[set_of(card)] for card in cards}


def _likeliest(state: State, seat: Seat, mine: Deduction) -> Asks:
    """B1's asks from ``seat``: the likeliest to succeed. Random if it would call instead."""
    hand = state.hands[seat]
    if certain_calls(seat, mine, state.scored_by):
        return random_asks(hand)
    chances = {
        (target, card): hit_chance(mine, target, card)
        for target in _opponents(state, seat)
        for card in random_asks(hand)
    }
    best = [ask for ask, chance in chances.items() if chance == max(chances.values())]
    return {card: n / len(best) for card, n in Counter(card for _, card in best).items()}


def _opponents(state: State, seat: Seat) -> list[Seat]:
    return [t for t in team_seats(opponent_team(team_of(seat))) if state.hands[t]]


@dataclass(frozen=True, slots=True)
class Choice:
    """One ask: the two models' features of each card that might be asked for (public first),
    each card's set, the features of each set, and, for each of ``ASKERS``, the row of the card it
    asked for. A set's features are the means over all six of its cards, not over those that may be
    asked for, which would tell the hand-blind model about the hand."""

    features: NDArray[np.float64]
    sets: NDArray[np.int64]
    of_set: NDArray[np.float64]
    chosen: Mapping[str, int]


HAND_BLIND: Final = (
    "random",
    "random set, then card",
    "last set x5",
    "last set x50",
    "busy sets",
    "two favourite sets",
)
"""Askers who use the hand only for what is legal."""
HABITS: Final = HAND_BLIND[2:]
"""Those of them with a public habit."""
HAND_READING: Final = ("fuller sets", "likeliest ask")
"""Askers whose choice depends on more of it."""
ASKERS: Final = (*HAND_BLIND, *HAND_READING)


def _ways(
    state: State, seat: Seat, mine: Deduction, asked: Counter[int], latest: int | None
) -> dict[str, Asks]:
    hand = state.hands[seat]

    def favour_latest(times: float) -> Asks:
        return _favouring(hand, lambda card: times if set_of(card) == latest else 1)

    return {
        "random": random_asks(hand),
        "random set, then card": _set_first(hand),
        "last set x5": favour_latest(5),
        "last set x50": favour_latest(50),
        "busy sets": _favouring(hand, lambda card: 1 + asked[set_of(card)]),
        "two favourite sets": _favouring(hand, lambda card: 5 if set_of(card) in (0, 8) else 1),
        "fuller sets": hand_count_asks(hand),
        "likeliest ask": _likeliest(state, seat, mine),
    }


def choice_at(
    state: State, last: Event | None, events: Sequence[Event], rng: np.random.Generator
) -> Choice:
    """The current player's position as the models see it, with a choice by each asker."""
    seat = state.current
    assert seat is not None
    hand = state.hands[seat]
    cards = sorted(random_asks(hand))
    asks = [event for event in events if isinstance(event, AskEvent)]
    asked = Counter(set_of(ask.card) for ask in asks)
    by_seat = Counter(set_of(ask.card) for ask in asks if ask.asker == seat)
    before = {ask.card for ask in asks}
    latest = asks[-1].card if asks else None
    latest_set = None if latest is None else set_of(latest)
    public = deduce(project(state, 0, last), events, use_hand=False)
    mine = deduce(project(state, seat, last), events)
    held = Counter(map(set_of, hand))
    targets = _opponents(state, seat)

    def chance(deduction: Deduction, card: Card) -> float:
        return float(max(hit_chance(deduction, target, card) for target in targets))

    def features(card: Card) -> list[float]:
        s, p, q = set_of(card), chance(public, card), chance(mine, card)
        return [
            s == latest_set, math.log1p(asked[s]), math.log1p(by_seat[s]), card in before,
            card == latest, p, p >= 1, p * p, *(s == k for k in range(8)),
            held[s], held[s] ** 2 / 6, q, q * q, q >= 1,
        ]  # fmt: skip

    of_set = np.zeros((9, len(PUBLIC) + len(OWN)))
    for s in {set_of(card) for card in cards}:
        of_set[s] = np.mean([features(card) for card in set_cards(s)], axis=0)
    chosen: dict[str, int] = {}
    for name, asks_for in _ways(state, seat, mine, asked, latest_set).items():
        chances = np.array([asks_for.get(card, 0.0) for card in cards])
        chosen[name] = int(rng.choice(len(cards), p=chances / chances.sum()))
    return Choice(
        np.array([features(card) for card in cards], dtype=float),
        np.array([set_of(card) for card in cards]),
        of_set,
        chosen,
    )


def game_choices(seed: int) -> list[Choice]:
    """A choice by each of ``ASKERS`` at every ask of six full-memory B1s' game from ``seed``."""
    state, last = new_game(seed), None
    events: list[Event] = []
    rng = np.random.default_rng(seed)
    choices: list[Choice] = []
    for data in actions_of(play((Player("b1-v1", FULL),) * 6, seed)):
        action = action_from_data(data)
        if isinstance(action, Ask):
            choices.append(choice_at(state, last, events, rng))
        state, records = apply(state, action)
        last = latest_event(records, last)
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
    return choices


@dataclass(frozen=True, slots=True)
class Packed:
    """Choices as arrays: features padded to the longest, which rows are real and their sets, the
    sets' own features, and the game each came from."""

    features: NDArray[np.float64]
    real: NDArray[np.bool_]
    sets: NDArray[np.int64]
    of_set: NDArray[np.float64]
    chosen: Mapping[str, NDArray[np.int64]]
    game: NDArray[np.int64]


def pack(games: Iterable[Sequence[Choice]]) -> Packed:
    each = [(number, choice) for number, game in enumerate(games) for choice in game]
    longest = max(len(choice.features) for _, choice in each)
    features = np.zeros((len(each), longest, len(PUBLIC) + len(OWN)))
    real = np.zeros((len(each), longest), dtype=bool)
    sets = np.zeros((len(each), longest), dtype=np.int64)
    for i, (_, choice) in enumerate(each):
        features[i, : len(choice.features)] = choice.features
        real[i, : len(choice.features)] = True
        sets[i, : len(choice.features)] = choice.sets
    return Packed(
        features,
        real,
        sets,
        np.array([choice.of_set for _, choice in each]),
        {name: np.array([choice.chosen[name] for _, choice in each]) for name in ASKERS},
        np.array([number for number, _ in each]),
    )


RIDGE: Final = 1e-3


class Nested:
    """The nested logit's arithmetic for one set of choices. Its weights are the cards', the
    sets', then ``nesting``."""

    def __init__(
        self,
        x: NDArray[np.float64],
        real: NDArray[np.bool_],
        sets: NDArray[np.int64],
        of_set: NDArray[np.float64],
    ) -> None:
        self.x, self.of_set = x, of_set
        self.inside = np.eye(9)[sets] * real[:, :, None]
        self.offered = self.inside.sum(axis=1) > 0

    def parts(
        self, weights: NDArray[np.float64]
    ) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
        """The chance of each card within its set, of each set, and each set's log total."""
        k = self.x.shape[2]
        scores = np.clip(self.x @ weights[:k], -50, 50)
        powers = np.exp(scores)
        totals = np.einsum("nms,nm->ns", self.inside, powers, optimize=True)
        logs = np.log(np.where(self.offered, totals, 1.0))
        within = powers * np.einsum(
            "nms,ns->nm", self.inside, 1 / np.where(self.offered, totals, 1.0), optimize=True
        )
        upper = np.where(
            self.offered, self.of_set @ weights[k : 2 * k] + weights[-1] * logs, -np.inf
        )
        upper = np.exp(upper - upper.max(axis=1, keepdims=True))
        return within, upper / upper.sum(axis=1, keepdims=True), logs

    def chances(self, weights: NDArray[np.float64]) -> NDArray[np.float64]:
        """The chance of each card."""
        within, upper, _ = self.parts(weights)
        return cast(
            "NDArray[np.float64]",
            within * np.einsum("nms,ns->nm", self.inside, upper, optimize=True),
        )

    def loss(
        self, weights: NDArray[np.float64], y: NDArray[np.int64]
    ) -> tuple[float, NDArray[np.float64]]:
        """The mean negative log chance of the choices ``y`` with a small ridge, and its slope."""
        rows = np.arange(len(y))
        within, upper, logs = self.parts(weights)
        home = self.inside[rows, y]
        at_home = np.einsum("nms,ns->nm", self.inside, home, optimize=True)
        chance = within[rows, y] * (upper * home).sum(axis=1)
        nesting = weights[-1]
        by_card = -within * at_home + nesting * within * (
            at_home - np.einsum("nms,ns->nm", self.inside, upper, optimize=True)
        )
        by_card[rows, y] += 1
        slope = np.concatenate([
            np.einsum("nm,nmk->k", by_card, self.x, optimize=True),
            np.einsum("ns,nsk->k", home - upper, self.of_set, optimize=True),
            [((home - upper) * logs).sum()],
        ]) / len(y)  # fmt: skip
        ridge = np.append(weights[:-1], 0.0)
        value = -float(np.log(chance).mean()) + RIDGE / 2 * float(ridge @ ridge)
        return value, RIDGE * ridge - slope


def fit(model: Nested, y: NDArray[np.int64], *, flat: bool = False) -> NDArray[np.float64]:
    """The weights that make the choices ``y`` likeliest. ``flat`` holds ``nesting`` at 1 and the
    sets' own weights at 0: a plain conditional logit over cards."""
    k = model.x.shape[2]
    free = (None, None)
    bounds = [free] * k + [(0.0, 0.0) if flat else free] * k + [(1.0, 1.0) if flat else (0.0, 1.0)]
    start = np.append(np.zeros(2 * k), 1.0 if flat else 0.5)
    found = minimize(
        model.loss, start, args=(y,), jac=True, method="L-BFGS-B", bounds=bounds,
        options={"maxiter": 1_000, "ftol": 1e-12, "gtol": 1e-7},
    )  # fmt: skip
    return cast("NDArray[np.float64]", found.x)


def choice_gain(
    train: Packed, test: Packed, asker: str, hidden: Sequence[str] = (), *, flat: bool = False
) -> NDArray[np.float64]:
    """The log2 ratio, at each test choice by ``asker``, of the probability the model with the
    hand gives it to the one without gives it. ``hidden`` public features are in neither."""
    public = [i for i, name in enumerate(PUBLIC) if name not in hidden]
    own = list(range(len(PUBLIC), len(PUBLIC) + len(OWN)))
    rows, chosen = np.arange(len(test.game)), test.chosen[asker]

    def predicted(columns: list[int]) -> NDArray[np.float64]:
        def shown(data: Packed) -> Nested:
            return Nested(
                data.features[:, :, columns], data.real, data.sets, data.of_set[:, :, columns]
            )

        weights = fit(shown(train), train.chosen[asker], flat=flat)
        every = shown(test).chances(weights)
        return cast("NDArray[np.float64]", every[rows, chosen])

    return cast("NDArray[np.float64]", np.log2(predicted(public + own) / predicted(public)))
