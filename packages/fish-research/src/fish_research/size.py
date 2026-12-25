"""How big Fish is: exact counts and proved bounds (CC2; docs/size.md).

- **Deals**, exactly.
- **Positions**: who holds what, which sets are scored and for whom, and whose turn it is.
- **Public histories**: the events everyone has seen (R.4.2), from the first turn player on. How
  long each player took, the order of priority and the opening of windows are left out.
- **Information sets**: a seat, the hand it was dealt and a public history it could have seen. In
  the environment every seat is asked after every event whether to declare, so each is a decision.
  What only the seat itself knows it did (its votes, and its declarations that lost on priority) is
  left out, so there are at least this many.

**From above.** A deal, the first turn player and what the players then do fix a public history. A
player holding cards of j sets lacks at most 5 cards of each, so it has at most 3 * 5j asks; a call
has a caller, a set and one of 3^6 assignments, then a choice of at most 3 seats. Multiplying along
a game bounds how many histories one deal can lead to, and the number of deals bounds the rest.

**From below.** Deal every player one card of each set. Then every seat has 135 asks, of which 27
hit and 108 miss, and a miss changes nobody's hand. No team holds a whole set, so every call is
wrong, whoever makes it, and leaves every player one card of each set still in play. So the players
can go on missing and calling, with 12 misses open for each set in play, and every sequence is a
different public history.

Between the two, each ask of a long game multiplies the public histories by 108 to 135: the bounds
differ by a fifth in the base of the power, and otherwise only by about the number of deals.

``Shape`` holds the numbers the argument uses, so that it can be tried whole on a Fish small enough
to list.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from math import comb, factorial
from typing import Final

from fish_rules.state import MAX_ASKS


@dataclass(frozen=True, slots=True)
class Shape:
    """Two teams of ``team`` players, ``sets`` sets of ``set_size`` cards dealt out evenly, won by
    the first team to ``to_win`` sets."""

    team: int
    sets: int
    set_size: int
    to_win: int

    def __post_init__(self) -> None:
        if min(self.team, self.sets, self.set_size, self.to_win) < 1:
            raise ValueError("every part of a shape is at least 1")
        if self.sets * self.set_size % (2 * self.team):
            raise ValueError("the cards do not deal out evenly")

    @property
    def seats(self) -> int:
        return 2 * self.team

    @property
    def hand(self) -> int:
        return self.sets * self.set_size // self.seats

    @property
    def even(self) -> bool:
        """Whether a deal can give every player one card of each set."""
        return self.set_size == self.seats


FISH: Final = Shape(team=3, sets=9, set_size=6, to_win=5)


def deals(g: Shape = FISH) -> int:
    """How many ways the cards can be dealt to the seats."""
    return factorial(g.sets * g.set_size) // factorial(g.hand) ** g.seats


def hands(g: Shape = FISH) -> int:
    """How many hands one seat can be dealt."""
    return comb(g.sets * g.set_size, g.hand)


def unseen(g: Shape = FISH) -> int:
    """How many deals fit what a seat sees at the deal: the ways to deal the rest to the others."""
    return factorial((g.seats - 1) * g.hand) // factorial(g.hand) ** (g.seats - 1)


def most_asks(g: Shape, in_play: int) -> int:
    """The most asks a turn player can have with ``in_play`` sets in play: every opponent, for every
    card it lacks of each set it holds one card of."""
    return g.team * (g.set_size - 1) * in_play


def misses(g: Shape, in_play: int) -> int:
    """How many of a player's asks miss when every player holds one card of each set in play."""
    return most_asks(g, in_play) - g.team * in_play


def scores(g: Shape, scored: int) -> Iterator[tuple[int, int]]:
    """The scores possible in play with ``scored`` sets gone: neither team has won yet."""
    for a in range(scored + 1):
        if max(a, scored - a) < g.to_win:
            yield a, scored - a


@dataclass(frozen=True, slots=True)
class Bounds:
    low: int
    high: int


def positions(g: Shape = FISH) -> Bounds:
    """Positions a turn can start from. Low: the deals, each with any first turn player. High: every
    way to share out the cards in play, with every score and turn, reached or not."""
    high = sum(
        comb(g.sets, k) * comb(k, a) * g.seats ** (g.set_size * (g.sets - k))
        for k in range(g.sets)
        for a, _ in scores(g, k)
    )
    return Bounds(g.seats * deals(g), g.seats * high)


