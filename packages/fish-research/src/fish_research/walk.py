"""Beliefs about players who choose at random, in games of any length (MMA4; docs/placebo.md §6).

``fish_research.randomplay`` weighs deals drawn evenly. After a hundred asks nearly all the
weight is on a few of them. ``believe`` gets there by stages instead (sequential Monte Carlo). A
crowd of deals is drawn evenly. The chances of what was seen are then brought in a little at a
time: at each stage the deals that became likelier are copied and the others dropped, and each deal
walks on by swapping cards between seats, accepted so that deals keep their right proportions
(Metropolis's rule). Copying is what lets it cross between deals that no swap connects. Where few
deals fit, all of them are weighed and the answer is exact.

Two models of random players:

- ``B0``: six of our random bots, whose turns are an ask or a call, evenly over all of them.
- ``ASKERS``: players of any kind who, when they ask, pick evenly among the asks the rules allow
  them. Their calls say nothing. This is "the rules, and asks made at random", for people's games.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final, Literal, cast

import numpy as np
from numpy.typing import NDArray

from fish_agents.b1 import certain_calls, decide
from fish_agents.layer2 import Deals, count
from fish_agents.memory import FULL, Memory, Remembering
from fish_agents.play import play_game
from fish_research.features import Hands, Shown, Table, deduced, read
from fish_research.randomplay import QUIET, WINS, Beliefs, table_of
from fish_rules.action_index import CALL_BASE
from fish_rules.cards import CARDS, HAND_SIZE, NUM_SETS, SEATS, Hand, Seat, set_of, team_of
from fish_rules.codec import action_from_data
from fish_rules.deduce.history import Constraints
from fish_rules.engine import replay
from fish_rules.events import AskEvent, CallEvent
from fish_rules.rng import SplitMix64
from fish_rules.state import CallSource, Phase, new_game
from fish_rules.view import PlayerView

type Model = Literal["B0", "ASKERS"]
type Ints = NDArray[np.int64]
type Floats = NDArray[np.float64]

CROWD: Final = 1_000
WALK: Final = 40
"""Swaps tried by every deal at each stage."""
SHARE: Final = 0.6
"""Each stage goes as far as leaves the crowd worth this share of itself."""
FEW: Final = 3_000
"""Up to this many fitting deals, all are weighed."""


@dataclass(frozen=True, slots=True)
class Turns:
    """Each seat's asks and turn calls, padded to the longest list: for seat s and its a-th,
    ``open_asks[s, k, n, a]`` cards of set k it could ask for had it been dealt n of the set,
    ``targets`` and ``others`` the T and K of docs/placebo.md §2, and whether it was a call."""

    open_asks: Floats
    targets: Floats
    others: Floats
    call: NDArray[np.bool_]


def turns(first: Seat, shown: Sequence[Shown], model: Model) -> Turns:
    """What of ``shown`` depends on the hands, under ``model``."""
    moved = np.zeros((len(SEATS), NUM_SETS), dtype=np.int64)
    closed = [False] * NUM_SETS
    sizes = [HAND_SIZE] * len(SEATS)
    dealt = np.arange(7)
    found: list[list[tuple[Floats, float, float, bool]]] = [[] for _ in SEATS]
    turn: Seat | None = first
    for item in shown:
        event = item.event
        asked = isinstance(event, AskEvent)
        called = (
            model == "B0"
            and isinstance(event, CallEvent)
            and event.source is not CallSource.RUNOUT
            and event.caller == turn
        )
        if turn is not None and (asked or called):
            held = dealt[None, :] + moved[turn][:, None]
            could = np.where(held > 0, 6 - held, 0).astype(np.float64)
            could[closed] = 0
            targets = sum(1 for s in SEATS if team_of(s) != team_of(turn) and sizes[s])
            others = float(closed.count(False)) if model == "B0" else 0.0
            found[turn].append((could, float(targets), others, called))
        if isinstance(event, AskEvent) and event.success:
            k = set_of(event.card)
            moved[event.asker, k] += 1
            moved[event.target, k] -= 1
            sizes[event.asker] += 1
            sizes[event.target] -= 1
        elif isinstance(event, CallEvent):
            closed[event.set_id] = True
            for holder in event.holders:
                sizes[holder] -= 1
        turn = item.turn
    most = max(1, *map(len, found))
    open_asks = np.zeros((len(SEATS), NUM_SETS, 7, most))
    targets_of, others_of = np.zeros((len(SEATS), most)), np.ones((len(SEATS), most))
    call = np.zeros((len(SEATS), most), dtype=np.bool_)
    for s, rows in enumerate(found):
        for a, (could, t, k, was_call) in enumerate(rows):
            open_asks[s, :, :, a] = could
            targets_of[s, a], others_of[s, a], call[s, a] = t, k, was_call
    return Turns(open_asks, targets_of, others_of, call)


def log_terms(t: Turns, seats: Ints, open_now: Floats) -> Floats:
    """The log chance of everything ``seats`` did, one seat a row, when they could ask for
    ``open_now`` cards each time. Up to what every deal shares."""
    actions = t.targets[seats] * open_now + t.others[seats]
    actions = np.maximum(actions, 1e-9)  # swaps the rules forbid are tried too, and turned down
    logs = -np.log(actions)
    called = t.call[seats]
    if called.any():
        both = np.log(WINS / t.others[seats] + QUIET / actions)
        logs = np.where(called, both, logs)
    return logs.sum(axis=1)


class Crowd:
    """Many deals that fit ``c``. ``heat`` is how much of the chances is in, from 0 to 1."""

    def __init__(self, c: Constraints, t: Turns, start: Ints, rng: np.random.Generator) -> None:
        self.t, self.rng, self.dealt = t, rng, start
        self.rows, self.heat = np.arange(len(start)), 0.0
        self.can = np.array([[bool(mask >> s & 1) for s in SEATS] for mask in c.allowed])
        self.free = np.flatnonzero(self.can.sum(axis=1) > 1)
        self.set_of = np.array([set_of(card) for card in CARDS])
        self.held = np.zeros((len(start), len(SEATS), NUM_SETS), dtype=np.int64)
        for card in CARDS:
            self.held[self.rows, start[:, card], set_of(card)] += 1
        self.fact_seat = np.array([f.seat for f in c.at_least_one], dtype=np.int64)
        self.fact = np.zeros((len(c.at_least_one), len(CARDS)), dtype=np.int64)
        for n, f in enumerate(c.at_least_one):
            self.fact[n, list(f.cards)] = 1
        self.met = np.stack(
            [((start == f.seat) @ self.fact[n]) for n, f in enumerate(c.at_least_one)], axis=1
        ) if c.at_least_one else np.zeros((len(start), 0), dtype=np.int64)  # fmt: skip
        self.open_now = np.stack(
            [
                sum(t.open_asks[s, k, self.held[:, s, k]] for k in range(NUM_SETS))
                for s in SEATS
            ],
            axis=1,
        )  # fmt: skip
        self.logs = np.stack(
            [log_terms(t, np.full(len(start), s), self.open_now[:, s]) for s in SEATS], axis=1
        )

    def total(self) -> Floats:
        """Each deal's log chance."""
        return self.logs.sum(axis=1)

    def warm(self) -> None:
        """One stage: raise the heat as far as ``SHARE`` allows, and copy or drop deals to match."""
        logs = self.total()
        logs -= logs.max()

        def worth(more: float) -> float:
            w = np.exp(more * logs)
            return float(w.sum() ** 2 / (w**2).sum()) / len(w)

        low, high = 0.0, 1 - self.heat
        if worth(high) < SHARE:
            for _ in range(40):
                middle = (low + high) / 2
                low, high = (middle, high) if worth(middle) >= SHARE else (low, middle)
            high = low
        self.heat = 1.0 if self.heat + high > 1 - 1e-9 else self.heat + high
        w = np.exp(high * logs)
        edges = np.cumsum(w) / w.sum()
        n = len(w)
        chosen = np.searchsorted(edges, (self.rng.random() + np.arange(n)) / n).clip(max=n - 1)
        for name in ("dealt", "held", "met", "open_now", "logs"):
            setattr(self, name, getattr(self, name)[chosen])

    def step(self) -> int:
        """Every deal tries to swap two cards of two seats; returns how many did."""
        n, rows = len(self.rows), self.rows
        i = self.free[self.rng.integers(len(self.free), size=n)]
        j = self.free[self.rng.integers(len(self.free), size=n)]
        a, b = self.dealt[rows, i], self.dealt[rows, j]
        fine = (a != b) & self.can[i, b] & self.can[j, a]
        change = (self.fact[:, j] - self.fact[:, i]).T
        change = change * ((self.fact_seat == a[:, None]).astype(np.int64)
                           - (self.fact_seat == b[:, None]))  # fmt: skip
        fine &= (self.met + change >= 1).all(axis=1)
        si, sj = self.set_of[i], self.set_of[j]
        at = self.t.open_asks
        ai, aj = self.held[rows, a, si], self.held[rows, a, sj]
        bi, bj = self.held[rows, b, si], self.held[rows, b, sj]
        other = (si != sj) & fine
        # where the sets are the same nobody's counts change, so neither does any chance
        down, up = np.maximum(ai - 1, 0), np.minimum(aj + 1, 6)
        new_a = (
            self.open_now[rows, a] + at[a, si, down] - at[a, si, ai] + at[a, sj, up] - at[a, sj, aj]
        )
        down, up = np.maximum(bj - 1, 0), np.minimum(bi + 1, 6)
        new_b = (
            self.open_now[rows, b] + at[b, sj, down] - at[b, sj, bj] + at[b, si, up] - at[b, si, bi]
        )
        logs_a, logs_b = log_terms(self.t, a, new_a), log_terms(self.t, b, new_b)
        gain = np.where(other, logs_a + logs_b - self.logs[rows, a] - self.logs[rows, b], 0.0)
        go = fine & (np.log(self.rng.random(n)) < self.heat * gain)
        self.dealt[rows[go], i[go]], self.dealt[rows[go], j[go]] = b[go], a[go]
        self.met[go] += change[go]
        go &= si != sj
        r = rows[go]
        np.add.at(self.held, (r, a[go], si[go]), -1)
        np.add.at(self.held, (r, a[go], sj[go]), 1)
        np.add.at(self.held, (r, b[go], sj[go]), -1)
        np.add.at(self.held, (r, b[go], si[go]), 1)
        self.open_now[r, a[go]], self.open_now[r, b[go]] = new_a[go], new_b[go]
        self.logs[r, a[go]], self.logs[r, b[go]] = logs_a[go], logs_b[go]
        return int(go.sum())


