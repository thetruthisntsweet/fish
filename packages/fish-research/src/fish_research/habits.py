"""Does a habit of one's own look like use of the hand? (Choice Gain Review Plan, subtask 2;
docs/leakage.md §8.)

``asking`` samples asks at the positions of six B1s, so what a player holds never comes from how
that player asks. Here six players with habits play complete games. Each keeps favourites through
the game that have nothing to do with the hand, and differ from the others'. Their asks decide what
they come to hold, and their hand tells what they could have asked for and did not. So a hand says
something about its player's habit even if the player never looks at it, and a model that sees the
hand may learn the habit sooner than one that does not.

Every player calls as B1 does, when a call is certain, and passes the turn as B1 does. Only the
asks are their own. Habits are drawn again for each game, so those in the games a model is fitted on
say nothing about those it is tried on.

Models are ``asking``'s, with or without a record of the player's earlier asks (``Record``): how
often they asked each opponent and for each set, against how often somebody without favourites would
have. The one that sees the hand knows which sets were open to the player at each earlier ask. The
other has only the chance of it, from what everybody can work out by now.
"""

from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, fields
from itertools import combinations
from typing import Final

import numpy as np

from fish_agents.b1 import decide
from fish_agents.layer2 import Deals
from fish_agents.memory import FULL, Memory, Remembering
from fish_agents.play import play_game
from fish_research import asking
from fish_research.asking import OPPONENTS, PLACES, SEATS, SETS, Floats, Ints, Order, Seen
from fish_rules.action_index import CALL_BASE, decode
from fish_rules.cards import opponent_team, set_cards, set_of, team_of, team_seats
from fish_rules.codec import action_from_data
from fish_rules.deduce.history import constraints
from fish_rules.deduce.solve import Deduction, deduce
from fish_rules.engine import apply
from fish_rules.events import Ask, AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.rng import SplitMix64
from fish_rules.state import Phase, State, new_game
from fish_rules.view import PlayerView, latest_event, project

# ---------------------------------------------------------------- players


@dataclass(frozen=True, slots=True)
class Person:
    """One player for one game: the weight of each opponent and set, the order the ask is put
    together in, and how often it is the hand that decides instead."""

    weight: Floats
    """(opponents, sets)"""
    order: Order
    hand: str = "nothing"
    """``nothing``, ``fuller sets`` or ``likeliest ask``."""
    share: float = 0.0

    def chances(self, open_to: np.ndarray, there: np.ndarray) -> Floats:
        """Of each ask, when the hand does not decide."""
        weight = np.broadcast_to(self.weight[None, :, :, None], (1, *asking.SHAPE))
        return asking.in_order(weight, open_to[None], there[None], self.order)[0]


class Habitual:
    """Six people at a table, as an agent: it calls as B1 does and asks as they do."""

    def __init__(self, people: Sequence[Person]) -> None:
        self.people = people

    def act(self, view: PlayerView, memory: Memory, rng: SplitMix64) -> int:
        """The index of the action to take."""
        usual = decide(view, memory.deduction, rng)
        if view.phase is not Phase.TURN or usual >= CALL_BASE:
            return usual
        person = self.people[view.seat]
        if rng.below(1_000_000) < person.share * 1_000_000:
            if person.hand == "likeliest ask":
                return usual
            held = Counter(map(set_of, view.hand))
            return _draw(view, lambda _, s: float(held[s]), rng)
        opponents = team_seats(opponent_team(team_of(view.seat)))
        there = np.array([view.hand_sizes[t] > 0 for t in opponents])
        legal = np.zeros((SETS, PLACES), dtype=bool)
        for s in {set_of(card) for card in view.hand}:
            legal[s] = [card not in view.hand for card in set_cards(s)]
        chance = person.chances(there[:, None, None] & legal[None], there)
        return _draw(view, lambda o, s: float(chance[o, s].max()), rng)


