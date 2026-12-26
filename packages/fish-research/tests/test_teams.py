"""Two teams that agree their plans before play, solved exactly (``fish_research.teams`` and
``fish_research.minitree``; GT2; docs/miniature.md §3).

- **Known values**: matching pennies, and Kuhn poker's -1/18 to the first player.
- **Every joint plan listed**: small random games between two teams of two, and one miniature. The
  plans are listed and paid by code that shares nothing with the best reply.
- **The miniatures' trees** beside ``fish_research.mini``, on random plays from every deal.
- **By hand**: the first limits at which each miniature can be won.
- **Symmetry**: keeping every history apart, or swapping the teams, changes nothing it should not.
"""

import itertools
import math
import random
import zlib
from collections.abc import Callable
from dataclasses import replace
from fractions import Fraction
from functools import cache

import numpy as np
import pytest
from scipy.optimize import linprog

from fish_research.mini import (
    A,
    B,
    C,
    D,
    E,
    Mini,
    Place,
    Stage,
    Table,
    ask,
    asks,
    call,
    cards_of,
    choose,
    deals,
    hand,
    may_choose,
    sensible,
    start,
    team,
    winner,
)
from fish_research.minitree import Calls, polled, tree
from fish_research.size import Shape
from fish_research.teams import End, Game, Link, Node, Option, Solver, matrix_game

type Types = tuple[int, ...]


def same(n: int, k: int) -> tuple[tuple[int, tuple[int, ...]], ...]:
    """Nothing is renamed."""
    return tuple((s, tuple(range(k))) for s in range(n))


def value(game: Game) -> float:
    found = Solver(game).solve(rounds=300)
    assert found.high - found.low <= 1e-9
    return found.value


ONE = ((0, (0, 1)), (1, (0,)))


# ---------------------------------------------------------------- known values


def coin(win: float) -> Game:
    """The first player is dealt a fair coin and the second, not seeing it, names a side. The first
    is paid ``win`` if the second is right, and loses 1 if not."""
    root = Node((2, 1), frozenset(), 1, tuple(Option(1, (Link(1 + i, ONE),)) for i in (0, 1)))
    ends = [
        Node(
            (2, 1),
            frozenset({1}),
            end=End(tuple(((c, 0), (win if c == i else -1) / 2) for c in (0, 1))),
        )
        for i in (0, 1)
    ]
    return Game(((0,), (1,)), (root, *ends))


def test_matching_pennies() -> None:
    assert value(coin(1.0)) == pytest.approx(0, abs=1e-9)
    assert value(coin(3.0)) == pytest.approx(1, abs=1e-9)
    x, y = matrix_game(np.array([[1.0, -1.0], [-1.0, 1.0]]))
    assert (*x, *y) == pytest.approx([1 / 2] * 4)
    x, y = matrix_game(np.array([[3.0, -1.0], [-1.0, 1.0]]))  # worth 1/3 to the rows
    assert (*x, *y) == pytest.approx([1 / 3, 2 / 3, 1 / 3, 2 / 3])


def kuhn() -> Game:
    """Three cards, one each, one chip in from both. Bet one more, or not (Kuhn, 1950)."""
    nodes: list[Node | None] = []

    def showdown(first_wins: float | None, stake: float) -> int:
        pays = tuple(
            ((a, b), (first_wins or (1 if a > b else -1)) * stake / 6)
            for a, b in itertools.permutations(range(3), 2)
        )
        nodes.append(Node((3, 3), frozenset({0, 1}), end=End(pays)))
        return len(nodes) - 1

    def moves(seat: int, acted: set[int], *children: int) -> Node:
        options = tuple(Option(7, (Link(c, same(2, 3)),)) for c in children)
        return Node((3, 3), frozenset(acted), seat, options)

    nodes += [None, None, None, None]
    # 0: first checks or bets. 1: second after a check. 2: second after a bet. 3: first after
    # check and bet.
    nodes[0] = moves(0, set(), 1, 2)
    nodes[1] = moves(1, {0}, showdown(None, 1), 3)
    nodes[2] = moves(1, {0}, showdown(1, 1), showdown(None, 2))
    nodes[3] = moves(0, {0, 1}, showdown(-1, 1), showdown(None, 2))
    return Game(((0,), (1,)), tuple(n for n in nodes if n is not None))


def test_kuhn_poker() -> None:
    assert value(kuhn()) == pytest.approx(-1 / 18, abs=1e-9)