def _start(deals: Deals, number: int | None, rng: SplitMix64) -> Ints:
    """Deals drawn evenly, a row each: the seat dealt each card. All of them if no number."""
    size = deals.total if number is None else number
    out = np.empty((size, len(CARDS)), dtype=np.int64)
    for n, row in enumerate(out):
        for s, held in enumerate(deals.nth(n) if number is None else deals.draw(rng)):
            row[list(held)] = s
    return out


def believe(
    table: Table, seen: int, seat: Seat, hand: Hand, model: Model, seed: int,
    *, crowd: int = CROWD, walk: int = WALK, few: int = FEW,
) -> tuple[Beliefs, Beliefs]:  # fmt: skip
    """``seat``'s belief after ``seen`` events if the others choose as ``model`` says, beside B2's
    exact one, from two crowds that never meet: how far they differ shows the sampling error. The
    same exact belief twice where few deals fit."""
    known = deduced(table, seen, seat, hand)
    c = known.constraints
    cards = [card for card in CARDS if len(known.possible(card)) > 1]
    deals, draws, rng = Deals(c), SplitMix64(seed), np.random.default_rng(seed)
    what = turns(table.first, table.shown[:seen], model)
    if deals.total <= few:
        everyone = Crowd(c, what, _start(deals, None, draws), rng)
        logs = everyone.total()
        w = np.exp(logs - logs.max())
        where = everyone.dealt[:, cards]
        even = table_of(where, np.ones(len(w)))
        both = Beliefs(tuple(cards), even, table_of(where, w), float("inf"))
        return both, both
    counted = count(c)
    b2 = np.array([[w / counted.total for w in counted.ways(card)] for card in cards])

    def one() -> Beliefs:
        people = Crowd(c, what, _start(deals, crowd, draws), rng)
        while people.heat < 1:
            people.warm()
            for _ in range(walk):
                people.step()
        sums, kept = np.zeros((len(cards), len(SEATS))), 0
        for n in range(4 * walk):
            people.step()
            if n % 10 == 9:
                sums += table_of(people.dealt[:, cards], np.ones(crowd))
                kept += 1
        return Beliefs(tuple(cards), b2, sums / kept, float(crowd))

    return one(), one()


class AskAtRandom:
    """Plays as B1 does, except that every ask is an even pick among the legal ones: a careful
    player whose asks use the hand only for what the rules allow. For measurements, not a bot of
    the study."""

    def act(self, view: PlayerView, memory: Memory, rng: SplitMix64) -> int:
        """B1's calls, assignments and choices; a random ask on a turn with nothing to call."""
        if view.phase is Phase.TURN:
            asks = [index for index in view.legal if index < CALL_BASE]
            if asks and not certain_calls(view.seat, memory.deduction, view.scored_by):
                return rng.choice(asks)
        return decide(view, memory.deduction, rng)


def random_askers(seed: int) -> tuple[Table, tuple[Hands, ...]]:
    """A game between six of them, with full memory: its table and its hands."""
    data = play_game([Remembering(AskAtRandom(), FULL) for _ in SEATS], seed)
    actions = [action_from_data(a) for a in cast("list[Mapping[str, object]]", data["actions"])]
    return read(new_game(seed), replay(seed, actions))