def _draw(view: PlayerView, weight: Callable[[int, int], float], rng: SplitMix64) -> int:
    """A legal ask, drawn by the weight of its opponent and set."""
    opponents = team_seats(opponent_team(team_of(view.seat)))
    indices = [i for i in view.legal if i < CALL_BASE]
    asks = [decode(view.seat, i, Phase.TURN) for i in indices]
    ends = np.cumsum([
        weight(opponents.index(a.target), set_of(a.card)) for a in asks if isinstance(a, Ask)
    ])  # fmt: skip
    at = rng.next_u64() / 2**64 * ends[-1]
    return indices[min(int(np.searchsorted(ends, at, side="right")), len(indices) - 1)]


@dataclass(frozen=True, slots=True)
class Crowd:
    """Who sits down: how each player's habit, order and use of the hand are drawn."""

    name: str
    habit: str
    """``none``, ``sets`` (three favourite sets), ``sets by opponent`` (three others for each
    opponent), ``opponent`` (one favourite) or ``any`` of the last three."""
    times: float
    """How many times as likely a favourite is."""
    orders: tuple[Order, ...]
    """One is drawn for each player and kept."""
    hand: str = "nothing"
    share: float = 0.0

    @property
    def uses_hand(self) -> bool:
        return self.hand != "nothing"

    def draw(self, rng: np.random.Generator) -> tuple[Person, ...]:
        """Six players."""
        return tuple(self._person(rng) for _ in range(SEATS))

    def kinds(self) -> tuple[Floats, Floats]:
        """Every habit a player may have, as weights (habits, opponents, sets), and the chance of
        each."""
        wanted = ("sets", "sets by opponent", "opponent") if self.habit == "any" else (self.habit,)
        found, chance = [], []
        for habit in wanted:
            if habit == "none":
                here = [np.ones((OPPONENTS, SETS))]
            elif habit == "opponent":
                here = [self._favouring({o: range(SETS)}) for o in range(OPPONENTS)]
            elif habit == "sets":
                here = [
                    self._favouring(dict.fromkeys(range(OPPONENTS), sets))
                    for sets in combinations(range(SETS), 3)
                ]
            else:
                here = [
                    self._favouring({0: one, 1: two, 2: set(range(SETS)) - {*one, *two}})
                    for one in combinations(range(SETS), 3)
                    for two in combinations(sorted(set(range(SETS)) - set(one)), 3)
                ]
            found += here
            chance += [1 / len(wanted) / len(here)] * len(here)
        return np.array(found), np.array(chance)

    def _favouring(self, favourites: Mapping[int, Iterable[int]]) -> Floats:
        weight = np.ones((OPPONENTS, SETS))
        for o, sets in favourites.items():
            weight[o, list(sets)] = self.times
        return weight

    def _person(self, rng: np.random.Generator) -> Person:
        weights, chance = self.kinds()
        weight = weights[rng.choice(len(weights), p=chance)]
        order = self.orders[rng.integers(len(self.orders))]
        return Person(weight, order, self.hand, self.share)


_KINDS: Final[tuple[tuple[str, str, tuple[Order, ...]], ...]] = (
    ("sets", "all at once", ("all at once",)),
    ("sets", "set first", ("set first",)),
    ("sets by opponent", "opponent first", ("opponent first",)),
    ("sets by opponent", "opponent, set, card", ("opponent, set, card",)),
    ("opponent", "all at once", ("all at once",)),
    ("any", "mixed orders", asking.ORDERS),
)
HAND_BLIND: Final = (
    Crowd("no habits, mixed orders", "none", 1, asking.ORDERS),
    *(Crowd(f"own {habit} x{times}, {name}", habit, times, orders)
      for times in (3, 5, 10) for habit, name, orders in _KINDS),
)  # fmt: skip
"""Tables where everybody uses the hand only for what is legal."""
HAND_READING: Final = (
    Crowd("likeliest ask", "none", 1, ("all at once",), "likeliest ask", 1),
    Crowd("fuller sets", "none", 1, ("all at once",), "fuller sets", 1),
    Crowd("own any x3, mixed orders; fuller sets half the time", "any", 3, asking.ORDERS,
          "fuller sets", 0.5),
    Crowd("own any x3, mixed orders; likeliest ask half the time", "any", 3, asking.ORDERS,
          "likeliest ask", 0.5),
)  # fmt: skip
CROWDS: Final = (*HAND_BLIND, *HAND_READING)

