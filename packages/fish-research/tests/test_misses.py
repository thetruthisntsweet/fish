"""What best play needs in the miniatures (``fish_research.misses``; GT2; docs/miniature.md §5, §6).

- **Certain misses** found by hand in A, B and D: which asks are ones, and which do not count.
- **Paying for them** beside a count of the best lotteries' own, and in a game where they win.
- **Blind play** against every order of the asks listed, in random games and by hand in D.
- **Leakage** for policies whose score is worked out by hand.
"""

import itertools
import math
import random

import numpy as np
import pytest

from fish_research.mini import A, B, D, E, Mini
from fish_research.minitree import Calls, Misses, rename_event, tree
from fish_research.misses import calls_for, leakage, loss, often, play, worth
from fish_research.teams import End, Game, Link, Node, Option, Solver

FREE, BANNED, MUTED = Misses.FREE, Misses.BANNED, Misses.MUTED
LAST = Mini(D, 4, before=(4, 4))


def after(game: Game, *labels: tuple[object, ...]) -> Node:
    """The node after these asks all miss, in a game that keeps every history apart."""
    node = game.nodes[0]
    for label in labels:
        option = next(o for o in node.options if o.label == label)
        nodes = [game.nodes[link.child] for link in option.links]
        (node,) = [n for n in nodes if n.end is None and n.seat == label[1]]
    return node


def asks_of(node: Node, hand: int) -> set[tuple[object, ...]]:
    return {o.label[1:] for o in node.options if o.ranked and o.legal >> hand & 1}


# ---------------------------------------------------------------- which asks are certain misses


def test_certain_misses_by_hand() -> None:
    """In A, seat 0 asks seat 2 for card 1 and misses. Seat 2 has card 2, 3 or 0, and so on. To
    seat 2, seat 0 lacks card 1, or it could not have asked for it."""
    m = Mini(A, 4)
    first = ("ask", 2, 1)
    free = after(tree(m, Calls.NONE, fold=False), first)
    banned = after(tree(m, Calls.NONE, (FREE, BANNED), fold=False), first)
    # Types are the cards left: seat 2 has 0, 2 or 3.
    assert free.types[2] == 3
    everyone = {(s, c) for s in (0, 1) for c in range(4)}
    for hand, card in enumerate((0, 2, 3)):
        can = {(s, c) for s, c in everyone if c != card}
        assert asks_of(free, hand) == can
        assert asks_of(banned, hand) == can - {(0, 1)}
    # The rule is team 1's. Team 0 may still make its own.
    other = after(tree(m, Calls.NONE, (BANNED, FREE), fold=False), first)
    assert [asks_of(other, h) for h in range(3)] == [asks_of(free, h) for h in range(3)]


def test_a_muted_miss_shows_only_who_was_asked() -> None:
    m = Mini(A, 4)
    node = after(tree(m, Calls.NONE, (FREE, MUTED), fold=False), ("ask", 2, 1))
    for hand, card in enumerate((0, 2, 3)):
        open_ = {(s, c) for s in (0, 1) for c in range(4) if c != card} - {(0, 1)}
        assert asks_of(node, hand) == open_ | {(0, -1)}
    (muted,) = [o for o in node.options if o.label[1:] == (0, -1)]
    assert len(muted.links) == 1  # it can only miss


def test_renaming_a_muted_miss() -> None:
    names = (1, 0, 3, 2), (0, 1, 3, 2)
    assert rename_event(Mini(A, 4), ("ask", 2, -1, False), names) == ("ask", 3, -1, False)
    assert rename_event(Mini(A, 4), ("ask", 2, 1, False), names) == ("ask", 3, 0, False)


