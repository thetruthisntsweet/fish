"""Does the hand help to predict a whole ask, opponent and card, whatever order they are picked in?
(Choice Gain Review Plan, subtask 1; docs/leakage.md §8.)

``choice`` looks at the card alone. This module looks at the ask: one of up to three opponents and
one of the cards that the rules allow. At the asks of six-B1 games an ask is sampled from players
whose way of asking is known (``PLAYERS``). Two models are fitted on some games and compared on
others, as there; only one of them sees the hand.

**The order matters.** Somebody who picks an opponent and then a card, by favourites that depend on
the opponent, uses the hand only for what is legal. But the chance of each ask then depends on the
other cards that were legal against that opponent. A model that cannot pick an opponent first
cannot follow that, and one that sees the hand partly can. So it looks as if the hand mattered.

**Two models** (``MODELS``):

- ``"narrow"``, what D160 asks for: a set and then an ask within it, all asks at once, or anything
  between;
- ``"wide"``: a mixture of two trees. One picks an opponent, then a set, then a card. The other
  picks a set, then an opponent, then a card. Each can merge its levels: two numbers between 0 and
  1 say how much the chance of a branch grows with how much there is to choose from in it. At 1 a
  level merges with the one below. So both trees hold all asks at once, and the first holds an
  opponent and then any card.

What either sees is the same but for the hand. The legal asks enter only as the list of what can be
chosen, and a mean over a set is over all six of its cards.

Asks are laid out as (opponent, set, place in the set): 3 by 9 by 6. Opponents are in the
order of their seats.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, fields
from typing import Final, Literal

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import minimize

from fish_agents.b1 import certain_calls, hit_chance
from fish_agents.memory import FULL
from fish_research.leakage import actions_of, random_asks
from fish_research.synthetic import Player, play
from fish_rules.cards import opponent_team, set_cards, set_of, team_of, team_seats
from fish_rules.codec import action_from_data
from fish_rules.deduce.solve import deduce
from fish_rules.engine import apply
from fish_rules.events import Ask, AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.state import State, new_game
from fish_rules.view import latest_event, project

type Floats = NDArray[np.float64]
type Ints = NDArray[np.int64]

OPPONENTS: Final = 3
SETS: Final = 9
PLACES: Final = 6
SHAPE: Final = (OPPONENTS, SETS, PLACES)
SEATS: Final = 6

CARD: Final = ("card asked for before", "card asked for last")
SET: Final = ("set asked for last", "asks for the set", "own asks for the set")
CHANCE: Final = ("chance, public", "chance squared, public", "certain, public")
OPPONENT: Final = ("cards in hand", "asked last")
"""What both models see: of a card, a set, an opponent's having a card, and an opponent."""
OWN_SET: Final = ("cards held", "cards held squared")
OWN_CHANCE: Final = ("chance", "chance squared", "certain")
"""What only the model that sees the hand sees."""

# ---------------------------------------------------------------- positions


@dataclass(frozen=True, slots=True)
class Position:
    """One ask that is to be made, as the models see it. Own features come after public ones."""

    legal: NDArray[np.bool_]
    """(sets, places): the cards that may be asked for."""
    there: NDArray[np.bool_]
    """(opponents): who still has cards."""
    card: Floats
    of_set: Floats
    chance: Floats
    opponent: Floats
    best: NDArray[np.bool_]
    """(opponents, sets, places): B1's likeliest asks, or every legal ask if it would call."""