# ---------------------------------------------------------------- every joint plan


type Spot = tuple[int, int, int]
"""A decision in a plan: history, seat and type. At a guess the pick is the teammate's type."""
type Picks = dict[Spot, int]


def ways(game: Game, at: int = 0) -> list[tuple[float, Picks]]:
    """``ways_from`` for every deal."""
    every = itertools.product(*(range(k) for k in game.nodes[at].types))
    return [way for deal in every for way in ways_from(game, at, deal)]


def ways_from(
    game: Game, at: int, deal: Types, knows: int | None = None
) -> list[tuple[float, Picks]]:
    """Every path to an end from ``at`` with this deal, with team 0's payoff there and what the
    plans must pick for play to go that way. ``knows``: a team that has seen its teammates' cards
    by the time it makes a last guess, and so gets it right."""
    out: list[tuple[float, Picks]] = []

    def walk(i: int, types: Types, chance: float, picks: Picks) -> None:
        node = game.nodes[i]
        if node.end is not None:
            p = dict(node.end.pays).get(types, 0.0) * chance
            if node.end.owner is None:
                out.append((p, picks))
                return
            if node.end.owner == knows:
                out.append((p * node.end.right * (1 if knows == 0 else -1), picks))
                return
            side = game.teams[node.end.owner]
            for s, mate in (side, side[::-1]):
                for named in range(node.types[mate]):
                    worth = node.end.right if named == types[mate] else node.end.wrong
                    sign = 1 if node.end.owner == 0 else -1
                    out.append((p * worth * sign / 2, picks | {(i, s, types[s]): named}))
            return
        for j, option in enumerate(node.options):
            here = picks
            if node.seat is not None:
                if not option.legal >> types[node.seat] & 1:
                    continue
                here = picks | {(i, node.seat, types[node.seat]): j}
            if not option.links:
                out.append((0.0, here))
            for link in option.links:
                there = moved(link, types)
                if min(there) >= 0:
                    walk(link.child, tuple(there), chance * link.chance, here)

    walk(at, deal, 1.0, {})
    return out


def plays(game: Game, side: int, paths: list[tuple[float, Picks]]) -> np.ndarray:
    """For every joint plan of a team, whether it plays each path: 1 or 0."""
    can: dict[Spot, set[int]] = {}
    for _, picks in paths:
        for spot, pick in picks.items():
            if spot[1] in game.teams[side]:
                can.setdefault(spot, set()).add(pick)
    plans = itertools.product(*(sorted(p) for p in can.values()))
    rows = np.array(list(plans), dtype=int)  # one row, with no columns, if nothing is decided
    out = np.ones((len(rows), len(paths)))
    at = {spot: n for n, spot in enumerate(can)}
    for n, (_, picks) in enumerate(paths):
        for spot, pick in picks.items():
            if spot in at:
                out[:, n] *= rows[:, at[spot]] == pick
    return out


