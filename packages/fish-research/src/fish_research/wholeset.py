"""The chance that a whole set is where a model says (MMA7; docs/wholeset.md).

RQ1's exact-set probability is a chance of six holders at once. B2 has it exactly, by counting
deals (``exact``). B3 gives a chance for each card alone, and the product of six such chances is
not a chance of the six together: it gives weight to combinations no deal allows.

``fit`` gives B3's instead: of all the ways to share chance among the combinations the rules
allow, the one closest to B2's (in KL divergence) whose six cards have B3's chances. It is B2's,
each combination multiplied by one factor for each card's holder. If no such way exists, B3's
chances are first moved towards B2's, just far enough (``agrees``).

``best_call`` is the likeliest assignment for a team. Under a model's own law no way of assigning
that set is right more often; a person who reads more than the model does can beat it.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import linprog

from fish_agents.layer2 import assignments
from fish_rules.cards import SEATS, Card, Seat, SetId, Team, set_cards, team_of
from fish_rules.deduce.history import Constraints

type Holders = tuple[Seat, ...]
type Law = Mapping[Holders, float]
"""The chance of each combination of holders of a set's six cards, in card order."""

INSIDE: Final = 0.999
"""How much of the way to the edge of the chances that fit some law a model's may go."""
TOLERANCE: Final = 1e-9
ROUGH: Final = 1e-6
"""How close card chances must come where rounding stops the fit short of ``TOLERANCE``."""
ROUNDS: Final = 500


def exact(c: Constraints, set_id: SetId) -> dict[Holders, float]:
    """B2's: each combination's share of the deals that fit. Empty if the set is out of play."""
    ways = assignments(c, set_id)
    total = sum(ways.values())
    return {holders: n / total for holders, n in ways.items()}


def card_chances(law: Law) -> NDArray[np.float64]:
    """Each of the six cards' chance of being with each seat."""
    out = np.zeros((6, len(SEATS)))
    for holders, p in law.items():
        for card, seat in enumerate(holders):
            out[card, seat] += p
    return out


def product(chances: NDArray[np.float64], law: Law) -> dict[Holders, float]:
    """The product of the cards' chances for each combination ``law`` allows. A proxy only: what
    is missing from 1 went to combinations that cannot happen."""
    return {h: float(np.prod([chances[c, s] for c, s in enumerate(h)])) for h in law}


@dataclass(frozen=True, slots=True)
class Fit:
    """A model's whole-set law. ``agrees`` is how much of the model's own card chances it keeps:
    1 if they fit some law, less if they had to be moved towards B2's."""

    law: dict[Holders, float]
    agrees: float


def _reach(cells: NDArray[np.float64], base: NDArray[np.float64], to: NDArray[np.float64]) -> float:
    """The largest t up to 1 / ``INSIDE`` for which base + t (to - base) are the card chances of
    some law on the combinations whose cells are the columns of ``cells``."""
    n = cells.shape[1]
    equal = np.vstack([np.hstack([cells, (base - to)[:, None]]), [*np.ones(n), 0.0]])
    result = linprog(
        [*np.zeros(n), -1.0],
        A_eq=equal,
        b_eq=[*base, 1.0],
        bounds=[*[(0, None)] * n, (0, 1 / INSIDE)],
    )
    if result.x is None:
        raise ArithmeticError(f"no law found: {result.message}")
    return float(result.x[-1])


def _tilt(
    start: NDArray[np.float64], cells: NDArray[np.float64], target: NDArray[np.float64]
) -> NDArray[np.float64]:
    """``start`` times one factor for each cell, with the card chances ``target``: Newton's method
    on the logarithms of the factors, halving a step that does not help."""
    logs = np.zeros(len(target))

    def at(x: NDArray[np.float64]) -> tuple[float, NDArray[np.float64]]:
        up = np.log(start) + x @ cells
        top = up.max()
        p = np.exp(up - top)
        return float(top + np.log(p.sum()) - x @ target), p / p.sum()

    value, p = at(logs)
    off = target - cells @ p
    for _ in range(ROUNDS):
        if np.abs(off).max() < TOLERANCE:
            break
        now = cells @ p
        spread = (cells * p) @ cells.T - np.outer(now, now)
        step = np.linalg.lstsq(spread, off, rcond=1e-13)[0]
        size = 1.0
        while (tried := at(logs + size * step))[0] > value and size > 1e-10:
            size /= 2
        if tried[0] > value:  # as close as rounding allows
            break
        logs, (value, p) = logs + size * step, tried
        off = target - cells @ p
    if np.abs(off).max() > ROUGH:
        raise ArithmeticError("the fit did not converge")
    return p


def fit(law: Law, chances: NDArray[np.float64]) -> Fit:
    """The law closest to ``law`` (B2's) with the card ``chances`` (6 by 6: card, seat). A
    combination that needs a chance of 0 gets 0. Raises ``ValueError`` if that leaves none."""
    if chances.shape != (6, len(SEATS)) or not np.isfinite(chances).all() or (chances < 0).any():
        raise ValueError("chances are six rows, one for each card, of six numbers at least 0")
    if not np.allclose(chances.sum(axis=1), 1, atol=1e-6):
        raise ValueError("each card's chances must sum to 1")
    allowed = card_chances(law) > 0
    if (chances[~allowed] > TOLERANCE).any():
        raise ValueError("a seat the rules exclude has a chance")
    combos = [h for h in law if all(chances[c, s] > 0 for c, s in enumerate(h))]
    if not combos:
        raise ValueError("no combination the rules allow has a chance")
    start = np.array([law[h] for h in combos])
    start /= start.sum()
    seats = np.array(combos)
    cells = np.array([seats[:, c] == s for c in range(6) for s in SEATS], dtype=np.float64)
    base, wanted = cells @ start, chances.reshape(36)
    agrees = min(1.0, INSIDE * _reach(cells, base, wanted))
    p = _tilt(start, cells, base + agrees * (wanted - base))
    found = dict.fromkeys(law, 0.0)
    found.update(zip(combos, map(float, p), strict=True))
    return Fit(found, agrees)


def best_call(law: Law, team: Team) -> tuple[Holders, float] | None:
    """The likeliest assignment of the whole set to ``team`` and its chance; None if the team
    cannot hold all of it."""
    whole = [(p, h) for h, p in law.items() if all(team_of(s) == team for s in h)]
    if not whole:
        return None
    p, holders = max(whole)
    return holders, p


def rows(set_id: SetId, chance: Callable[[Card, Seat], float]) -> NDArray[np.float64]:
    """``chance`` of each of the set's cards at each seat, as ``fit`` takes them."""
    return np.array([[float(chance(card, seat)) for seat in SEATS] for card in set_cards(set_id)])


def bits(law: Law, truth: Sequence[Seat]) -> float:
    """The log loss of ``law`` on the true holders."""
    return -float(np.log2(law[tuple(truth)]))
