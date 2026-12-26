"""Two teams that agree their plans before play, solved exactly (GT2; docs/miniature.md §3).

Each team draws a **joint plan** from a lottery agreed in advance, and then its members see only
their own hands and what is public. The game between the teams is finite and zero-sum, so it has one
value, and a pair of best lotteries (TMECor: docs/framing.md §2).

**The game** is a tree of public histories. Everything a player does is seen by all, so a player's
information is the public history and its own **type**, the hand it was dealt. A joint plan says
what each type does at each history. The payoff between two plans is the sum, over the ends of the
game and the deals, of P(deal) x payoff x (team 0's plan plays to that end with that deal) x (team
1's does).

**Best reply.** Against a fixed lottery, a plan is found from the end of the tree back. What it can
still win from a history depends on which types of each teammate would have played there, so that is
what is tabulated: ``value[types of the first, types of the second, ...]``. The player to move
splits its types among the actions, and the best split comes from adding one action at a time. This
finds the best of all joint plans without listing them.

**Double oracle** (McMahan, Gordon and Blum, 2003). Solve the game between a few plans of each
team by linear programming, add each team's best reply to the other's lottery, and repeat. Team 0's
best reply shows that no lottery of its own can earn more against that lottery of team 1's, so it
bounds the value from above, and team 1's bounds it from below. When the bounds meet the value is
proved, however the plans were found.

**Symmetry.** Where relabelling the cards or seats changes nothing, a tree may keep one history of
each kind: a ``Link`` says how the labels change on the way. Every lottery is then averaged over the
relabellings, which loses nothing: averaging a best lottery leaves it best.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache, reduce
from typing import Any

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_array

type Floats = np.ndarray[Any, np.dtype[np.float64]]
type Ints = np.ndarray[Any, np.dtype[np.intp]]
type Relabel = tuple[tuple[int, tuple[int, ...]], ...]
"""For each seat here: the seat it is there, and for each of its types the type there, or -1 if
the type cannot have got there."""


MOST_TYPES = 12
"""A best reply tabulates every set of each player's types, so each type doubles the work."""


@dataclass(frozen=True, slots=True)
class Link:
    child: int
    relabel: Relabel
    chance: float = 1.0
    """The probability of this branch, for what is random and does not depend on the deal."""


@dataclass(frozen=True, slots=True)
class Option:
    """An action: the types that may take it, as bits, and where it can lead. Which of those
    happens depends on the deal. A link that can only end with payoff 0 may be left out. ``label``
    says what the action is, and changes nothing. ``ranked``: a blind team (``Solver``) has to
    choose among such options without looking at its hand."""

    legal: int
    links: tuple[Link, ...]
    label: tuple[object, ...] = ()
    ranked: bool = False


@dataclass(frozen=True, slots=True)
class End:
    """The end of the game. ``pays``: for each deal that gets here, the types and P(deal) x team 0's
    payoff. ``same``: relabellings that change nothing here, enough to generate all of them.

    With ``owner``, one team has a last guess to make alone: each of its seats is equally likely to
    be the one that guesses, and must name its teammates' types. ``pays`` then has P(deal) alone,
    and ``right`` and ``wrong`` are what the guess is worth to the owner.

    With ``record``, ``pays`` has P(deal) alone and nothing is paid. Such an end is only there so
    that a plan's reach says how often play comes this way."""

    pays: tuple[tuple[tuple[int, ...], float], ...]
    same: tuple[Relabel, ...] = ()
    owner: int | None = None
    right: float = 1.0
    wrong: float = -1.0
    record: bool = False


@dataclass(frozen=True, slots=True)
class Node:
    """``types``: how many types each seat still has. ``seat``: who moves, or None for chance.
    ``acted``: seats that have moved before, whose plans may have kept some types from here."""

    types: tuple[int, ...]
    acted: frozenset[int]
    seat: int | None = None
    options: tuple[Option, ...] = ()
    end: End | None = None


@dataclass(frozen=True, slots=True)
class Game:
    """``teams``: the seats of each. ``nodes``: the root first, and every child after its parent."""

    teams: tuple[tuple[int, ...], tuple[int, ...]]
    nodes: tuple[Node, ...]