def position(state: State, last: Event | None, events: Sequence[Event]) -> Position:
    """The current player's position."""
    seat = state.current
    assert seat is not None
    hand = state.hands[seat]
    asks = [event for event in events if isinstance(event, AskEvent)]
    asked = Counter(set_of(ask.card) for ask in asks)
    mine = [ask for ask in asks if ask.asker == seat]
    by_seat = Counter(set_of(ask.card) for ask in mine)
    before = {ask.card for ask in asks}
    latest = asks[-1].card if asks else None
    public = deduce(project(state, 0, last), events, use_hand=False)
    own = deduce(project(state, seat, last), events)
    held = Counter(map(set_of, hand))
    may = set(random_asks(hand))
    opponents = team_seats(opponent_team(team_of(seat)))
    legal = np.zeros((SETS, PLACES), dtype=bool)
    card, chance = np.zeros((SETS, PLACES, 2)), np.zeros((*SHAPE, 6))
    of_set = np.zeros((SETS, 5))
    for s in range(SETS):
        here = latest is not None and set_of(latest) == s
        of_set[s] = (here, np.log1p(asked[s]), np.log1p(by_seat[s]), held[s], held[s] ** 2 / 6)
        for i, c in enumerate(set_cards(s)):
            legal[s, i] = c in may
            card[s, i] = c in before, c == latest
            for o, t in enumerate(opponents):
                p, q = float(hit_chance(public, t, c)), float(hit_chance(own, t, c))
                chance[o, s, i] = p, p * p, p >= 1, q, q * q, q >= 1
    there = np.array([bool(state.hands[t]) for t in opponents])
    asked_last = mine[-1].target if mine else None
    opponent = np.array([(len(state.hands[t]) / 9, t == asked_last) for t in opponents])
    open_to = there[:, None, None] & legal[None]
    q = np.where(open_to, chance[..., 3], -1.0)
    best = open_to if certain_calls(seat, own, state.scored_by) else q == q.max()
    return Position(legal, there, card, of_set, chance, opponent.astype(float), best)


def positions(seed: int) -> list[Position]:
    """Every ask of six full-memory B1s' game from ``seed``."""
    state, last = new_game(seed), None
    events: list[Event] = []
    found: list[Position] = []
    for data in actions_of(play((Player("b1-v1", FULL),) * SEATS, seed)):
        action = action_from_data(data)
        if isinstance(action, Ask):
            found.append(position(state, last, events))
        state, records = apply(state, action)
        last = latest_event(records, last)
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
    return found


@dataclass(frozen=True, slots=True)
class Positions:
    """Many positions as arrays, and the game each came from."""

    open_to: NDArray[np.bool_]
    """(asks, opponents, sets, places): the legal asks."""
    there: NDArray[np.bool_]
    card: Floats
    of_set: Floats
    chance: Floats
    opponent: Floats
    best: NDArray[np.bool_]
    game: Ints

    @classmethod
    def of(cls, games: Sequence[Sequence[Position]]) -> Positions:
        each = [p for game in games for p in game]
        return cls(
            np.array([p.there[:, None, None] & p.legal[None] for p in each]),
            np.array([p.there for p in each]),
            np.array([p.card for p in each]),
            np.array([p.of_set for p in each]),
            np.array([p.chance for p in each]),
            np.array([p.opponent for p in each]),
            np.array([p.best for p in each]),
            np.repeat(np.arange(len(games)), [len(game) for game in games]),
        )

    def games(self, first: int, last: int) -> Positions:
        """Those of games ``first`` up to ``last``, without a copy, numbered from 0."""
        a, b = np.searchsorted(self.game, [first, last])
        kept = {f.name: getattr(self, f.name)[a:b] for f in fields(self)}
        return Positions(**{**kept, "game": kept["game"] - first})


# ---------------------------------------------------------------- players whose way is known

type Order = Literal[
    "all at once", "card first", "set first", "opponent first", "opponent, set, card",
    "set, opponent, card",
]  # fmt: skip
ORDERS: Final[tuple[Order, ...]] = (
    "all at once",
    "card first",
    "set first",
    "opponent first",
    "opponent, set, card",
    "set, opponent, card",
)
LEVELS: Final[Mapping[Order, tuple[tuple[int, ...], ...]]] = {
    "all at once": ((1, 2, 3),),
    "card first": ((2, 3), (1,)),
    "set first": ((2,), (1, 3)),
    "opponent first": ((1,), (2, 3)),
    "opponent, set, card": ((1,), (2,), (3,)),
    "set, opponent, card": ((2,), (1,), (3,)),
}
"""The axes picked at each step: 1 the opponent, 2 the set, 3 the place in it."""


