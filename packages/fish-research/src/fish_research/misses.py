"""Does best play in a miniature need certain misses, and what does it give away? (GT2 subtask 3;
docs/miniature.md §5 and §6.)

The best lotteries are usually not unique, so most questions are put to the **value** of a changed
game, which does not depend on the solution found:

- **Needed?** Forbid one team certain misses (``Misses.BANNED``). What its value loses is what they
  are worth to it.
- **For what they say?** Allow them but hide the card asked for (``Misses.MUTED``).
- **How often?** Pay team 0 a prize e for each certain miss its opponents or its own team make. For
  small e the value moves by e times the number made in a game, at the best lotteries most or least
  inclined to them (Mills, 1956: the derivative of a game's value is the value of the change, played
  between best lotteries). ``often`` reads the number off that slope.
- **Must it look at its hand to choose an ask?** Solve with one team blind (``Solver``).

``leakage`` is RQ2's score (docs/leakage.md §1) on one pair of lotteries, with the policy known
exactly.
"""

from collections import defaultdict
from dataclasses import dataclass
from math import log2

from fish_research.mini import Mini
from fish_research.minitree import Calls, Misses, tree
from fish_research.teams import Floats, Solver

TINY = 1e-4
"""The prize for a certain miss. The value moves in a straight line for small enough prizes."""


def calls_for(m: Mini) -> Calls:
    """With one set, a call before the run-out always loses, so there is no need for any."""
    return Calls.SENSIBLE if m.shape.sets > 1 else Calls.NONE


def worth(
    m: Mini,
    misses: tuple[Misses, Misses] = (Misses.FREE, Misses.FREE),
    *,
    prize: tuple[float, float] = (0.0, 0.0),
    blind: tuple[bool, bool] = (False, False),
) -> float:
    """The value to team 0, proved to within 1e-10."""
    found = Solver(tree(m, calls_for(m), misses, prize=prize), blind).solve(gap=1e-10)
    if found.high - found.low > 1e-10:
        raise RuntimeError("the bounds did not meet")
    return found.value


def one_side[T](side: int, changed: T, usual: T) -> tuple[T, T]:
    return (changed, usual) if side == 0 else (usual, changed)


def loss(value: float, changed: float, side: int) -> float:
    """What a change to ``side``'s game costs that side."""
    return value - changed if side == 0 else changed - value


def often(m: Mini, side: int, value: float, tiny: float = TINY) -> tuple[float, float]:
    """The fewest and the most certain misses a game that ``side`` can expect to make while playing
    a best lottery, where the other team, playing one too, works against that.

    So the fewest is what it can hold itself to whichever best lottery it meets, and the most is
    what it can be sure of."""
    # The prize goes to team 0, so it is a gift to team 1 when it is negative.
    sign = 1 if side == 0 else -1
    gift = worth(m, prize=one_side(side, sign * tiny, 0.0))
    cost = worth(m, prize=one_side(side, -sign * tiny, 0.0))
    return loss(value, cost, side) / tiny, -loss(value, gift, side) / tiny


@dataclass(frozen=True, slots=True)
class Leakage:
    """``asks``: how many a team makes in a game. ``score``: the mean over them of RQ2's score, in
    bits. ``mutual``: the mean of the mutual information between the hand and the ask, given what
    is public. Both are 0 if it makes none."""

    asks: float
    score: float
    mutual: float


def leakage(solver: Solver, reaches: tuple[Floats, Floats], side: int) -> Leakage:
    """What ``side``'s asks give away when the teams play ``reaches``, in a game built with
    ``record``.

    At each history the rules-only distribution of the asker's hand weighs every deal that fits
    alike. A hand with which this lottery never gets there has no policy; it counts as asking at
    random among its legal asks."""
    game = solver.game
    asks = score = mutual = 0.0
    for i, node in enumerate(game.nodes):
        if node.seat not in game.teams[side]:
            continue
        assert node.seat is not None
        made: list[dict[int, float]] = []  # for each ask, how often each hand makes it
        fits: list[dict[int, int]] = []  # and how many deals that fit give that hand
        for option in node.options:
            for link in option.links:
                end = game.nodes[link.child].end
                if end is None or not end.record:
                    continue
                seat, types_there = link.relabel[node.seat]
                back = {there: t for t, there in enumerate(types_there)}
                how_often, many = defaultdict[int, float](float), defaultdict[int, int](int)
                for types, p in end.pays:
                    t = back[types[seat]]
                    many[t] += 1
                    ours, theirs = (
                        float(reaches[s][solver.cell(s, link.child, types)]) for s in (0, 1)
                    )
                    how_often[t] += solver.chance[i] * p * ours * theirs
                made.append(how_often)
                fits.append(many)
        by_hand = {t: sum(ask.get(t, 0.0) for ask in made) for option in fits for t in option}
        total = sum(by_hand.values())
        if total <= 0:
            continue
        for ask, legal in zip(made, fits, strict=True):
            policy = {
                t: ask[t] / by_hand[t] if by_hand[t] > 0 else 1 / sum(t in o for o in fits)
                for t in legal
            }
            typical = sum(n * policy[t] for t, n in legal.items()) / sum(legal.values())
            taken = sum(ask.values())
            for t, mass in ask.items():
                if mass > 0:
                    score += mass * log2(policy[t] / typical)
                    mutual += mass * log2(policy[t] * total / taken)
        asks += total
    if not asks:
        return Leakage(0.0, 0.0, 0.0)
    return Leakage(asks, score / asks, mutual / asks)


def play(
    m: Mini, blind: tuple[bool, bool] = (False, False)
) -> tuple[Solver, tuple[Floats, Floats]]:
    """One pair of best lotteries, as reaches, in a game built with ``record``."""
    solver = Solver(tree(m, calls_for(m), record=True), blind)
    found = solver.solve(gap=1e-10)
    ours, theirs = (x @ plans for x, plans in zip(found.lotteries, found.plans, strict=True))
    return solver, (ours, theirs)