@dataclass(frozen=True, slots=True)
class Solution:
    """``low`` and ``high`` bound the value to team 0. ``plans`` and ``lotteries``: for each team,
    the plans found (one row each, as ``Solver.reach`` returns them) and their probabilities."""

    low: float
    high: float
    rounds: int
    plans: tuple[Floats, Floats]
    lotteries: tuple[Floats, Floats]

    @property
    def value(self) -> float:
        return (self.low + self.high) / 2


@cache
def _splits(k: int, legal: int) -> tuple[Ints, Ints, Ints]:
    """Every (set of types, legal subset of it), sorted by set, and where each set starts."""
    whole, part, starts = [], [], []
    for mask in range(1 << k):
        starts.append(len(whole))
        room = mask & legal
        sub = room
        while True:
            whole.append(mask)
            part.append(sub)
            if not sub:
                break
            sub = (sub - 1) & room
    return np.array(whole), np.array(part), np.array(starts)


@cache
def _moved(types: tuple[int, ...], there: bool, *, here: bool) -> Ints:
    """The set of types a set becomes, for every set here (or only the whole, if the seat has not
    acted here), as an index there."""
    masks = range(1 << len(types)) if here else (len(types) and (1 << len(types)) - 1,)
    if not there:
        return np.zeros(len(masks), dtype=np.intp)
    return np.array(
        [sum(1 << t for i, t in enumerate(types) if mask >> i & 1 and t >= 0) for mask in masks]
    )


def _sums(a: Floats, axis: int, *, acted: bool) -> Floats:
    """Along one axis, from a number for each type to the total for each set of types."""
    if not acted:
        return a.sum(axis=axis, keepdims=True)
    k = a.shape[axis]
    before = (slice(None),) * axis
    out = np.zeros((*a.shape[:axis], 1 << k, *a.shape[axis + 1 :]))
    for t in range(k):
        half, one = 1 << t, (*before, slice(t, t + 1))
        np.add(out[(*before, slice(half))], a[one], out=out[(*before, slice(half, 2 * half))])
    return out


def _tops(a: Floats, axis: int, *, acted: bool) -> Floats:
    """As ``_sums``, for the largest. All numbers are at least 0."""
    if not acted:
        return a.max(axis=axis, keepdims=True)
    a = np.moveaxis(a, axis, 0)
    out = np.zeros((1, *a.shape[1:]))
    for row in a:
        out = np.concatenate([out, np.maximum(out, row)])
    return np.moveaxis(out, 0, axis)


def _by_rank(
    ranked: Sequence[tuple[Floats, int]], k: int, legal: int
) -> tuple[Floats, dict[int, Ints]]:
    """For each set of types, the most that one order of the options can earn it when every type
    takes the first that is legal for it. Also, for each set of types still to be served, the
    option (by position) that is best next."""
    masks = np.arange(1 << k)
    order: dict[int, Ints] = {}
    best: dict[int, Floats] = {0: np.zeros_like(ranked[0][0])}

    def serve(room: int) -> Floats:
        if room not in best:
            worths = [
                gain[masks & room & mask] + serve(room & ~mask)
                if room & mask
                else np.full(gain.shape, -np.inf)
                for gain, mask in ranked
            ]
            order[room] = np.argmax(worths, axis=0)
            best[room] = np.max(worths, axis=0)
        return best[room]

    return serve(legal), order