def in_order(
    weight: Floats, open_to: NDArray[np.bool_], there: NDArray[np.bool_], order: Order
) -> Floats:
    """Each ask's chance when its parts are picked in ``order``, by somebody whose hand decides only
    what is legal. At each step a part is possible if some legal ask goes with it, and its weight is
    a mean over all asks with it of opponents who have cards, legal or not. A mean over the legal
    ones would let the hand in: an opponent would be picked for the cards that can be asked for."""
    chance = np.ones(open_to.shape)
    could = np.broadcast_to(there[:, :, None, None], open_to.shape)
    axes = {1, 2, 3}
    done: set[int] = set()
    for step in LEVELS[order]:
        done |= set(step)
        left = tuple(sorted(axes - done))
        total, possible = np.where(open_to, weight, 0.0), open_to
        if left:
            possible = open_to.any(axis=left, keepdims=True)
            number = could.sum(axis=left, keepdims=True)
            total = np.where(could, weight, 0.0).sum(axis=left, keepdims=True)
            total = np.where(possible, total / np.maximum(number, 1), 0.0)
        among = total.sum(axis=step, keepdims=True)
        chance = chance * np.where(possible, total / np.where(among > 0, among, 1.0), 0.0)
    return np.where(open_to, chance, 0.0)


type Habit = Literal["none", "the last set", "busy sets", "two sets", "sets by opponent"]


@dataclass(frozen=True, slots=True)
class Way:
    """A way of asking: what is favoured and how strongly, in what order the ask is put together,
    and how often it is ``hand`` that decides instead."""

    name: str
    order: Order = "all at once"
    habit: Habit = "none"
    times: float = 1.0
    hand: Literal["nothing", "fuller sets", "likeliest ask"] = "nothing"
    share: float = 1.0
    """How often the hand decides, if it ever does."""
    or_order: Order | None = None
    """If given, half the asks are put together in this order."""

    @property
    def uses_hand(self) -> bool:
        return self.hand != "nothing"

    def chances(self, at: Positions) -> Floats:
        """The chance of each ask at each position."""
        weight = self._weight(at)
        chance = in_order(weight, at.open_to, at.there, self.order)
        if self.or_order is not None:
            chance = (chance + in_order(weight, at.open_to, at.there, self.or_order)) / 2
        if self.hand == "nothing":
            return chance
        favoured = np.where(at.best, 1.0, 0.0)
        if self.hand == "fuller sets":
            held = at.of_set[:, None, :, len(SET), None]
            favoured = np.where(at.open_to, held, 0.0)
        reading = favoured / favoured.sum(axis=(1, 2, 3), keepdims=True)
        return self.share * reading + (1 - self.share) * chance

    def _weight(self, at: Positions) -> Floats:
        weight = np.ones(at.open_to.shape)
        if self.habit == "the last set":
            weight *= np.where(at.of_set[:, None, :, 0, None] > 0, self.times, 1.0)
        elif self.habit == "busy sets":
            weight *= np.exp(at.of_set[:, None, :, 1, None])
        elif self.habit == "two sets":
            weight[:, :, [0, 8]] = self.times
        elif self.habit == "sets by opponent":
            for o in range(OPPONENTS):
                weight[:, o, 3 * o : 3 * o + 3] = self.times
        return weight


def _blind() -> tuple[Way, ...]:
    ways = [Way(f"{order}, evenly", order) for order in ORDERS if order != "card first"]
    for habit, times in (("the last set", 10.0), ("sets by opponent", 3.0),
                         ("sets by opponent", 10.0)):  # fmt: skip
        ways += [Way(f"{order}, {habit} x{times:g}", order, habit, times) for order in ORDERS]  # type: ignore[arg-type]
    ways += [
        Way("all at once, the last set x50", "all at once", "the last set", 50.0),
        Way("all at once, busy sets", "all at once", "busy sets"),
        Way("all at once, two sets x5", "all at once", "two sets", 5.0),
        Way("opponent first or set first, sets by opponent x10", "opponent first",
            "sets by opponent", 10.0, or_order="set first"),
        Way("opponent first or all at once, sets by opponent x10", "opponent first",
            "sets by opponent", 10.0, or_order="all at once"),
    ]  # fmt: skip
    return tuple(ways)