def _calls(g: Shape, in_play: int) -> int:
    """How many calls there are: any caller, any set in play, any assignment to its team (R.4.1)."""
    return g.seats * in_play * g.team**g.set_size


type _Layer = tuple[int, int]
"""The histories with some number of asks: those that end with the last ask, and all of them."""


def _most(g: Shape, asks: int) -> list[_Layer]:
    """For each number of asks up to ``asks``, a bound on the public histories with that many that
    one deal and first turn player can lead to, calls and choices included at any point."""
    # after[k]: histories with this many asks and k calls, each call's choice made.
    after = [1] + [0] * g.sets
    out: list[_Layer] = []
    for n in range(asks + 1):
        if n:
            after = [ways * most_asks(g, g.sets - k) for k, ways in enumerate(after)]
        asked, waiting = sum(after), 0
        for k in range(1, g.sets + 1):
            called = after[k - 1] * _calls(g, g.sets - k + 1)
            waiting += called  # the call is made and the choice is still to come
            after[k] += called * g.team
        out.append((asked, sum(after) + waiting))
    return out


def _all_wrong(g: Shape, asks: int) -> list[_Layer]:
    """The same counted exactly from a deal of one card of each set to every player, when every ask
    is one that misses. Every call is wrong, so it scores for the other team."""
    if not g.even:
        return [(0, 0)] * (asks + 1)
    live = [(a, b) for k in range(g.sets) for a, b in scores(g, k)]
    after = dict.fromkeys(live, 0)
    after[0, 0] = 1
    out: list[_Layer] = []
    for n in range(asks + 1):
        if n:
            after = {(a, b): x * misses(g, g.sets - a - b) for (a, b), x in after.items()}
        asked, made = sum(after.values()), 0
        for a, b in live:  # fewer sets scored first
            called = after[a, b] * (_calls(g, g.sets - a - b) // 2)  # by either team
            for score in ((a + 1, b), (a, b + 1)):
                made += called  # the game may be over, or a choice still to come
                if score in after:
                    after[score] += called * g.team
        out.append((asked, sum(after.values()) + made))
    return out


def histories(asks: int, g: Shape = FISH) -> Bounds:
    """Public histories with exactly ``asks`` asks, whatever else has happened."""
    return Bounds(g.seats * _all_wrong(g, asks)[-1][1], g.seats * deals(g) * _most(g, asks)[-1][1])


def _whole(g: Shape, limit: int) -> Bounds:
    """Histories of a game that ends when it reaches ``limit`` asks, from one deal and first turn
    player: at the deal of one card of each set to every player, and at most."""

    def total(layers: list[_Layer]) -> int:
        return sum(whole for _, whole in layers[:-1]) + layers[-1][0]

    return Bounds(total(_all_wrong(g, limit)), total(_most(g, limit)))


def public_tree(limit: int = MAX_ASKS, g: Shape = FISH) -> Bounds:
    """Every public history of a game that ends when it reaches ``limit`` asks (R.8.2)."""
    one = _whole(g, limit)
    return Bounds(g.seats * one.low, g.seats * deals(g) * one.high)


def game_states(limit: int = MAX_ASKS, g: Shape = FISH) -> Bounds:
    """The same told apart by the deal as well: what someone who saw every hand would count, which
    is how the size of poker is given (Johanson, 2013). Low: from every deal of one card of each
    set to every player."""
    one = _whole(g, limit)
    even = factorial(g.set_size) ** g.sets
    return Bounds(g.seats * even * one.low, g.seats * deals(g) * one.high)


def information_sets(asks: int, g: Shape = FISH) -> Bounds:
    """Information sets, over all the seats, with exactly ``asks`` asks seen. Low: as ``histories``,
    for each of the hands with one card of each set. High: a seat's hand and a history it saw come
    from at least one deal, so there are no more than deals and what follows them."""
    seen = histories(asks, g)
    return Bounds(g.seats * g.set_size**g.sets * seen.low, g.seats * seen.high)