@dataclass(frozen=True, slots=True)
class _Splitting:
    """``steps``: the best total for each set of the mover's types, sharing them among none of the
    options, then the first of ``gains``, the first two, and so on, with the mover's axis first.
    ``gains``: what the ``open`` options are worth to each set of types, and the set each is legal
    for; then the ``ranked`` ones of a blind team as one, with their best ``order``. ``alone``: what
    the best option that ends the game is worth to each type (``which`` it is), as a last step."""

    steps: list[Floats]
    gains: list[tuple[Floats, int]]
    open: list[int]
    ranked: list[int]
    order: dict[int, Ints]
    whole: int
    alone: Floats | None
    which: Ints

    def chosen(self, node: Node, left: int, rest: tuple[int, ...]) -> list[int]:
        """The types among ``left`` that take each option, given the ``rest`` of the team's."""
        out = [0] * len(node.options)
        at = (slice(None), *rest)
        steps = list(self.steps)
        if self.alone is not None:
            steps.pop()
            alone = self.alone[at]
            taken = _pick(steps[-1][at], _sums(alone, 0, acted=True), left, self.whole)
            for t in range(len(alone)):
                if taken >> t & 1:
                    out[int(self.which[(t, *rest)])] |= 1 << t
            left ^= taken
        for step in range(len(self.gains) - 1, -1, -1):
            gain, legal = self.gains[step]
            taken = _pick(steps[step][at], gain[at], left, legal)
            left ^= taken
            if step < len(self.open):
                out[self.open[step]] = taken
                continue
            room = legal
            while room:
                j = self.ranked[int(self.order[room][(taken, *rest)])]
                out[j] = taken & room & node.options[j].legal
                room &= ~node.options[j].legal
        assert left == 0
        return out


def _pick(before: Floats, gain: Floats, left: int, legal: int) -> int:
    """The types among ``left`` that should take an option, the rest being worth ``before``."""
    room = left & legal
    sub, best, pick = room, -np.inf, 0
    while True:
        worth = before[left ^ sub] + gain[sub]
        if worth > best:
            best, pick = worth, sub
        if not sub:
            return pick
        sub = (sub - 1) & room


def _bits(mask: int, k: int) -> Floats:
    return np.array([float(mask >> i & 1) for i in range(k)])


@dataclass(frozen=True, slots=True)
class _Ends:
    """Links that end the game, with nothing more for the team to decide. ``cells``: for each link
    and each of the team's types here, its place in a reach (the last place, always 0, if the types
    cannot get there)."""

    cells: Ints
    chance: Floats

    def worth(self, faced: Floats) -> Floats:
        """What reaching these ends earns, for each of the team's types."""
        return np.tensordot(self.chance, faced[self.cells], axes=1)


@dataclass(frozen=True, slots=True)
class _Way:
    """An option as one team sees it: its ends, and the links where the team may yet decide."""

    ends: _Ends | None
    links: tuple[Link, ...]