def test_a_miss_with_no_other_ask_open_is_not_one() -> None:
    """In B a player can only ask for its card's partner. Once seat 2 has shown it lacks it, and
    seat 3 as well, no ask is left that might hit, so asking again is allowed and pays nothing."""
    m = Mini(B, 4)
    game = tree(m, misses=(BANNED, BANNED), prize=(1.0, -1.0), fold=False)
    seen = 0
    for node in game.nodes:
        if node.seat is None or not any(o.ranked for o in node.options):
            continue
        # The ban never leaves a player with a card to ask for and no ask.
        everyone = 0
        for option in node.options:
            everyone |= option.legal
        assert everyone == (1 << node.types[node.seat]) - 1
        seen += 1
    assert seen
    # Seat 0 holds card 0 and seat 2 card 2. Seat 1 has neither 2 nor 3, so it holds 1, and card 0
    # is with its teammate. Both its asks are sure to miss, and both stay open.
    known = after(game, ("ask", 2, 1), ("ask", 1, 3))
    assert asks_of(known, 0) == {(2, 0), (3, 0)}
    assert worth(m, (BANNED, BANNED), prize=(1.0, -1.0)) == pytest.approx(worth(m), abs=1e-9)


# ---------------------------------------------------------------- how often


def test_a_large_prize_is_worth_chasing() -> None:
    """In A with two asks nobody can win. Seat 0's ask can never be a certain miss, and the second
    player can make one whenever it was not hit, 2/3 of the time: after a hit the turn stays."""
    m = Mini(A, 2)
    assert worth(m, prize=(5.0, 0.0)) == pytest.approx(0, abs=1e-9)
    assert worth(m, prize=(0.0, -5.0)) == pytest.approx(-5 * 2 / 3, abs=1e-9)
    few, many = often(m, 1, 0.0)
    assert (few, many) == (pytest.approx(0, abs=1e-5), pytest.approx(2 / 3, abs=1e-5))


@pytest.mark.parametrize("side", [0, 1])
def test_the_slope_is_the_same_for_a_smaller_prize(side: int) -> None:
    for m in (Mini(A, 5), Mini(B, 3)):
        value = worth(m)
        for x, y in zip(often(m, side, value), often(m, side, value, 5e-5), strict=True):
            assert x == pytest.approx(y, abs=1e-4)


def test_a_ban_that_costs_nothing_leaves_a_best_lottery_without_any() -> None:
    m = Mini(A, 5)
    value = worth(m)
    for side, rule in ((0, (BANNED, FREE)), (1, (FREE, BANNED))):
        assert loss(value, worth(m, rule), side) == pytest.approx(0, abs=1e-9)
        assert often(m, side, value)[0] == pytest.approx(0, abs=1e-4)


# ---------------------------------------------------------------- blind play


def ordered(rng: random.Random) -> tuple[Game, dict[str, object]]:
    """Seat 0 picks one of three asks, each legal for some of its three hands. Seat 1, its
    teammate, sees it and picks one of two ways to go on, and seat 2 has no choice."""
    legal = [rng.choice([1, 2, 3, 4, 5, 6, 7]) for _ in range(2)]
    legal.append(7)
    pays = {
        (j, k, a, b): rng.uniform(-1, 1)
        for j, k, a, b in itertools.product(range(3), range(2), range(3), range(2))
    }
    same = ((0, (0, 1, 2)), (1, (0, 1)), (2, (0,)))
    options = tuple(Option(mask, (Link(1 + j, same),), ranked=True) for j, mask in enumerate(legal))
    nodes = [Node((3, 2, 1), frozenset(), 0, options)]
    for j in range(3):
        links = tuple(Option(3, (Link(4 + 2 * j + k, same),)) for k in range(2))
        nodes.append(Node((3, 2, 1), frozenset({0}), 1, links))
    for j, k in itertools.product(range(3), range(2)):
        rows = tuple(
            ((a, b, 0), pays[j, k, a, b] / 6)
            for a, b in itertools.product(range(3), range(2))
            if legal[j] >> a & 1
        )
        nodes.append(Node((3, 2, 1), frozenset({0, 1}), end=End(rows)))
    return Game(((0, 1), (2,)), tuple(nodes)), {"legal": legal, "pays": pays}