# ---------------------------------------------------------------- positions


@dataclass(frozen=True, slots=True)
class Record:
    """What is known of a player's earlier asks at each position. ``even`` is how many asks there
    would have been, on average, by somebody who picks an opponent and a set evenly."""

    asked: Floats
    """(asks, opponents, sets)"""
    even: Floats
    """The same shape, from the sets that were open to the player. Only the player knows it."""
    even_public: Floats
    """From the chance that each was, by what everybody knows now."""
    number: Ints
    """(asks): how many earlier asks the player made."""
    seat: Ints


def _held_chance(seat: int, now: Deduction, before: Sequence[AskEvent]) -> Floats:
    """The public chance that ``seat`` held a card of each set before each of its asks: from who
    may have been dealt each card, as known now, and the cards seen to move."""
    dealt = np.array([
        [(mask >> seat & 1) / max(mask.bit_count(), 1) for mask in
         (now.anchor[c] for c in set_cards(s))]
        for s in range(SETS)
    ])  # fmt: skip
    found = []
    for event in before:
        if event.asker == seat:
            chance = 1 - np.prod(1 - dealt, axis=1)
            chance[set_of(event.card)] = 1  # nobody may ask for a set they hold nothing of
            found.append(chance)
        if event.success:
            s = set_of(event.card)
            dealt[s, set_cards(s).index(event.card)] = event.asker == seat
    return np.array(found).reshape(-1, SETS)


@dataclass(frozen=True, slots=True)
class Played:
    """Every ask of some games: the positions, each ask as its place in the flattened (opponent,
    set, place), and the record of who made it."""

    at: asking.Positions
    made: Ints
    record: Record

    @classmethod
    def of(cls, games: Sequence[Played]) -> Played:
        def joined[T](parts: Sequence[T], kind: type[T]) -> dict[str, np.ndarray]:
            return {
                f.name: np.concatenate([getattr(p, f.name) for p in parts])
                for f in fields(kind)  # type: ignore[arg-type]
            }

        at = joined([g.at for g in games], asking.Positions)
        at["game"] = np.repeat(np.arange(len(games)), [len(g.made) for g in games])
        return cls(
            asking.Positions(**at),
            np.concatenate([g.made for g in games]),
            Record(**joined([g.record for g in games], Record)),
        )

    def games(self, first: int, last: int) -> Played:
        """Those of games ``first`` up to ``last``, without a copy."""
        a, b = np.searchsorted(self.at.game, [first, last])
        kept = {f.name: getattr(self.record, f.name)[a:b] for f in fields(Record)}
        return Played(self.at.games(first, last), self.made[a:b], Record(**kept))


def play(crowd: Crowd, seed: int) -> Played:
    """The game from ``seed``, with players drawn from ``crowd`` by the same seed."""
    return read(seed, _game(crowd, seed))


def _game(crowd: Crowd, seed: int) -> Mapping[str, object]:
    people = crowd.draw(np.random.default_rng(seed))
    return play_game((Remembering(Habitual(people), FULL),) * SEATS, seed)


def read(seed: int, game: Mapping[str, object]) -> Played:
    """Every ask of the game from ``seed``, from its record."""
    state, last = new_game(seed), None
    events: list[Event] = []
    found: list[asking.Position] = []
    made: list[int] = []
    asked = np.zeros((SEATS, OPPONENTS, SETS))
    even = np.zeros((SEATS, OPPONENTS, SETS))
    opens: list[list[Floats]] = [[] for _ in range(SEATS)]
    rows: list[tuple[Floats, Floats, Floats, int, int]] = []
    for data in game["actions"]:  # type: ignore[attr-defined]
        action = action_from_data(data)
        if isinstance(action, Ask):
            seat = action.seat
            here = asking.position(state, last, events)
            found.append(here)
            rows.append((
                asked[seat].copy(), even[seat].copy(),
                even_public(state, seat, last, events, opens[seat]), len(opens[seat]), seat,
            ))  # fmt: skip
            s = set_of(action.card)
            o = team_seats(opponent_team(team_of(seat))).index(action.target)
            made.append((o * SETS + s) * PLACES + set_cards(s).index(action.card))
            asked[seat, o, s] += 1
            there = here.there / here.there.sum()
            held = here.legal.any(axis=1)
            even[seat] += there[:, None] * held / held.sum()
            opens[seat].append(there)
        state, records = apply(state, action)
        last = latest_event(records, last)
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
    return Played(
        asking.Positions.of([found]),
        np.array(made),
        Record(
            np.array([r[0] for r in rows]),
            np.array([r[1] for r in rows]),
            np.array([r[2] for r in rows]),
            np.array([r[3] for r in rows]),
            np.array([r[4] for r in rows]),
        ),
    )