HAND_BLIND: Final = _blind()
"""Players who use the hand only for what is legal."""
HAND_READING: Final = (
    Way("likeliest ask", hand="likeliest ask"),
    Way("fuller sets", hand="fuller sets"),
    *(Way(f"fuller sets, {share:.0%} of the time", hand="fuller sets", share=share)
      for share in (0.5, 0.25, 0.1)),
    *(Way(f"likeliest ask, {share:.0%} of the time", hand="likeliest ask", share=share)
      for share in (0.1, 0.05)),
    Way("opponent first, sets by opponent x10; fuller sets half the time", "opponent first",
        "sets by opponent", 10.0, "fuller sets", 0.5),
)  # fmt: skip
"""Players whose asks depend on more of it, some of them seldom."""
PLAYERS: Final = (*HAND_BLIND, *HAND_READING)


def sample(chances: Floats, rng: np.random.Generator) -> Ints:
    """One ask at each position, as its place in the flattened (opponent, set, place)."""
    flat = chances.reshape(len(chances), -1)
    ends = np.cumsum(flat, axis=1)
    drawn = rng.random(len(flat)) * ends[:, -1]
    return np.minimum((ends <= drawn[:, None]).sum(axis=1), flat.shape[1] - 1).astype(np.int64)


# ---------------------------------------------------------------- the models

type Model = Literal["narrow", "wide"]
MODELS: Final[tuple[Model, ...]] = ("narrow", "wide")
RIDGE: Final = 1e-3


@dataclass(frozen=True, slots=True)
class Seen:
    """What one model sees: the legal asks and its features. A mean over cards is over all of them,
    legal or not."""

    open_to: NDArray[np.bool_]
    card: Floats
    of_set: Floats
    chance: Floats
    opponent: Floats
    reach: Floats | None
    """(asks, sets): how many cards of each set may be asked for, in sixths. Only the model that
    sees the hand has it, to lean towards an opponent for what the whole hand can ask of them."""
    of_pair: Floats | None = None
    """(asks, opponents, sets, features): more of each opponent and set, alike for its six cards."""
    mean: Floats = field(init=False)
    """Of ``chance`` over the six cards, then ``of_pair``: (asks, opponents, sets, features)."""

    def __post_init__(self) -> None:
        mean = self.chance.mean(axis=3)
        if self.of_pair is not None:
            mean = np.concatenate([mean, self.of_pair], axis=3)
        object.__setattr__(self, "mean", mean)

    @classmethod
    def of(cls, at: Positions, *, hand: bool) -> Seen:
        sets = at.of_set.shape[2] if hand else len(SET)
        chances = at.chance.shape[4] if hand else len(CHANCE)
        return cls(
            at.open_to,
            at.card,
            at.of_set[:, :, :sets],
            at.chance[..., :chances],
            at.opponent,
            at.open_to.any(axis=1).mean(axis=2) if hand else None,
        )


def _lse(x: Floats, axis: int) -> tuple[Floats, Floats]:
    """The log of the sum of exponentials, -inf over nothing, and each one's part of it."""
    top = x.max(axis=axis, keepdims=True)
    safe = np.where(np.isfinite(top), top, 0.0)
    powers = np.exp(x - safe)
    total = powers.sum(axis=axis, keepdims=True)
    some = total > 0
    logs = np.where(some, np.log(np.where(some, total, 1.0)) + safe, -np.inf)
    return logs.squeeze(axis), powers / np.where(some, total, 1.0)


