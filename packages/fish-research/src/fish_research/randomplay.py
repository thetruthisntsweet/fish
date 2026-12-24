"""What a perfect model of random play would believe (MMA4; docs/placebo.md).

B0 picks evenly among its legal actions, so an ask from a hand with few of them was likelier than
the same ask from a hand with many. B2 ignores that and weighs every deal that fits equally. The
best possible belief about six B0s weighs each deal by the chance that they would have made the
events seen: what a perfect placebo B3 would learn. ``believe`` computes both from the same evenly
drawn deals; ``gain`` and ``gain_on`` are what the one gains over the other.

On a turn a B0 has T·m + K legal actions: m cards it may ask for, T opponents with cards, and a call
on each of the K sets in play. Of these only m depends on the hand. A call by the player whose turn
it is may have come from the turn or from the window before it, which the table is not shown
(docs/features.md §4), so both ways are counted. Everything else a B0 does has the same chance
whatever its hand: declaring, assigning, choosing and voting, and naming a set in run-out.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fish_agents.b0 import DECLARE_ODDS
from fish_agents.layer2 import Deals
from fish_research.features import Shown, Table, deduced
from fish_rules.cards import CARDS, HAND_SIZE, NUM_SETS, SEATS, Hand, Seat, set_of, team_of
from fish_rules.deduce.history import Constraints
from fish_rules.events import AskEvent, CallEvent
from fish_rules.rng import SplitMix64
from fish_rules.state import CallSource

type Floats = NDArray[np.float64]

QUIET: Final = (1 - 1 / DECLARE_ODDS) ** len(SEATS)
"""The chance that nobody declares in a window."""
WINS: Final = (1 - QUIET) / len(SEATS)
"""The chance that a given seat's call comes out of a window. The priority order is drawn evenly
over the seats and is not shown, so it is the same for each."""


def asks_open(held: NDArray[np.int64], seat: Seat) -> NDArray[np.int64]:
    """For each deal, the cards ``seat`` may ask for: the missing ones of each set it holds a
    card of. ``held`` counts cards by deal, seat and set."""
    mine = held[:, seat]
    return np.where(mine > 0, 6 - mine, 0).sum(axis=1)


def log_chances(dealt: NDArray[np.int64], first: Seat, shown: Sequence[Shown]) -> Floats:
    """For each deal (a row: the seat dealt each card), the log chance that six B0s make the
    events ``shown``, up to a constant that is the same for every deal."""
    deals = np.arange(len(dealt))
    held = np.zeros((len(dealt), len(SEATS), NUM_SETS), dtype=np.int64)
    for card in CARDS:
        held[deals, dealt[:, card], set_of(card)] += 1
    out = np.zeros(len(dealt))
    sizes, in_play = [HAND_SIZE] * len(SEATS), NUM_SETS
    turn: Seat | None = first
    for item in shown:
        event = item.event
        if turn is not None and isinstance(event, AskEvent | CallEvent):
            targets = sum(1 for s in SEATS if team_of(s) != team_of(turn) and sizes[s])
            if isinstance(event, AskEvent):
                out -= np.log(targets * asks_open(held, turn) + in_play)
            elif event.source is not CallSource.RUNOUT and event.caller == turn:
                actions = targets * asks_open(held, turn) + in_play
                out += np.log(WINS / in_play + QUIET / actions)
        if isinstance(event, AskEvent) and event.success:
            s = set_of(event.card)
            held[:, event.asker, s] += 1
            held[:, event.target, s] -= 1
            sizes[event.asker] += 1
            sizes[event.target] -= 1
        elif isinstance(event, CallEvent):
            held[:, :, event.set_id] = 0
            in_play -= 1
            for holder in event.holders:
                sizes[holder] -= 1
        turn = item.turn
    return out


def draw(c: Constraints, number: int, rng: SplitMix64) -> NDArray[np.int64]:
    """``number`` deals drawn evenly from those that fit, a row each: the seat dealt each card."""
    deals = Deals(c)
    out = np.empty((number, len(CARDS)), dtype=np.int64)
    for row in out:
        for seat, hand in enumerate(deals.draw(rng)):
            row[list(hand)] = seat
    return out


@dataclass(frozen=True, slots=True)
class Beliefs:
    """Chances of each open card (rows, in the order of ``cards``) at each seat: B2's and the
    perfect model's, from the same draws. ``worth`` is how many even draws the weights amount
    to."""

    cards: tuple[int, ...]
    b2: Floats
    perfect: Floats
    worth: float


def table_of(where: NDArray[np.int64], weights: Floats) -> Floats:
    return np.stack([weights @ (where == s) for s in SEATS], axis=1) / weights.sum()


def believe(
    table: Table, seen: int, seat: Seat, hand: Hand, draws: int, rng: SplitMix64
) -> tuple[Beliefs, Beliefs, Beliefs]:
    """Both beliefs of ``seat`` after ``seen`` events, from all ``draws`` and from each half."""
    known = deduced(table, seen, seat, hand)
    c = known.constraints
    cards = tuple(card for card in CARDS if len(known.possible(card)) > 1)
    dealt = draw(c, draws, rng)
    logs = log_chances(dealt, table.first, table.shown[:seen])
    weights = np.exp(logs - logs.max())
    where = dealt[:, list(cards)]  # an open card has not moved

    def part(rows: slice) -> Beliefs:
        w = weights[rows]
        worth = float(w.sum() ** 2 / (w**2).sum())
        return Beliefs(
            cards, table_of(where[rows], np.ones(len(w))), table_of(where[rows], w), worth
        )

    half = draws // 2
    return part(slice(None)), part(slice(half)), part(slice(half, None))


def gain(b: Beliefs) -> float:
    """The perfect model's expected gain over B2 at a position, in bits over all its cards. The
    true deal follows the perfect belief, so this is the KL divergence, summed over the cards."""
    on = b.perfect > 0
    return float((b.perfect[on] * np.log2(b.perfect[on] / b.b2[on])).sum())


def gain_on(b: Beliefs, holders: Sequence[Seat]) -> float:
    """What the perfect belief gains over B2 on the cards' real ``holders``. A holder so unlikely
    that no draw had it counts as no gain."""
    rows = np.arange(len(holders))
    perfect, b2 = b.perfect[rows, holders], b.b2[rows, holders]
    return float(np.log2(perfect[b2 > 0] / b2[b2 > 0]).sum())


def unbiased(parts: tuple[Beliefs, Beliefs, Beliefs], of: Callable[[Beliefs], float]) -> float:
    """``of`` with the bias from a finite number of draws, which goes as one over their number,
    taken out: twice the whole's less the halves' mean."""
    whole, first, second = map(of, parts)
    return 2 * whole - (first + second) / 2