def random_game(rng: random.Random) -> Game:
    """Two teams of two with two types each. An action's result may depend on the deal, a type may
    be shown or an action forbidden, chance may move, and an end may be a guess."""
    nodes: list[Node | None] = [None]
    chances: dict[Types, float] = {d: rng.random() for d in itertools.product((0, 1), repeat=4)}
    own = [0, 0]

    def grow(i: int, fits: list[Types], acted: frozenset[int], depth: int) -> None:
        full = min(own) >= 3 or depth == 0
        if full or (depth < 3 and rng.random() < 0.25):
            owner = rng.choice([None, None, 0, 1]) if max(own) < 4 else None
            if owner is None:
                pays = tuple((d, chances[d] * rng.uniform(-1, 1)) for d in fits)
                nodes[i] = Node((2,) * 4, acted, end=End(pays))
                return
            own[owner] += 2
            pays = tuple((d, chances[d]) for d in fits)
            worth = rng.uniform(0, 1), rng.uniform(-1, 0)
            nodes[i] = Node((2,) * 4, acted, None, (), End(pays, (), owner, *worth))
            return
        seat = rng.choice([s for s in range(4) if own[s // 2] < 3])
        mover = None if rng.random() < 0.15 else seat
        if mover is not None:
            own[mover // 2] += 1
        options = []
        for j in range(2):
            legal = 3 if j == 0 or rng.random() < 0.8 else rng.choice([1, 2])
            can = [d for d in fits if mover is None or legal >> d[mover] & 1]
            by = rng.randrange(4)
            parts = (
                [can] if rng.random() < 0.6 else [[d for d in can if d[by] == x] for x in (0, 1)]
            )
            links = []
            for part in parts:
                if part:
                    nodes.append(None)
                    chance = 1.0 if mover is not None else (0.3, 0.7)[j]
                    links.append((Link(len(nodes) - 1, same(4, 2), chance), part))
            options.append((legal, links))
        nodes[i] = Node(
            (2,) * 4,
            acted,
            mover,
            tuple(Option(m, tuple(x for x, _ in links)) for m, links in options),
        )
        after = acted if mover is None else acted | {mover}
        for _, links in options:
            for link, part in links:
                grow(link.child, part, after, depth - 1)

    grow(0, list(chances), frozenset(), 4)
    return Game(((0, 1), (2, 3)), tuple(n for n in nodes if n is not None))


@pytest.mark.parametrize("seed", range(60))
def test_random_games_against_every_joint_plan(seed: int) -> None:
    game = random_game(random.Random(seed))
    paths = ways(game)
    pays = np.array([p for p, _ in paths])
    table = (plays(game, 0, paths) * pays) @ plays(game, 1, paths).T
    x, y = matrix_game(table)
    listed = (x @ table).min()
    assert listed == pytest.approx((table @ y).max(), abs=1e-9)
    assert value(game) == pytest.approx(listed, abs=1e-8)


@pytest.mark.parametrize("before", [(0, 0), (1, 0), (0, 1)])
@pytest.mark.parametrize("fold", [True, False])
def test_a_miniature_against_every_joint_plan(before: tuple[int, int], *, fold: bool) -> None:
    """B with one ask. Team 0's 256 plans are its first player's. What team 1 does after one first
    action has nothing to do with what it does after another, so its plans are listed for each."""
    m = Mini(B, 1, before=before)
    full = tree(m, fold=False)
    root = full.nodes[0]
    ours = [[j for j, o in enumerate(root.options) if o.legal >> t & 1] for t in range(4)]
    plans = list(itertools.product(*ours))
    assert len(plans) == 256
    # Variables: the lottery over those plans, then team 0's payoff after each first action.
    links = [(j, link) for j, option in enumerate(root.options) for link in option.links]
    rows = []
    for n, (j, link) in enumerate(links):
        paths: list[tuple[float, Picks]] = []
        dealt: list[int] = []  # the first player's type on each path, in the root's names
        for deal in itertools.product(*(range(k) for k in full.nodes[link.child].types)):
            new = ways_from(full, link.child, deal, knows=0)  # a call shows every other card
            paths += new
            dealt += [link.relabel[0][1].index(deal[0])] * len(new)
        assert not any(spot[1] in full.teams[0] for _, picks in paths for spot in picks)
        pays = np.array([p for p, _ in paths])
        played = np.array([[plan[t] == j for t in dealt] for plan in plans], dtype=float)
        for reply in plays(full, 1, paths):
            row = np.zeros(len(plans) + len(links))
            row[: len(plans)] = -(played * pays) @ reply
            row[len(plans) + n] = 1
            rows.append(row)
    size = len(plans) + len(links)
    result = linprog(
        [0.0] * len(plans) + [-1.0] * len(links),
        A_ub=np.array(rows),
        b_ub=np.zeros(len(rows)),
        A_eq=np.array([[1.0] * len(plans) + [0.0] * len(links)]),
        b_eq=[1.0],
        bounds=[(0, None)] * len(plans) + [(None, None)] * (size - len(plans)),
    )
    assert value(tree(m, fold=fold)) == pytest.approx(-result.fun, abs=1e-8)


# ---------------------------------------------------------------- the miniatures' trees


def weight(label: tuple[object, ...], *, fold: bool) -> int:
    """How often a careless player takes an action. Folded trees rename cards and seats, so there
    every action has to count the same."""
    return 1 if fold else zlib.crc32(repr(label).encode()) % 7 + 1


def careless_in_tree(game: Game, *, fold: bool) -> Callable[[Types], float]:
    """Team 0's payoff on each deal when everyone plays by ``weight``, and a last guess is right
    half the time."""

    @cache
    def worth(i: int, types: Types) -> float:
        node = game.nodes[i]
        if node.end is not None:
            p = dict(node.end.pays)[types]
            if node.end.owner is None:
                return p
            return p * (node.end.right + node.end.wrong) / 2 * (1 if node.end.owner == 0 else -1)
        total = parts = 0.0
        for option in node.options:
            if node.seat is not None and not option.legal >> types[node.seat] & 1:
                continue
            w = weight(option.label, fold=fold)
            parts += w
            for link in option.links:
                there = moved(link, types)
                if min(there) >= 0 and possible(link.child, tuple(there)):
                    total += w * link.chance * worth(link.child, tuple(there))
        return total / parts

    @cache
    def possible(i: int, types: Types) -> bool:
        """Whether the deal fits the history: cards are not in two hands, and it was not shown."""
        node = game.nodes[i]
        if node.end is not None:
            return types in dict(node.end.pays)
        return any(
            possible(link.child, tuple(there))
            for option in node.options
            for link in option.links
            if min(there := moved(link, types)) >= 0
        )

    return lambda types: worth(0, types)


def moved(link: Link, types: Types) -> list[int]:
    there = [0] * len(types)
    for s, t in enumerate(types):
        seat, new = link.relabel[s]
        there[seat] = new[t]
    return there


def careless_in_engine(m: Mini, calls: Calls, place: Place, *, fold: bool) -> float:
    """The same, played in ``fish_research.mini``."""
    g = m.shape

    def pay(t: Table) -> float:
        won = winner(m, t)
        return 0.0 if won is None else 1.0 if won == 0 else -1.0

    def calling(t: Table, seat: int) -> list[tuple[tuple[object, ...], float]]:
        mine = [s for s in range(g.seats) if team(g, s) == team(g, seat)]
        out: list[tuple[tuple[object, ...], float]] = []
        for set_id, side in enumerate(t.scored):
            if side is None:
                can = sensible(m, t.place, seat, set_id)
                if calls is Calls.ALL:
                    can = tuple(itertools.product(mine, repeat=g.set_size))
                for named in can:
                    after = play(call(m, t, seat, set_id, named), 0, seat)
                    out.append((("call", seat, set_id, named), after))
        return out

    def mean(options: list[tuple[tuple[object, ...], float]]) -> float:
        weights = [weight(label, fold=fold) for label, _ in options]
        return sum(w * x for w, (_, x) in zip(weights, options, strict=True)) / sum(weights)

    def play(t: Table, passes: int, caller: int | None = None) -> float:
        if t.stage is Stage.OVER:
            return pay(t)
        if t.stage is Stage.RUNOUT:
            assert t.side is not None
            side = [s for s in range(g.seats) if team(g, s) == t.side]
            last = t.scored.index(None)
            right = [t.place[c] or 0 for c in cards_of(g, last)]
            other = side[-1] if right[0] == side[0] else side[0]  # itself, if it has no teammate
            ways = (right, [other, *right[1:]])
            return sum(pay(call(m, t, side[0], last, named)) for named in ways) / 2
        if t.stage is Stage.CHOICE:
            assert caller is not None
            return mean([(("turn", s), play(choose(m, t, s), 0)) for s in may_choose(m, t)])
        assert t.turn is not None
        if m.anyone and calls is not Calls.NONE and passes < g.seats:
            seat = polled(m, t.turn)[passes]
            return mean([(("pass",), play(t, passes + 1)), *calling(t, seat)])
        options: list[tuple[tuple[object, ...], float]] = [
            (("ask", *a), play(ask(m, t, *a)[0], 0)) for a in asks(m, t)
        ]
        if calls is not Calls.NONE:
            options += calling(t, t.turn)
        return mean(options)

    return play(start(m, place, 0), 0)


@pytest.mark.parametrize(
    ("m", "calls"),
    [
        (Mini(A, 5), Calls.NONE),
        (Mini(A, 3), Calls.SENSIBLE),
        (Mini(A, 2, anyone=True), Calls.SENSIBLE),
        (Mini(B, 5), Calls.SENSIBLE),
        (Mini(B, 2), Calls.ALL),
        (Mini(B, 2, anyone=True), Calls.SENSIBLE),
        (Mini(B, 2, before=(1, 0)), Calls.SENSIBLE),
        (Mini(D, 4, before=(4, 4)), Calls.NONE),
        (Mini(E, 3), Calls.SENSIBLE),
        (Mini(E, 2, anyone=True, before=(1, 1)), Calls.SENSIBLE),
    ],
)
@pytest.mark.parametrize("fold", [True, False])
def test_the_tree_beside_the_engine(m: Mini, calls: Calls, *, fold: bool) -> None:
    """The same careless play is worth the same on each deal in the tree and in the engine."""
    if m.shape in (D, E) and not fold:
        pytest.skip("too large to keep every history apart")
    g = m.shape
    every = list(deals(g))
    hands = [sorted({hand(p, s) for p in every}) for s in range(g.seats)]
    in_tree = careless_in_tree(tree(m, calls, fold=fold), fold=fold)
    for place in random.Random(1).sample(every, min(len(every), 3 if g.team == 3 else 12)):
        types = tuple(hands[s].index(hand(place, s)) for s in range(g.seats))
        expected = careless_in_engine(m, calls, place, fold=fold)
        assert in_tree(types) * len(every) == pytest.approx(expected, abs=1e-12)


def test_who_makes_the_choice() -> None:
    """The caller if its team scored, otherwise the scoring team's first seat."""
    game = tree(Mini(B, 3), fold=False)
    seen = set()
    for option in (option for node in game.nodes for option in node.options):
        for link in option.links:
            node = game.nodes[link.child]
            if node.options and node.options[0].label[:1] == ("turn",):
                seen.add((option.label[1], node.seat))
    # Right calls first, by (caller, chooser), then wrong ones.
    assert seen == {(0, 0), (2, 2), (3, 3)} | {(0, 2), (2, 0), (3, 0)}


def test_the_order_of_a_window() -> None:
    m = Mini(D, 4, before=(4, 4))
    assert polled(m, 1) == (1, 3, 2, 4, 0, 5)
    assert polled(m, 5) == (5, 0, 3, 1, 4, 2)


# ---------------------------------------------------------------- by hand


def test_the_first_limit_at_which_a_can_be_won() -> None:
    """With three asks, the third ends the game, so the first player must hit twice: 1/3 for one of
    three cards from one opponent, then 1/2 for one of the two still unseen from the other. After a
    miss the other team has too few asks left."""
    assert value(tree(Mini(A, 2), Calls.NONE)) == 0
    assert value(tree(Mini(A, 3), Calls.NONE)) == pytest.approx(1 / 3 * 1 / 2, abs=1e-9)


def test_the_first_limit_at_which_the_last_set_can_be_won() -> None:
    """Miniature D needs three hits in three asks: 1/5, 1/4 and 1/3. Then the guess: the two
    teammates know everything, and the player who took the cards has two hands to choose between."""
    guess = Fraction(1, 3) * (2 * 1 + 0)
    expected = Fraction(1, 5) * Fraction(1, 4) * Fraction(1, 3) * guess
    assert expected == Fraction(1, 90)
    assert value(tree(Mini(D, 3, before=(4, 4)), Calls.NONE)) == 0
    found = value(tree(Mini(D, 4, before=(4, 4)), Calls.NONE))
    assert found == pytest.approx(float(expected), abs=1e-9)


def test_two_sets_of_two_with_three_asks() -> None:
    """The first player asks for its set's other card and hits with probability 1/3. It calls,
    gives its teammate the turn, and that player hits for certain: a win. The other team has the
    same chance only one ask later, and the third ask ends the game."""
    assert value(tree(Mini(B, 3))) == pytest.approx(1 / 3, abs=1e-9)


# ---------------------------------------------------------------- symmetry


@pytest.mark.parametrize(
    ("m", "calls"),
    [
        (Mini(A, 4), Calls.NONE),
        (Mini(A, 2, anyone=True), Calls.SENSIBLE),
        (Mini(B, 3), Calls.SENSIBLE),
        (Mini(B, 2), Calls.ALL),
    ],
)
def test_keeping_every_history_apart_gives_the_same_value(m: Mini, calls: Calls) -> None:
    folded = value(tree(m, calls))
    apart = Solver(tree(m, calls, fold=False)).solve(rounds=60)
    assert apart.low - 1e-9 <= folded <= apart.high + 1e-9
    assert apart.high - apart.low < 1e-9


@pytest.mark.parametrize(
    ("m", "calls"),
    [
        (Mini(A, 6), Calls.NONE),
        (Mini(A, 3), Calls.SENSIBLE),
        (Mini(B, 2), Calls.ALL),
        (Mini(D, 5, before=(4, 4)), Calls.NONE),
    ],
)
def test_what_a_renaming_says_changes_nothing_does_not(m: Mini, calls: Calls) -> None:
    """At every end, each renaming listed keeps the deals, their payoffs and who has moved. A best
    reply treats what it swaps alike."""
    game = tree(m, calls)
    solver = Solver(game)
    plans = [solver.best_reply(side, np.zeros(solver.size[1 - side]))[1] for side in (0, 1)]
    plans[0] = solver.best_reply(0, plans[1])[1]
    plans[1] = solver.best_reply(1, plans[0])[1]
    renamed = 0
    for i, node in enumerate(game.nodes):
        if node.end is None:
            continue
        pays = dict(node.end.pays)
        for relabel in node.end.same:
            renamed += 1
            assert {relabel[s][0] for s in node.acted} == node.acted
            for types, p in pays.items():
                there = moved(Link(i, relabel), types)
                assert pays[tuple(there)] == p
                for side, seats in enumerate(game.teams):
                    shape = [node.types[s] for s in seats]
                    cells = plans[side][solver.at[side][i]].reshape(shape)
                    here = cells[tuple(types[s] for s in seats)]
                    assert here == pytest.approx(cells[tuple(there[s] for s in seats)])
    assert renamed or m.shape is A


def test_calls_before_the_run_out_of_one_set_change_nothing() -> None:
    """They are sure to be wrong, whoever makes them, so ``Calls.NONE`` may leave them out."""
    for anyone in (False, True):
        m = Mini(A, 3, anyone=anyone)
        assert value(tree(m)) == pytest.approx(value(tree(m, Calls.NONE)), abs=1e-9)
    with pytest.raises(ValueError, match="only with one set"):
        tree(Mini(B, 3), Calls.NONE)


def test_hopeless_calls_change_nothing() -> None:
    """A call that disagrees with the caller's own hand is sure to be wrong."""
    for limit in (3, 5):
        m = Mini(B, limit)
        assert value(tree(m, Calls.ALL)) == pytest.approx(value(tree(m)), abs=1e-9)


def swapped(game: Game) -> Game:
    """The same game with the teams' names exchanged."""
    nodes = []
    for node in game.nodes:
        end = node.end
        if end is not None and end.owner is None:
            end = replace(end, pays=tuple((d, -p) for d, p in end.pays))
        elif end is not None and end.owner is not None:
            end = replace(end, owner=1 - end.owner)
        nodes.append(replace(node, end=end))
    return Game((game.teams[1], game.teams[0]), tuple(nodes))


def test_swapping_the_teams_gives_the_negative() -> None:
    games = [random_game(random.Random(seed)) for seed in range(20)]
    games += [tree(Mini(A, 5), Calls.NONE), tree(Mini(B, 3)), tree(Mini(B, 2, before=(1, 0)))]
    for game in games:
        assert value(swapped(game)) == pytest.approx(-value(game), abs=1e-8)


# ---------------------------------------------------------------- what a solution says


def test_the_lotteries_earn_what_they_claim() -> None:
    solver = Solver(tree(Mini(A, 5), Calls.NONE))
    found = solver.solve()
    ours, theirs = (x @ plan for x, plan in zip(found.lotteries, found.plans, strict=True))
    assert solver.payoffs(ours[None], theirs[None])[0, 0] == pytest.approx(1 / 6, abs=1e-9)
    assert solver.best_reply(0, theirs)[0] == pytest.approx(1 / 6, abs=1e-9)
    assert solver.best_reply(1, ours)[0] == pytest.approx(-1 / 6, abs=1e-9)


def test_it_stops_when_there_is_nothing_to_add() -> None:
    found = Solver(kuhn()).solve(gap=-1)  # a gap that cannot be met
    assert found.rounds < 50
    assert found.value == pytest.approx(-1 / 18, abs=1e-12)


def test_stopping_early_leaves_a_gap_around_the_value() -> None:
    found = Solver(tree(Mini(A, 3))).solve(rounds=3)
    assert found.rounds == 3
    assert found.low - 1e-9 <= 1 / 6 < found.high - 0.01


def test_too_many_hands() -> None:
    """Miniature C: a player can be dealt 28 hands, and a best reply tabulates every set of them."""
    assert math.comb(8, 2) == 28
    with pytest.raises(ValueError, match="too many types"):
        Solver(tree(Mini(C, 2)))


def test_a_run_out_with_two_sets_left_is_refused() -> None:
    """Two players with two cards each: two hits leave one of them with both sets."""
    with pytest.raises(NotImplementedError, match="more than one set"):
        tree(Mini(Shape(1, 2, 2, 2), 4))