def even_public(
    state: State, seat: int, last: Event | None, events: Sequence[Event], opens: Sequence[Floats]
) -> Floats:
    """``Record.even_public`` of ``seat`` now. ``opens`` holds, for each of its earlier asks, the
    even chance of each opponent."""
    if not opens:
        return np.zeros((OPPONENTS, SETS))
    public = deduce(project(state, 0, last), events, use_hand=False)
    held = _held_chance(seat, public, [e for e in events if isinstance(e, AskEvent)])
    return np.array(opens).T @ (held / held.sum(axis=1, keepdims=True))


# ---------------------------------------------------------------- what the models see


def _ratio(asked: Floats, even: Floats) -> Floats:
    """How much oftener than evenly, on a log scale, drawn towards 1 while there are few asks."""
    return np.log((asked + 0.5) / (even + 0.5))


def seen(played: Played, *, hand: bool, record: bool) -> Seen:
    """What a model sees: ``asking``'s features, and the player's record if ``record``. What both
    models see comes first."""
    at, r = played.at, played.record
    plain = Seen.of(at, hand=hand)
    if not record:
        return plain

    def features(asked: Floats, known: Sequence[Floats]) -> list[Floats]:
        return [np.log1p(asked), *(_ratio(asked, even) for even in known)]

    evens = [r.even_public, r.even] if hand else [r.even_public]
    by_set = features(r.asked.sum(axis=1), [e.sum(axis=1) for e in evens])
    by_opponent = features(r.asked.sum(axis=2), [e.sum(axis=2) for e in evens[:1]])
    return Seen(
        plain.open_to,
        plain.card,
        np.concatenate([plain.of_set, np.stack(by_set, axis=-1)], axis=2),
        plain.chance,
        np.concatenate([plain.opponent, np.stack(by_opponent, axis=-1)], axis=2),
        plain.reach,
        np.stack(features(r.asked, evens), axis=-1),
    )


@dataclass(frozen=True, slots=True)
class Compared:
    """Each ask of the games compared on, in bits."""

    gain: Floats
    """The choice gain: how much likelier the model that sees the hand made the ask than the one
    that does not."""
    most: Floats | None
    """What it would be, on average, for ``best_guess`` in place of the model that sees the hand.
    None for players who use their hand."""


def compare(
    crowd: Crowd, train: Played, test: Played, model: asking.Model, *, record: bool
) -> Compared:
    """Fit both models to ``train``'s asks and compare them at ``test``'s."""
    logs = {}
    for hand in (True, False):
        fitted = asking.fit(seen(train, hand=hand, record=record), train.made, model)
        sees = seen(test, hand=hand, record=record)
        logs[hand] = asking.log_chances(sees, test.made, model, fitted)
    gain = (logs[True] - logs[False]) / np.log(2)
    if crowd.uses_hand:
        return Compared(gain, None)
    table = asking.tables(sees, model, fitted)  # of the last one, which does not see the hand
    chance = best_guess(crowd, test)
    made = chance > 0
    apart = np.log(np.where(made, chance, 1.0)) - np.where(made, table, 0.0)
    return Compared(gain, (chance * np.where(made, apart, 0.0)).sum(axis=(1, 2, 3)) / np.log(2))


# ---------------------------------------------------------------- the best possible guesses