@pytest.mark.parametrize("seed", range(40))
def test_blind_play_against_every_order(seed: int) -> None:
    game, made = ordered(random.Random(seed))
    legal, pays = made["legal"], made["pays"]
    assert isinstance(legal, list)
    assert isinstance(pays, dict)

    def earns(ask_of: tuple[int, ...]) -> float:
        """The best the teammate can do, knowing which hands make which ask."""
        total = 0.0
        for j, b in itertools.product(range(3), range(2)):
            who = [a for a in range(3) if ask_of[a] == j]
            total += max(sum(pays[j, k, a, b] for a in who) for k in range(2)) / 6
        return total

    orders = [
        tuple(next(j for j in order if legal[j] >> a & 1) for a in range(3))
        for order in itertools.permutations(range(3))
    ]
    every = [
        p
        for p in itertools.product(range(3), repeat=3)
        if all(legal[j] >> a & 1 for a, j in enumerate(p))
    ]
    blind = Solver(game, (True, False)).solve().value
    assert blind == pytest.approx(max(map(earns, orders)), abs=1e-9)
    assert Solver(game).solve().value == pytest.approx(max(map(earns, every)), abs=1e-9)


def test_the_last_set_needs_a_message() -> None:
    """Miniature D with four asks, by hand. Three hits (1/60) put every card in one team's hands.
    Then one of the three, drawn by lot, names where the last three cards are. The asker's own card
    was never asked for, so a teammate who holds one of the three cannot tell the asker's from the
    other teammate's, unless the asker's choice of asks says so.

    With that agreed, both teammates know, and the asker guesses between two: 1/60 x 2/3 = 1/90."""
    assert worth(LAST) == pytest.approx(1 / 60 * 2 / 3, abs=1e-9)
    assert worth(LAST, blind=(True, False)) == pytest.approx(1 / 180, abs=1e-9)
    assert worth(LAST, blind=(False, True)) == pytest.approx(1 / 90, abs=1e-9)
    # And no certain miss is needed for it.
    assert worth(LAST, (BANNED, BANNED)) == pytest.approx(1 / 90, abs=1e-9)


# ---------------------------------------------------------------- leakage


def followed(game: Game, solver: Solver, side: int, plan: dict[int, dict[int, int]]) -> np.ndarray:
    """The reach of a plan: at each node, what each hand does. Elsewhere the first legal option."""
    out = np.zeros(solver.size[side])
    seats = game.teams[side]
    deals = list(itertools.product(*(range(game.nodes[0].types[s]) for s in seats)))
    for own in deals:
        todo = [(0, dict(zip(seats, own, strict=True)))]
        while todo:
            i, types = todo.pop()
            node = game.nodes[i]
            if node.end is not None:
                full = [types.get(s, 0) for s in range(len(node.types))]
                out[solver.cell(side, i, full)] = 1
                continue
            options = node.options
            if node.seat in seats:
                t = types[node.seat]
                first = next(j for j, o in enumerate(options) if o.legal >> t & 1)
                options = (options[plan.get(i, {}).get(t, first)],)
            for option in options:
                for link in option.links:
                    there = {link.relabel[s][0]: link.relabel[s][1][types[s]] for s in seats}
                    if min(there.values()) >= 0:
                        todo.append((link.child, there))
    return out


def test_leakage_by_hand() -> None:
    """The first ask of A, which ends the game. Four cards, and any ask but for one's own is legal,
    so three hands are at each card."""
    m = Mini(A, 1)
    game = tree(m, Calls.NONE, record=True, fold=False)
    solver = Solver(game)
    label = {o.label[1:]: j for j, o in enumerate(game.nodes[0].options)}
    theirs = np.ones(solver.size[1])

    def score(asks: dict[int, tuple[int, int]]) -> tuple[float, float, float]:
        plan = {0: {hand: label[a] for hand, a in asks.items()}}
        found = leakage(solver, (followed(game, solver, 0, plan), theirs), 0)
        return found.asks, found.score, found.mutual

    # Always the next card up: the ask names the hand. Of the 3 hands that could have made it, 1
    # does, so the score is log2 3. Before any ask there were 4, so the information is 2 bits.
    each = score({hand: (2, (hand + 1) % 4) for hand in range(4)})
    assert each == pytest.approx((1, math.log2(3), 2))
    # Always card 0, or 1 when holding 0. Card 0 says nothing beyond its being legal, and card 1
    # names the hand: 1/4 x log2 3. The information is that of a 1 in 4 event.
    lazy = score({0: (2, 1), 1: (2, 0), 2: (2, 0), 3: (2, 0)})
    entropy = 1 / 4 * 2 + 3 / 4 * math.log2(4 / 3)
    assert lazy == pytest.approx((1, math.log2(3) / 4, entropy))
    # Half the time to seat 2 and half to seat 3, whatever it holds: only the card says anything.
    plans = [
        followed(game, solver, 0, {0: {h: label[s, (h + 1) % 4] for h in range(4)}}) for s in (2, 3)
    ]
    both = leakage(solver, ((plans[0] + plans[1]) / 2, theirs), 0)
    assert (both.score, both.mutual) == pytest.approx((math.log2(3), 2))


