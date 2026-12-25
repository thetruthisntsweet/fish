"""Counting deals as arithmetic in a truncated polynomial ring (A4; docs/b2.md §1).

Give seat s a variable x_s. A card that the seats A may hold is the sum of x_s over A, and a deal
is one term of the product over the cards: it fits the hand sizes h_s when it is the monomial of
x_s^h_s over the seats. Anything above x_s^h_s can be dropped as soon as it appears, since a hand
never gets smaller. That is Layer 2's count (``fish_agents.layer2``), whose states are the
monomials.

**Which cards can be where, without a flow.** Replace the whole numbers by true and false, plus by
"or" and times by "and", and the same product says whether any deal fits rather than how many (the
generalized distributive law, Aji and McEliece, 2000). ``possible`` runs it forward and backward,
and gives for each card the seats some fitting deal puts it with: Layer 1's answer
(``fish_rules.deduce.solve``), which comes from a maximum flow. The two share the list of facts
(``Constraints``) and nothing after it, so they check each other's solving, not the reading of the
facts.

With true and false a polynomial is only the set of its monomials, so it is kept as the bits of one
whole number, a bit per vector of hand sizes up to h. Multiplying by x_s is a shift, after dropping
the monomials with seat s full. There is no subtraction to undo a double count with, so the "held
at least one of these" facts are followed as Layer 2 follows them: one polynomial for each
combination of the current set's facts already met.
"""

from fish_rules.cards import CARDS, SEATS, Card, Seat, set_of
from fish_rules.deduce.history import Constraints, SeatMask, seats_in

type _Terms = int
"""A polynomial over true and false: bit i is set when monomial i is present."""

type _ByMet = dict[int, _Terms]
"""The facts of the current set already met, as a mask -> the polynomial of the ways there."""


def _not_full(sizes: list[int], seat: Seat, step: int, total: int) -> _Terms:
    """The monomials in which ``seat`` has room for another card. ``step`` is what one card for
    ``seat`` adds to a monomial's number, and ``total`` how many monomials there are."""
    period = step * (sizes[seat] + 1)
    ones = (1 << (step * sizes[seat])) - 1
    # ones, repeated every ``period`` bits up to ``total``.
    return ones * (((1 << total) - 1) // ((1 << period) - 1))


def possible(c: Constraints) -> tuple[SeatMask, ...] | None:
    """For each card, the seats that hold it at the anchor in some deal that fits ``c``, as a
    mask (0 for cards out of play then); None if no deal fits."""
    sizes = list(c.sizes)
    out: list[SeatMask] = [0] * len(CARDS)
    by_set: dict[int, list[Card]] = {}
    for card in CARDS:
        mask = c.allowed[card]
        if mask and not mask & (mask - 1):  # one seat: no choice to make
            out[card] = mask
            sizes[mask.bit_length() - 1] -= 1
        elif mask:
            by_set.setdefault(set_of(card), []).append(card)
    if min(sizes) < 0 or sum(sizes) != sum(map(len, by_set.values())):
        return None
    needs: dict[int, list[tuple[Seat, frozenset[Card]]]] = {}
    for need in c.at_least_one:
        if not any(out[card] == 1 << need.seat for card in need.cards):
            needs.setdefault(set_of(need.cards[0]), []).append((need.seat, frozenset(need.cards)))

    steps = [1] * len(SEATS)
    for seat in SEATS[1:]:
        steps[seat] = steps[seat - 1] * (sizes[seat - 1] + 1)
    total = steps[-1] * (sizes[-1] + 1)
    room = [_not_full(sizes, seat, steps[seat], total) for seat in SEATS]

    # Each card with, for each seat it may go to, the facts of its set that this meets.
    line: list[tuple[Card, list[tuple[Seat, int]]]] = []
    ends: dict[int, int] = {}  # after this many cards a set ends, with this mask to be met
    for set_id in sorted(by_set.keys() | needs.keys()):
        facts = needs.get(set_id, [])
        for card in by_set.get(set_id, []):
            options: list[tuple[Seat, int]] = []
            for seat in seats_in(c.allowed[card]):
                met_by = (i for i, (s, pool) in enumerate(facts) if s == seat and card in pool)
                options.append((seat, sum(1 << i for i in met_by)))
            line.append((card, options))
        if facts and not by_set.get(set_id):
            return None  # a fact that no undecided card can meet
        if facts:
            ends[len(line)] = (1 << len(facts)) - 1

    before: list[_ByMet] = []
    ways: _ByMet = {0: 1}
    for i, (_, options) in enumerate(line):
        before.append(ways)
        after: _ByMet = {}
        for met, terms in ways.items():
            for seat, meets in options:
                if moved := (terms & room[seat]) << steps[seat]:
                    after[met | meets] = after.get(met | meets, 0) | moved
        full = ends.get(i + 1)
        ways = after if full is None else {0: after.get(full, 0)}
    target = 1 << (total - 1)
    if not ways.get(0, 0) & target:
        return None

    # Backward: ``rest``, the monomials before a card from which the target can be reached.
    rest: _ByMet = {0: target}
    for i in range(len(line) - 1, -1, -1):
        card, options = line[i]
        full = ends.get(i + 1)
        if full is not None:
            rest = {full: rest.get(0, 0)}
        starts: _ByMet = {}
        for met, terms in before[i].items():
            for seat, meets in options:
                back = (rest.get(met | meets, 0) >> steps[seat]) & room[seat] & terms
                if back:
                    out[card] |= 1 << seat
                    starts[met] = starts.get(met, 0) | back
        rest = starts
    return tuple(out)