class Tree:
    """An opponent or a set, then the other, then a card. Its weights are those of the ask, of the
    pair of opponent and set, and of the first pick, then how far the two upper levels merge with
    the ones below.

    With ``merged`` the lower of the two levels is held merged and has no weights of its own, which
    would repeat the ask's. A set and then an ask within it is D160's hand-blind model."""

    def __init__(self, seen: Seen, first: Literal["opponent", "set"], *, merged: bool) -> None:
        self.seen, self.first, self.merged = seen, first, merged
        sets, chances = seen.of_set.shape[2], seen.mean.shape[3]
        pairs = OPPONENTS * SETS
        begin = OPPONENTS + seen.opponent.shape[2] if first == "opponent" else SETS + sets
        sizes = {
            "pair": pairs, "set": sets, "card": seen.card.shape[3], "chance": chances,
            "reach": 0 if seen.reach is None else pairs,
            "pair2": pairs, "set2": sets, "chance2": chances, "first": begin + chances,
        }  # fmt: skip
        self.at: dict[str, slice] = {}
        place = 0
        for name, size in sizes.items():
            self.at[name] = slice(place, place + size)
            place += size
        self.size = place + 2
        self.axis = 1 if first == "opponent" else 2
        over = 2 if first == "opponent" else 1
        self.outer_mean = seen.mean.mean(axis=over)
        self.some = seen.open_to.any(axis=3)

    def bounds(self) -> list[tuple[float | None, float | None]]:
        free: list[tuple[float | None, float | None]] = [(None, None)] * (self.size - 2)
        if self.merged:
            for name in ("pair2", "set2", "chance2"):
                free[self.at[name]] = [(0.0, 0.0)] * len(free[self.at[name]])
        return [*free, (1.0, 1.0) if self.merged else (0.0, 1.0), (0.0, 1.0)]

    def start(self) -> Floats:
        return np.append(np.zeros(self.size - 2), [1.0 if self.merged else 0.5, 0.5])

    def _levels(self, w: Floats) -> tuple[Floats, Floats, Floats]:
        """The scores of asks, of pairs and of first picks."""
        s, at = self.seen, self.at
        by_set = s.of_set @ w[at["set"]]
        asks = (
            w[at["pair"]].reshape(1, OPPONENTS, SETS, 1)
            + by_set[:, None, :, None]
            + (s.card @ w[at["card"]])[:, None]
            + s.chance @ w[at["chance"]][: s.chance.shape[4]]
        )
        if s.of_pair is not None:
            asks = asks + (s.of_pair @ w[at["chance"]][s.chance.shape[4] :])[..., None]
        if s.reach is not None:
            lean = s.reach @ w[at["reach"]].reshape(OPPONENTS, SETS).T
            asks = asks + lean[:, :, None, None]
        pair = (
            w[at["pair2"]].reshape(1, OPPONENTS, SETS)
            + (s.of_set @ w[at["set2"]])[:, None]
            + s.mean @ w[at["chance2"]]
        )
        begin = w[at["first"]]
        chances = self.outer_mean.shape[2]
        if self.first == "opponent":
            first = begin[:OPPONENTS] + s.opponent @ begin[OPPONENTS : len(begin) - chances]
        else:
            first = begin[:SETS] + s.of_set @ begin[SETS : len(begin) - chances]
        return asks, pair, first + self.outer_mean @ begin[len(begin) - chances :]

    def log_chances(self, w: Floats, y: Ints) -> tuple[Floats, dict[str, Floats]]:
        """The log chance of each ask of ``y``, and what its slope needs."""
        asks, pair, first = self._levels(w)
        low, high = w[-2], w[-1]
        inner, within = _lse(np.where(self.seen.open_to, asks, -np.inf), 3)
        inner0 = np.where(self.some, inner, 0.0)
        middle = np.where(self.some, pair + low * inner0, -np.inf)
        over = 2 if self.axis == 1 else 1
        outer, among = _lse(middle, over)
        open_first = np.isfinite(outer)
        outer0 = np.where(open_first, outer, 0.0)
        top, begin = _lse(np.where(open_first, first + high * outer0, -np.inf), 1)
        n = np.arange(len(y))
        o, s, i = np.unravel_index(y, SHAPE)
        a = o if self.axis == 1 else s
        logs = (
            (asks[n, o, s, i] - inner[n, o, s])
            + (middle[n, o, s] - outer[n, a])
            + (first[n, a] + high * outer0[n, a] - top)
        )
        return logs, {
            "within": within, "inner": inner0, "among": among, "outer": outer0, "begin": begin,
        }  # fmt: skip

    def table(self, w: Floats) -> Floats:
        """The log chance of every ask, -inf if it is not legal."""
        asks, pair, first = self._levels(w)
        inner, _ = _lse(np.where(self.seen.open_to, asks, -np.inf), 3)
        inner0 = np.where(self.some, inner, 0.0)
        middle = np.where(self.some, pair + w[-2] * inner0, -np.inf)
        over = 2 if self.axis == 1 else 1
        outer, _ = _lse(middle, over)
        outer0 = np.where(np.isfinite(outer), outer, 0.0)
        begin = np.where(np.isfinite(outer), first + w[-1] * outer0, -np.inf)
        top, _ = _lse(begin, 1)
        upper = begin - top[:, None] - outer0
        wide = upper[:, :, None] if self.axis == 1 else upper[:, None, :]
        found = np.where(self.some, middle - inner0, -np.inf) + wide
        return np.where(self.seen.open_to, asks + found[..., None], -np.inf)

    def slope(self, w: Floats, y: Ints, parts: dict[str, Floats], share: Floats) -> Floats:
        """The slope of the sum of ``share`` times the log chances."""
        s, at = self.seen, self.at
        low, high = w[-2], w[-1]
        n = np.arange(len(y))
        o, c, i = np.unravel_index(y, SHAPE)
        a = o if self.axis == 1 else c
        by_first = -parts["begin"] * share[:, None]
        by_first[n, a] += share
        chosen = np.zeros(by_first.shape)
        chosen[n, a] = share
        reach = high * by_first - chosen
        wide = reach[:, :, None] if self.axis == 1 else reach[:, None, :]
        by_pair = wide * parts["among"]
        by_pair[n, o, c] += share
        home = np.zeros(by_pair.shape)
        home[n, o, c] = share
        by_ask = (low * by_pair - home)[..., None] * parts["within"]
        by_ask[n, o, c, i] += share

        out = np.zeros(self.size)
        in_pair = by_ask.sum(axis=3)
        out[at["pair"]] = in_pair.sum(axis=0).ravel()
        out[at["set"]] = np.tensordot(in_pair.sum(axis=1), s.of_set, 2)
        out[at["card"]] = np.tensordot(by_ask.sum(axis=1), s.card, 3)
        by_chance = [np.tensordot(by_ask, s.chance, 4)]
        if s.of_pair is not None:
            by_chance.append(np.tensordot(in_pair, s.of_pair, 3))
        out[at["chance"]] = np.concatenate(by_chance)
        if s.reach is not None:
            out[at["reach"]] = (in_pair.sum(axis=2).T @ s.reach).ravel()
        out[at["pair2"]] = by_pair.sum(axis=0).ravel()
        out[at["set2"]] = np.tensordot(by_pair.sum(axis=1), s.of_set, 2)
        out[at["chance2"]] = np.tensordot(by_pair, s.mean, 3)
        own = s.opponent if self.axis == 1 else s.of_set
        out[at["first"]] = np.concatenate([
            by_first.sum(axis=0),
            np.tensordot(by_first, own, 2),
            np.tensordot(by_first, self.outer_mean, 2),
        ])  # fmt: skip
        out[-2] = (by_pair * parts["inner"]).sum()
        out[-1] = (by_first * parts["outer"]).sum()
        return out