def test_leakage_counts_what_the_other_team_lets_happen() -> None:
    """The same asks, with everything team 1 does cut to a quarter."""
    solver = Solver(tree(Mini(A, 1), Calls.NONE, record=True, fold=False))
    ours, theirs = np.ones(solver.size[0]), np.ones(solver.size[1])
    whole, part = (leakage(solver, (ours, theirs * x), 0) for x in (1, 1 / 4))
    assert part.asks == pytest.approx(whole.asks / 4)
    assert part.mutual == pytest.approx(whole.mutual)


def test_leakage_after_a_hit_by_hand() -> None:
    """Two asks in A. First, hand 0 asks seat 2 for card 1, and hands 1 to 3 ask it for card 0.

    After card 1 is hit, only hand 0 can have asked, though 2 and 3 fit. It asks seat 3 for card 2,
    which hand 3 could have asked for too: never having got here, it counts as choosing at random
    between its two asks. So the score is log2 of 1 / (3/4). After card 0 is hit, hand 1 asks for
    card 2, and hand 3, which could have, asks for card 1 with hand 2: 1 bit, and nothing."""
    game = tree(Mini(A, 2), Calls.NONE, record=True, fold=False)
    solver = Solver(game)

    def choice(i: int, *label: object) -> int:
        return next(j for j, o in enumerate(game.nodes[i].options) if o.label == ("ask", *label))

    def hit(i: int, *label: object) -> int:
        links = game.nodes[i].options[choice(i, *label)].links
        return next(x.child for x in links if game.nodes[x.child].seat == 0)

    one, nought = hit(0, 2, 1), hit(0, 2, 0)
    plan = {
        0: {0: choice(0, 2, 1), **dict.fromkeys((1, 2, 3), choice(0, 2, 0))},
        one: {0: choice(one, 3, 2)},
        nought: {0: choice(nought, 3, 2), **dict.fromkeys((1, 2), choice(nought, 3, 1))},
    }
    ours = followed(game, solver, 0, plan)
    found = leakage(solver, (ours, np.ones(solver.size[1])), 0)
    total = math.log2(3) / 4 + (math.log2(4 / 3) + 1) / 12
    assert found.asks == pytest.approx(4 / 3)
    assert found.score * found.asks == pytest.approx(total)


def test_a_blind_team_shows_only_what_legality_does() -> None:
    """Its cards and seats are interchangeable, so averaged over them it asks at random among the
    asks open to it at the first ask, and RQ2's score is 0."""
    for m in (Mini(A, 3), LAST):
        solver, reaches = play(m, blind=(True, True))
        for side in (0, 1):
            assert leakage(solver, reaches, side).score == pytest.approx(0, abs=1e-6)


def test_asking_at_random_scores_nothing() -> None:
    """Every legal ask alike, with one history of each kind kept or all of them."""
    for fold in (True, False):
        solver = Solver(tree(Mini(A, 3), Calls.NONE, record=True, fold=fold))
        reaches = (np.ones(solver.size[0]), np.ones(solver.size[1]))
        for side in (0, 1):
            assert leakage(solver, reaches, side).score == pytest.approx(0, abs=1e-12)


def test_recording_changes_nothing() -> None:
    for m in (Mini(A, 4), Mini(B, 3), Mini(E, 2)):
        recorded = Solver(tree(m, calls_for(m), record=True)).solve()
        assert recorded.value == pytest.approx(worth(m), abs=1e-9)
