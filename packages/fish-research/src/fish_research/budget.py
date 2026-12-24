"""C2: how many bits of the deal are left to learn at each moment of a game.

A deal is one of 54! / (9!)^6 ways to split the cards, 126.2 bits. Each event rules some deals
out. The bits left are log2 of the number of deals that still fit everything shown, counted
exactly by Layer 2, for the table (the public view) or for one seat that also knows its hand.

**It is a count of deals, not of current hands, and the two agree.** Cards move only in public,
and a call shows who held all six of its cards (R.2.2, R.2.3), so each fitting deal gives one
set of hands now, and two deals never give the same (``fish_agents.layer2``). Cards that have
left play are settled and add nothing.

**It never rises.** An event only adds facts. The bits an event takes are log2 of deals before
over deals after: how surprising its facts were to somebody who held every fitting deal equally
likely.

**It is a ceiling on what is left to learn.** The log of a count is the entropy of a belief that
weighs the fitting deals evenly, as B2 does. A belief that also reads how people play is never
more uncertain than that, and usually less. So the curve is what the rules alone reveal.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from math import factorial, log2
from typing import Final

from fish_agents.layer2 import count_deals
from fish_research.features import Table, deduced
from fish_rules.cards import CARDS, HAND_SIZE, SEATS, Hand, Seat

DEALS: Final = factorial(len(CARDS)) // factorial(HAND_SIZE) ** len(SEATS)
"""Every way to deal the cards."""
DEALS_FROM_A_SEAT: Final = factorial(len(CARDS) - HAND_SIZE) // factorial(HAND_SIZE) ** (
    len(SEATS) - 1
)
"""Every way to deal the other five hands."""


@dataclass(frozen=True, slots=True)
class Moment:
    """One moment of a game, as one view has it."""

    seen: int
    """Events shown so far; 0 is the deal."""
    in_play: int
    deals: int
    """How many deals fit, exactly."""

    @property
    def bits(self) -> float:
        return log2(self.deals)


def curve(
    table: Table, hands: Sequence[Sequence[Hand]], seat: Seat | None = None
) -> tuple[Moment, ...]:
    """Every moment of a game from the deal to its last event. ``hands`` holds everybody's hands
    at each moment, as ``features`` gives them beside a table; the table's own curve (``seat``
    None) uses them only to say how many cards are in play, which everyone sees. An event that
    leaves the facts about the deal as they were, such as an ask already made and refused, is not
    counted again."""
    if len(hands) != len(table.shown) + 1:
        raise ValueError(f"{len(table.shown)} events have {len(hands)} moments' hands")
    out: list[Moment] = []
    known: object = None
    deals = 0
    for seen, held in enumerate(hands):
        who, hand = (0, None) if seat is None else (seat, held[seat])
        c = deduced(table, seen, who, hand).constraints
        facts = (c.sizes, c.allowed, c.at_least_one)  # all that the count reads
        if facts != known:
            known, deals = facts, count_deals(c)
        out.append(Moment(seen, sum(map(len, held)), deals))
    return tuple(out)


def taken(moments: Sequence[Moment]) -> tuple[float, ...]:
    """The bits each event took, in order: none is negative, and they add up to the bits at the
    first moment less those at the last."""
    return tuple(log2(before.deals / after.deals) for before, after in pairwise(moments))