@dataclass(frozen=True, slots=True)
class Fitted:
    """One model's weights: each tree's, and how often each is used."""

    weights: tuple[Floats, ...]
    shares: Floats


def trees(seen: Seen, model: Model) -> tuple[Tree, ...]:
    if model == "narrow":
        return (Tree(seen, "set", merged=True),)
    return Tree(seen, "opponent", merged=False), Tree(seen, "set", merged=False)


def _mixed(logs: Sequence[Floats], shares: Floats) -> tuple[Floats, Floats]:
    """The log chance under a mixture, and how much each part of it answers for."""
    each = np.stack(logs, axis=1) + np.log(shares)
    total, parts = _lse(each, 1)
    return total, parts


def _minimise(loss, start: Floats, bounds: Sequence[tuple[float | None, float | None]]) -> Floats:
    found = minimize(
        loss, start, jac=True, method="L-BFGS-B", bounds=bounds,
        options={"maxiter": 1_000, "maxfun": 2_000, "ftol": 1e-10, "gtol": 1e-6},
    )  # fmt: skip
    return np.asarray(found.x, dtype=np.float64)


def fit(seen: Seen, y: Ints, model: Model) -> Fitted:
    """The weights that make the asks ``y`` likeliest, with a small ridge. The trees of a mixture
    are fitted alone first, and then together from there."""
    parts = trees(seen, model)
    count = len(y)

    def ridge(w: Floats) -> Floats:
        return np.append(w[:-2], [0.0, 0.0])

    def alone(tree: Tree) -> Floats:
        def loss(w: Floats) -> tuple[float, Floats]:
            logs, kept = tree.log_chances(w, y)
            slope = tree.slope(w, y, kept, np.ones(count)) / count
            held = ridge(w)
            return -float(logs.mean()) + RIDGE / 2 * float(held @ held), RIDGE * held - slope

        return _minimise(loss, tree.start(), tree.bounds())

    first = [alone(tree) for tree in parts]
    if len(parts) == 1:
        return Fitted((first[0],), np.ones(1))
    ends = np.cumsum([tree.size for tree in parts])

    def split(x: Floats) -> tuple[list[Floats], Floats]:
        tilt = np.append(x[ends[-1] :], 0.0)
        tilt = np.exp(tilt - tilt.max())
        return np.split(x[: ends[-1]], ends[:-1]), tilt / tilt.sum()

    def together(x: Floats) -> tuple[float, Floats]:
        weights, shares = split(x)
        run = [tree.log_chances(w, y) for tree, w in zip(parts, weights, strict=True)]
        total, answers = _mixed([logs for logs, _ in run], shares)
        slopes = [
            RIDGE * ridge(w) - tree.slope(w, y, kept, answers[:, j]) / count
            for j, (tree, w, (_, kept)) in enumerate(zip(parts, weights, run, strict=True))
        ]
        held = np.concatenate([ridge(w) for w in weights])
        value = -float(total.mean()) + RIDGE / 2 * float(held @ held)
        return value, np.concatenate([*slopes, (shares - answers.mean(axis=0))[:-1]])

    bounds = [b for tree in parts for b in tree.bounds()] + [(-8.0, 8.0)] * (len(parts) - 1)
    x = _minimise(together, np.append(np.concatenate(first), np.zeros(len(parts) - 1)), bounds)
    weights, shares = split(x)
    return Fitted(tuple(weights), shares)