def pair_chances(weights: Floats, number: Ints, there: np.ndarray, order: Order) -> Floats:
    """The chance of asking each opponent for any one legal card of each set, for each habit of
    ``weights`` (habits, opponents, sets): (..., habits, opponents, sets). ``number`` (..., sets)
    says how many cards of each set are legal. It is ``asking.in_order`` for weights that are alike
    within a set, and ``there`` is one table's."""
    k = number[..., None, :].astype(float)
    some = k > 0
    w = weights * there[:, None]
    set_level = w.sum(axis=1)
    within = np.divide(w, set_level[:, None], out=np.zeros(w.shape), where=set_level[:, None] > 0)
    each = np.divide(1.0, k, out=np.zeros(k.shape), where=some)
    if order in ("all at once", "card first"):
        total = (set_level * k).sum(axis=-1)[..., None, None]
        return np.where(some[..., None, :], w / total, 0.0)
    if order in ("set first", "set, opponent, card"):
        first = set_level * some / (set_level * some).sum(axis=-1, keepdims=True)
        return (first * each)[..., None, :] * within
    opponent = w.sum(axis=2)
    opponent = (opponent / opponent.sum(axis=1, keepdims=True))[..., None]
    counted = k if order == "opponent first" else some.astype(float)
    below = (w * counted[..., None, :]).sum(axis=-1, keepdims=True)
    chance = opponent * w * some[..., None, :] / np.where(below > 0, below, 1.0)
    return chance if order == "opponent first" else chance * each[..., None, :]


def one_chance(
    weights: Floats, number: Ints, there: np.ndarray, order: Order, ask: tuple[int, int]
) -> Floats:
    """``pair_chances`` of one opponent and set, (..., habits), without working out the others."""
    o, s = ask
    k = number.astype(float)
    some = (k > 0).astype(float)
    w = weights * there[:, None]
    set_level = w.sum(axis=1)
    here = some[..., s, None]
    each = here / np.maximum(k[..., s, None], 1.0)
    if order in ("opponent first", "opponent, set, card"):
        opponent = w[:, o].sum(axis=1) / w.sum(axis=(1, 2))
        if order == "opponent first":
            return opponent * w[:, o, s] * here / (k @ w[:, o].T)
        return opponent * w[:, o, s] * each / (some @ w[:, o].T)
    if order in ("all at once", "card first"):
        return w[:, o, s] * here / (k @ set_level.T)
    return w[:, o, s] * each / (some @ set_level.T)


def _ways(crowd: Crowd) -> tuple[Floats, list[tuple[Order, float]], Floats]:
    """Every habit, every order with its chance (some are alike here), and the chance of each
    habit."""
    weights, prior = crowd.kinds()
    alike = {"set, opponent, card": "set first", "card first": "all at once"}
    orders = Counter(alike.get(order, order) for order in crowd.orders)
    return weights, [(o, n / len(crowd.orders)) for o, n in orders.items()], prior  # type: ignore[misc]


def best_guess(crowd: Crowd, played: Played) -> Floats:
    """The chance of each ask for somebody who sees the player's hand and every earlier ask, and
    knows how the players of ``crowd`` are drawn but not who this one is. Nothing that sees the
    hand and not the habit itself can predict the asks better. For players who ignore their hand."""
    assert not crowd.uses_hand
    weights, orders, prior = _ways(crowd)
    start = np.log(np.stack([prior * share for _, share in orders]))
    at, found = played.at, np.zeros((len(played.made), OPPONENTS, SETS))
    opponent, set_, _ = np.unravel_index(played.made, asking.SHAPE)
    number = at.open_to.any(axis=1).sum(axis=2)
    belief: dict[tuple[int, int], Floats] = {}
    for i, who in enumerate(zip(at.game.tolist(), played.record.seat.tolist(), strict=True)):
        now = belief.get(who, start)
        each = np.stack([pair_chances(weights, number[i], at.there[i], o) for o, _ in orders])
        found[i] = np.tensordot(_shares(now), each, 2)
        belief[who] = now + np.log(each[..., opponent[i], set_[i]])
    return np.where(at.open_to, found[..., None], 0.0)