class Solver:
    """``blind``: teams that must act the same way whatever they hold, as far as the rules allow. At
    each history such a player puts its ``ranked`` options in an order, and takes the first that is
    legal for its type. Which other options it takes may still depend on its type."""

    def __init__(self, game: Game, blind: tuple[bool, bool] = (False, False)) -> None:
        self.game = game
        self.blind = blind
        nodes = game.nodes
        if any(node.types[s] > MOST_TYPES for node in nodes for s in node.acted):
            raise ValueError("too many types to tabulate every set of them")
        self.ends = [i for i, node in enumerate(nodes) if node.end is not None]
        # How many histories each node stands for, and how likely chance is to allow them.
        self.count = [0] * len(nodes)
        self.chance = [0.0] * len(nodes)
        self.count[0], self.chance[0] = 1, 1.0
        for i, node in enumerate(nodes):
            for option in node.options:
                for link in option.links:
                    if link.child <= i:
                        raise ValueError("a child comes before its parent")
                    self.count[link.child] += self.count[i]
                    self.chance[link.child] += self.chance[i] * link.chance
        self.shapes = tuple(
            {i: tuple(nodes[i].types[s] for s in seats) for i in self.ends} for seats in game.teams
        )
        self.at: tuple[dict[int, slice], dict[int, slice]] = ({}, {})
        self.size = [0, 0]
        for side in (0, 1):
            for i in self.ends:
                n = int(np.prod(self.shapes[side][i]))
                self.at[side][i] = slice(self.size[side], self.size[side] + n)
                self.size[side] += n
        self._pays = self._matrix()
        self._weight = np.zeros(self.size[0])
        for i in self.ends:
            self._weight[self.at[0][i]] = self.chance[i]
        self._times = (self._counts(0), self._counts(1))
        self._orbits = (self._average(0), self._average(1))
        self._ways = tuple(
            [
                ([self._way(side, node, [option]) for option in node.options])
                if node.seat in game.teams[side]
                else [self._way(side, node, node.options)]
                for node in nodes
            ]
            for side in (0, 1)
        )

    def _counts(self, side: int) -> Floats:
        out = np.ones(self.size[side])
        for i in self.ends:
            out[self.at[side][i]] = self.count[i]
        return out

    def _way(self, side: int, node: Node, options: Sequence[Option]) -> _Way:
        """What ``options`` lead to. Where the team is not to move, all are taken at once."""
        seats = self.game.teams[side]
        shape = tuple(node.types[s] for s in seats)
        cells, chances, links = [], [], []
        for link in (link for option in options for link in option.links):
            end = self.game.nodes[link.child].end
            if end is None or end.owner == side:
                links.append(link)
                continue
            there = self.shapes[side][link.child]
            where = np.zeros(shape, dtype=np.intp) + self.at[side][link.child].start
            dead = np.zeros(shape, dtype=bool)
            strides = [int(np.prod(there[a + 1 :])) for a in range(len(there))]
            for axis, s in enumerate(seats):
                seat, types = link.relabel[s]
                along = [1] * len(shape)
                along[axis] = shape[axis]
                moved = np.array(types).reshape(along)
                where += np.maximum(moved, 0) * strides[seats.index(seat)]
                dead |= moved < 0
            where[dead] = self.size[side]
            cells.append(where)
            chances.append(link.chance)
        ends = _Ends(np.array(cells), np.array(chances)) if cells else None
        return _Way(ends, tuple(links))

    def cell(self, side: int, i: int, types: Sequence[int]) -> int:
        own = tuple(types[s] for s in self.game.teams[side])
        return self.at[side][i].start + int(np.ravel_multi_index(own, self.shapes[side][i]))

    def _matrix(self) -> csr_array:
        rows, cols, data = [], [], []
        for i in self.ends:
            end = self.game.nodes[i].end
            assert end is not None
            if end.record:
                continue
            sign = -1.0 if end.owner == 1 else 1.0
            for types, p in end.pays:
                rows.append(self.cell(0, i, types))
                cols.append(self.cell(1, i, types))
                data.append(sign * p)
        return csr_array((data, (rows, cols)), shape=(self.size[0], self.size[1]))

    def _average(self, side: int) -> tuple[Ints, Floats]:
        """For each cell, which group of interchangeable cells it is in, and the groups' sizes."""
        parent = list(range(self.size[side]))

        def root(x: int) -> int:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        seats = self.game.teams[side]
        for i in self.ends:
            end = self.game.nodes[i].end
            assert end is not None
            shape = self.shapes[side][i]
            for relabel in end.same:
                for own in np.ndindex(shape):
                    there = [0] * len(self.game.nodes[i].types)
                    for s, t in zip(seats, own, strict=True):
                        seat, types = relabel[s]
                        there[seat] = types[t]
                    a = root(self.at[side][i].start + int(np.ravel_multi_index(own, shape)))
                    b = root(self.cell(side, i, there))
                    parent[a] = b
        groups = np.array([root(x) for x in range(self.size[side])], dtype=np.intp)
        return groups, np.maximum(np.bincount(groups, minlength=self.size[side]), 1).astype(float)

    # ------------------------------------------------------------ best reply

    def best_reply(self, side: int, other: Floats) -> tuple[float, Floats]:
        """The most ``side`` can earn against the other team's lottery ``other`` (a mixture of its
        plans' reaches), and a plan that earns it."""
        faced = np.append(self._pays @ other if side == 0 else -(self._pays.T @ other), 0.0)
        values: dict[int, Floats] = {}
        for i in range(len(self.game.nodes) - 1, -1, -1):
            end = self.game.nodes[i].end
            if end is None or end.owner == side or i == 0:
                values[i] = self._value(side, i, faced, values)
        return float(values[0].reshape(-1)[-1]), self.reach(side, faced, values)

    def _by_set(self, side: int, node: Node, own: Floats) -> Floats:
        """From a number for each of the team's types to the total for each set of them."""
        for axis, s in enumerate(self.game.teams[side]):
            own = _sums(own, axis, acted=s in node.acted)
        return own

    def _value(self, side: int, i: int, faced: Floats, values: dict[int, Floats]) -> Floats:
        node = self.game.nodes[i]
        seats = self.game.teams[side]
        if node.end is not None:
            own = faced[self.at[side][i]].reshape(self.shapes[side][i])
            if node.end.owner == side:
                return self._guess(node, seats, own)
            return self._by_set(side, node, own)
        if node.seat not in seats:
            (way,) = self._ways[side][i]
            total = np.zeros([1 << node.types[s] if s in node.acted else 1 for s in seats])
            if way.ends is not None:
                total += self._by_set(side, node, way.ends.worth(faced))
            for link in way.links:
                total += self._follow(side, node, link, values, None)
            return total
        assert node.seat is not None
        axis = seats.index(node.seat)
        best = self._splitting(side, i, faced, values).steps[-1]
        if node.seat not in node.acted:
            best = best[-1:]
        return np.moveaxis(best, 0, axis)

    def _guess(self, node: Node, seats: tuple[int, ...], own: Floats) -> Floats:
        assert node.end is not None
        total: Floats | float = 0.0
        for guesser in range(len(seats)):
            sums = tops = own
            for axis, s in enumerate(seats):
                if axis != guesser:
                    sums = _sums(sums, axis, acted=s in node.acted)
                    tops = _tops(tops, axis, acted=s in node.acted)
            worth = node.end.right * tops + node.end.wrong * (sums - tops)
            total = total + _sums(worth, guesser, acted=seats[guesser] in node.acted)
        return np.asarray(total) / len(seats)

    def _follow(
        self, side: int, node: Node, link: Link, values: dict[int, Floats], mover: int | None
    ) -> Floats:
        """The value beyond ``link`` for each set of types here. ``mover``: the seat acting now,
        for which every set is wanted even if it has not acted before."""
        seats = self.game.teams[side]
        child = self.game.nodes[link.child]
        axes, index = [], []
        for s in seats:
            seat, types = link.relabel[s]
            axes.append(seats.index(seat))
            here = s in node.acted or s == mover
            index.append(_moved(types, seat in child.acted, here=here))
        return link.chance * values[link.child].transpose(axes)[np.ix_(*index)]

    def _splitting(self, side: int, i: int, faced: Floats, values: dict[int, Floats]) -> _Splitting:
        """How the player to move can best share its types among its options."""
        node = self.game.nodes[i]
        seats = self.game.teams[side]
        assert node.seat is not None
        axis = seats.index(node.seat)
        k = node.types[node.seat]
        rest = [1 << node.types[s] if s in node.acted else 1 for s in seats if s != node.seat]
        whole = (1 << k) - 1

        open_, ranked, final = [], [], []
        gains: dict[int, Floats] = {}
        ways = self._ways[side][i]
        # What each option's ends are worth to each of the mover's types, all at once.
        flat = np.zeros((len(ways), *(node.types[s] for s in seats)))
        for j, way in enumerate(ways):
            if way.ends is not None:
                flat[j] = way.ends.worth(faced)
        for a, s in enumerate(seats, 1):
            if a != axis + 1:
                flat = _sums(flat, a, acted=s in node.acted)
        each = flat if axis == 0 else np.moveaxis(flat, axis + 1, 1)
        for j, (option, way) in enumerate(zip(node.options, ways, strict=True)):
            blind = self.blind[side] and option.ranked
            if not way.links and not blind:
                # The option ends the game, so each type's worth in it is its own.
                final.append(j)
                continue
            (ranked if blind else open_).append(j)
            gain = np.zeros((1 << k, *rest))
            for link in way.links:
                beyond = self._follow(side, node, link, values, node.seat)
                gain += np.moveaxis(beyond, axis, 0)
            if way.ends is not None:
                gain += _sums(each[j], 0, acted=True)
            gains[j] = gain
        alone, which = None, np.zeros((k, *rest), dtype=np.intp)
        if final:
            can = np.array([[node.options[j].legal >> t & 1 for t in range(k)] for j in final])
            options = np.where(can.reshape(len(final), k, *[1] * len(rest)), each[final], -np.inf)
            best_of = options.argmax(axis=0)
            alone = np.take_along_axis(options, best_of[None], axis=0)[0]
            which = np.array(final)[best_of]

        first = np.full((1 << k, *rest), -np.inf)
        first[0] = 0.0
        steps = [first]
        todo = [(gains[j], node.options[j].legal) for j in open_]
        order: dict[int, Ints] = {}
        if ranked:
            legal = reduce(int.__or__, (node.options[j].legal for j in ranked))
            pairs = [(gains[j], node.options[j].legal) for j in ranked]
            gain, order = _by_rank(pairs, k, legal)
            todo.append((gain, legal))
        for gain, legal in todo:
            if len(steps) == 1:
                fits = np.array([not mask & ~legal for mask in range(1 << k)])
                steps.append(np.where(fits.reshape(-1, *[1] * len(rest)), gain, -np.inf))
                continue
            masks, part, starts = _splits(k, legal)
            split = steps[-1][masks ^ part] + gain[part]
            steps.append(np.maximum.reduceat(split, starts, axis=0))
        if alone is not None:
            best = steps[-1].copy()
            masks = np.arange(1 << k)
            for t in range(k):
                has = masks[masks >> t & 1 == 1]
                best[has] = np.maximum(best[has], best[has ^ 1 << t] + alone[t])
            steps.append(best)
        return _Splitting(steps, todo, open_, ranked, order, whole, alone, which)

    # ------------------------------------------------------------ plans

    def reach(self, side: int, faced: Floats, values: dict[int, Floats]) -> Floats:
        """The best plan behind ``values``: for each end and each of the team's types there, the
        fraction of the histories the end stands for in which the plan plays to it. At an end the
        team owns, what its guess is worth in place of 1."""
        nodes, seats = self.game.nodes, self.game.teams[side]
        out = np.zeros(self.size[side] + 1)
        todo: list[dict[tuple[int, ...], int]] = [{} for _ in nodes]
        todo[0][tuple((1 << nodes[0].types[s]) - 1 for s in seats)] = 1
        for i, node in enumerate(nodes):
            if not todo[i]:
                continue
            if node.end is not None and node.end.owner != side:  # only when the root is an end
                out[self.at[side][i]] = 1.0
                continue
            if node.end is not None:
                cell = np.zeros(self.shapes[side][i])
                own = faced[self.at[side][i]].reshape(self.shapes[side][i])
                for state, times in todo[i].items():
                    here = [
                        _bits(mask, node.types[s]) for mask, s in zip(state, seats, strict=True)
                    ]
                    cell += times * self._guesses(node.end, own, here)
                out[self.at[side][i]] = cell.reshape(-1)
                continue
            split = self._splitting(side, i, faced, values) if node.seat in seats else None
            for state, times in todo[i].items():
                taken = None
                if split is not None:
                    assert node.seat is not None
                    axis = seats.index(node.seat)
                    rest = tuple(
                        mask if s in node.acted else 0
                        for mask, s in zip(state, seats, strict=True)
                        if s != node.seat
                    )
                    taken = split.chosen(node, state[axis], rest)
                for j, way in enumerate(self._ways[side][i]):
                    masks = list(state)
                    if taken is not None:
                        assert node.seat is not None
                        masks[seats.index(node.seat)] = taken[j]
                    if not all(masks):
                        continue
                    if way.ends is not None:
                        here = [_bits(m, node.types[s]) for m, s in zip(masks, seats, strict=True)]
                        each = times * reduce(np.multiply.outer, here).reshape(-1)
                        cells = way.ends.cells
                        # Flat, because add.at misreads values it has to repeat (NumPy 2).
                        np.add.at(out, cells.reshape(-1), np.tile(each, len(cells)))
                    for link in way.links:
                        there = [0] * len(seats)
                        for mask, s in zip(masks, seats, strict=True):
                            seat, types = link.relabel[s]
                            there[seats.index(seat)] = sum(
                                1 << t for n, t in enumerate(types) if mask >> n & 1 and t >= 0
                            )
                        if all(there):
                            at = todo[link.child]
                            at[tuple(there)] = at.get(tuple(there), 0) + times
            todo[i] = {}
        out = out[:-1] / self._times[side]
        groups, sizes = self._orbits[side]
        return (np.bincount(groups, weights=out, minlength=self.size[side]) / sizes)[groups]

    def _guesses(self, end: End, own: Floats, here: list[Floats]) -> Floats:
        """What the guess is worth for each of the team's types, given the types that got here."""
        alive = reduce(np.multiply.outer, here)
        out = np.zeros(own.shape)
        for guesser in range(own.ndim):
            flat = np.moveaxis(own * alive, guesser, 0).reshape(own.shape[guesser], -1)
            worth = np.full(flat.shape, end.wrong)
            worth[np.arange(len(flat)), flat.argmax(axis=1)] = end.right
            there = np.moveaxis(alive, guesser, 0)
            out += np.moveaxis(worth.reshape(there.shape) * there, 0, guesser)
        return out / own.ndim

    # ------------------------------------------------------------ double oracle

    def payoffs(self, ours: Floats, theirs: Floats) -> Floats:
        """Team 0's payoff between each of its plans and each of team 1's."""
        return np.asarray((ours * self._weight) @ (self._pays @ theirs.T))

    def solve(self, gap: float = 1e-9, rounds: int = 10_000) -> Solution:
        """Double oracle until the bounds are within ``gap``, for at most ``rounds`` rounds."""
        start = [self.best_reply(side, np.zeros(self.size[1 - side]))[1] for side in (0, 1)]
        plans = [start[0][None], start[1][None]]
        low, high = -np.inf, np.inf
        best: list[Floats] = [np.ones(1), np.ones(1)]
        table = self.payoffs(plans[0], plans[1])
        done = 0
        while done < rounds:
            done += 1
            mix = matrix_game(table)
            up, ours = self.best_reply(0, mix[1] @ plans[1])
            down, theirs = self.best_reply(1, mix[0] @ plans[0])
            if up < high:
                high, best[1] = up, mix[1]
            if -down > low:
                low, best[0] = -down, mix[0]
            known = [
                bool((np.abs(plans[side] - new).max(axis=1, initial=0.0) < 1e-12).any())
                for side, new in ((0, ours), (1, theirs))
            ]
            if high - low <= gap or all(known):
                break  # with no new plan on either side, another round would change nothing
            table = np.vstack([table, self.payoffs(ours[None], plans[1])])
            plans[0] = np.vstack([plans[0], ours])
            table = np.hstack([table, self.payoffs(plans[0], theirs[None])])
            plans[1] = np.vstack([plans[1], theirs])
        mixes = [
            np.concatenate([p, np.zeros(len(plan) - len(p))])
            for p, plan in zip(best, plans, strict=True)
        ]
        return Solution(low, high, done, (plans[0], plans[1]), (mixes[0], mixes[1]))


def matrix_game(table: Floats) -> tuple[Floats, Floats]:
    """Best lotteries for the row player, who is paid ``table``, and the column player."""
    rows, cols = table.shape
    # Maximise v with every column paying the rows' lottery at least v. The multipliers of those
    # constraints are the columns' best lottery.
    result = linprog(
        np.append(np.zeros(rows), -1.0),
        A_ub=np.hstack([-table.T, np.ones((cols, 1))]),
        b_ub=np.zeros(cols),
        A_eq=np.append(np.ones(rows), 0.0)[None],
        b_eq=[1.0],
        bounds=[(0, None)] * rows + [(None, None)],
        method="highs-ds",
        options={"primal_feasibility_tolerance": 1e-10, "dual_feasibility_tolerance": 1e-10},
    )
    if not result.success:
        raise RuntimeError(result.message)
    x = np.clip(result.x[:-1], 0, None)
    y = np.clip(-result.ineqlin.marginals, 0, None)
    return x / x.sum(), y / y.sum()