def log_chances(seen: Seen, y: Ints, model: Model, fitted: Fitted) -> Floats:
    """The natural log of the chance that ``fitted`` gives each ask of ``y``."""
    logs = [
        tree.log_chances(w, y)[0]
        for tree, w in zip(trees(seen, model), fitted.weights, strict=True)
    ]
    return _mixed(logs, fitted.shares)[0]


def tables(seen: Seen, model: Model, fitted: Fitted) -> Floats:
    """The natural log of the chance that ``fitted`` gives each legal ask; -inf for the others."""
    logs = [
        tree.table(w).reshape(len(seen.open_to), -1)
        for tree, w in zip(trees(seen, model), fitted.weights, strict=True)
    ]
    each = np.stack(logs, axis=1) + np.log(fitted.shares)[:, None]
    return _lse(each, 1)[0].reshape(seen.open_to.shape)


@dataclass(frozen=True, slots=True)
class Compared:
    """One player at the test positions, in bits an ask."""

    gain: Floats
    """The choice gain of the asks made: how much likelier the model that sees the hand made each
    than the one that does not."""
    most: Floats
    """What the gain would be, on average over the player's own chances, for a model that sees the
    hand and knows the player exactly. No model can have a larger gain on average, however good."""


def compare(train: Positions, test: Positions, way: Way, model: Model, seed: int) -> Compared:
    """Fit both models to ``way``'s asks at the training positions and compare them at the test
    ones."""
    rng = np.random.default_rng(seed)
    chances = way.chances(test)
    asked, tried = sample(way.chances(train), rng), sample(chances, rng)
    logs = {}
    blind = Seen.of(test, hand=False)
    for hand in (True, False):
        fitted = fit(Seen.of(train, hand=hand), asked, model)
        logs[hand] = log_chances(Seen.of(test, hand=hand), tried, model, fitted)
    table = tables(blind, model, fitted)  # of the last one fitted, which does not see the hand
    made = chances > 0
    apart = np.where(made, np.log(np.where(made, chances, 1.0)) - np.where(made, table, 0.0), 0.0)
    return Compared(
        (logs[True] - logs[False]) / np.log(2),
        (chances * apart).sum(axis=(1, 2, 3)) / np.log(2),
    )