def _shares(logs: Floats) -> Floats:
    powers = np.exp(logs - logs.max())
    return np.asarray(powers / powers.sum())


@dataclass(frozen=True, slots=True)
class Unavoidable:
    """At one ask, how much better ``best_guess`` predicts than the best guess without the hand, in
    bits on average, and the same when that one is worked out from half as many deals."""

    number: int
    """How many earlier asks the player made."""
    apart: float
    half: float


def unavoidable(crowd: Crowd, seed: int, *, every: int, deals: int) -> list[Unavoidable]:
    """At one ask in ``every`` of the game from ``seed``. The best guess without the hand weighs
    each habit by how likely it makes the earlier asks, over ``deals`` deals drawn evenly from those
    that fit what everybody has seen. What can be asked for now is only the list to choose from. It
    does not use what the others' habits say of the deal, so it is a little worse than the best."""
    assert not crowd.uses_hand
    weights, orders, prior = _ways(crowd)
    start = np.log(np.stack([prior * share for _, share in orders]))[:, None]
    state, last = new_game(seed), None
    there = np.zeros(OPPONENTS, dtype=bool)
    events: list[Event] = []
    found: list[Unavoidable] = []
    theres: dict[int, np.ndarray] = {}  # by the number of the ask
    count = 0
    for data in _game(crowd, seed)["actions"]:  # type: ignore[attr-defined]
        action = action_from_data(data)
        if isinstance(action, Ask):
            seat = action.seat
            opponents = team_seats(opponent_team(team_of(seat)))
            there = np.array([bool(state.hands[t]) for t in opponents])
            if count % every == every // 2:
                fits = Deals(constraints(project(state, 0, last), events, use_hand=False))
                rng = SplitMix64(seed * 1_000 + count)
                drawn = [new_game(seed).hands[seat], *(fits.draw(rng)[seat] for _ in range(deals))]
                held = np.zeros((deals + 1, SETS, PLACES), dtype=bool)
                for row, hand in enumerate(drawn):
                    held.reshape(deals + 1, -1)[row, [PLACE[card] for card in hand]] = True
                logs = np.broadcast_to(start, (len(orders), deals + 1, len(weights))).copy()
                number = 0
                for event in events:
                    if isinstance(event, CallEvent):
                        held[:, event.set_id] = False
                    if not isinstance(event, AskEvent):
                        continue
                    s, place = divmod(PLACE[event.card], PLACES)
                    if event.asker == seat:
                        number += 1
                        o, legal = opponents.index(event.target), _legal(held)
                        for j, (order, _) in enumerate(orders):
                            logs[j] += np.log(
                                one_chance(weights, legal, theres[event.number], order, (o, s))
                            )
                    if event.success:
                        held[:, s, place] = event.asker == seat
                each = np.stack([
                    pair_chances(weights, _legal(held[0]), there, order) for order, _ in orders
                ])  # fmt: skip
                best = np.tensordot(_shares(logs[:, 0]), each, 2)
                guesses = [
                    np.tensordot(_shares(logs[:, 1 : n + 1]).sum(axis=1), each, 2)
                    for n in (deals, deals // 2)
                ]
                made = best > 0
                cards = np.broadcast_to(_legal(held[0]), best.shape)[made] * best[made]
                found.append(
                    Unavoidable(number, *(float(cards @ np.log2(best[made] / g[made]))
                                          for g in guesses))
                )  # fmt: skip
            count += 1
        state, records = apply(state, action)
        last = latest_event(records, last)
        for record in records:
            if isinstance(record, AskEvent):
                theres[record.number] = there
            if isinstance(record, AskEvent | CallEvent | ChoiceEvent):
                events.append(record)
    return found


PLACE: Final = {card: s * PLACES + i for s in range(SETS) for i, card in enumerate(set_cards(s))}


def _legal(held: np.ndarray) -> Ints:
    """How many cards of each set may be asked for, by somebody who holds ``held``."""
    number = held.sum(axis=-1)
    return np.where(number > 0, PLACES - number, 0)
