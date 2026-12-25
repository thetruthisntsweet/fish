"""Counting deals as arithmetic in a truncated polynomial ring (A4, D169; docs/ring.md).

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

**How many, and with each card where.** ``coefficients`` is the count in whole numbers, written from
the ring and not from Layer 2, whose answers it must match.

- *Grouping.* Multiplication does not mind order, so the n cards that the same seats A may hold, of
  whatever sets, give one power (the sum of x_s over A)^n, which the multinomial theorem expands.
  The largest goes last, where only the terms that reach the target are needed.
- *The facts.* The cards of a set that its "held at least one of these" facts mention make one
  factor. A fact is broken when none of its cards is with its seat, so inclusion and exclusion over
  which facts are broken leaves the placements that break none: at most 2^6 products of at most six
  cards.
- *One card.* The deals with card c at seat s are the same coefficient with c's sum replaced by x_s.
  In a power that is a derivative: every card of a group has the same counts, and a term with
  exponent e_s puts any one of its n cards at s in e_s / n of its ways.
"""

from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations, pairwise
from math import factorial, prod
from typing import Final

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


# ---------------------------------------------------------------- whole numbers

type _Poly = dict[int, int]
"""A polynomial with whole coefficients: a packed monomial -> its coefficient."""

_W: Final = 8
"""Bits per seat in a packed monomial: an exponent (at most 54, below 128) and a spare top bit."""
_ONE: Final = tuple(1 << _W * seat for seat in SEATS)
"""x_s, for each seat s."""
_SPARE: Final = sum(one << (_W - 1) for one in _ONE)
"""The spare bits. With them set in a, a - b keeps them all exactly when no exponent of b is above
a's: one subtraction compares all six seats."""


def _exponent(monomial: int, seat: Seat) -> int:
    return monomial >> _W * seat & (1 << _W - 1) - 1


def _times(a: _Poly, b: _Poly) -> _Poly:
    out: _Poly = {}
    for m, x in a.items():
        for n, y in b.items():
            out[m + n] = out.get(m + n, 0) + x * y
    return out


@lru_cache(maxsize=4096)
def _power(mask: SeatMask, n: int) -> _Poly:
    """(the sum of x_s over ``mask``)^n, by the multinomial theorem."""
    out: _Poly = {}
    seats = seats_in(mask)
    for places in combinations(range(n + len(seats) - 1), len(seats) - 1):
        ends = (-1, *places, n + len(seats) - 1)
        exponents = [b - a - 1 for a, b in pairwise(ends)]
        monomial = sum(e * _ONE[s] for e, s in zip(exponents, seats, strict=True))
        out[monomial] = factorial(n) // prod(map(factorial, exponents))
    return out


type _Fact = tuple[Seat, int]
"""A seat, and the cards of a set it held at least one of, as a mask of their places."""


@lru_cache(maxsize=4096)
def _with_facts(
    masks: tuple[SeatMask, ...], facts: tuple[_Fact, ...]
) -> tuple[_Poly, tuple[dict[Seat, _Poly], ...]]:
    """The factor of cards that the seats ``masks`` may hold, under ``facts`` about them, and for
    each card and seat the part of it with the card at that seat.

    By inclusion and exclusion: over every subset of the facts, the cards' product with each
    fact in it broken (its seat taken out of its cards), added if the subset is even and
    subtracted if odd. What is left counts the placements that break none."""
    parts: list[dict[Seat, _Poly]] = [{} for _ in masks]
    for broken in range(1 << len(facts)):
        left = list(masks)
        for i, (seat, cards) in enumerate(facts):
            if broken >> i & 1:
                for k in range(len(left)):
                    if cards >> k & 1:
                        left[k] &= ~(1 << seat)
        sign = -1 if broken.bit_count() % 2 else 1
        lines = [{_ONE[seat]: 1 for seat in seats_in(mask)} for mask in left]
        for k in range(len(lines)):
            others: _Poly = {0: sign}
            for j, line in enumerate(lines):
                if j != k:
                    others = _times(others, line)
            for seat in seats_in(left[k]):
                part = parts[k].setdefault(seat, {})
                for m, x in others.items():
                    part[m + _ONE[seat]] = part.get(m + _ONE[seat], 0) + x
    # The first card is somewhere, so its parts add up to the whole.
    whole: _Poly = {}
    for part in parts[0].values():
        for m, x in part.items():
            whole[m] = whole.get(m, 0) + x
    return (
        {m: x for m, x in whole.items() if x},
        tuple({s: {m: x for m, x in p.items() if x} for s, p in part.items()} for part in parts),
    )


@dataclass(frozen=True, slots=True)
class _Factor:
    """One factor of the product: ``poly``, and the cards whose counts are read off it, each with
    the part of ``poly`` that has it at each seat. ``alike``: cards that share their counts, read
    off this factor's exponents instead."""

    poly: _Poly
    cards: tuple[Card, ...] = ()
    parts: tuple[dict[Seat, _Poly], ...] = ()
    alike: tuple[Card, ...] = ()


@dataclass(frozen=True, slots=True)
class Coefficients:
    """``total``: how many deals fit. ``anchor``: for each card and seat, in how many of them the
    seat holds the card at the anchor. As ``fish_agents.layer2.Count``."""

    total: int
    anchor: tuple[tuple[int, ...], ...]


def coefficients(c: Constraints) -> Coefficients | None:
    """How many deals fit ``c``, and every card's count with every seat; None if none fits."""
    left = list(c.sizes)
    anchor = [[0] * len(SEATS) for _ in CARDS]
    known: dict[Card, Seat] = {}
    undecided: dict[Card, SeatMask] = {}
    for card in CARDS:
        mask = c.allowed[card]
        if mask and not mask & (mask - 1):
            known[card] = mask.bit_length() - 1
            left[known[card]] -= 1
        elif mask:
            undecided[card] = mask
    if min(left) < 0 or sum(left) != len(undecided):
        return None

    # The factors: one for the cards of a set that its facts mention, and one power for each
    # group of cards the same seats may hold, whatever their sets. The largest group goes last.
    facts: dict[int, list[tuple[Seat, frozenset[Card]]]] = {}
    for need in c.at_least_one:
        if any(known.get(card) == need.seat for card in need.cards):
            continue
        pool = frozenset(x for x in need.cards if undecided.get(x, 0) >> need.seat & 1)
        if not pool:
            return None
        facts.setdefault(set_of(need.cards[0]), []).append((need.seat, pool))
    factors: list[_Factor] = []
    for about in facts.values():
        cards = tuple(sorted(frozenset[Card]().union(*(pool for _, pool in about))))
        poly, parts = _with_facts(
            tuple(undecided.pop(card) for card in cards),
            tuple((s, sum(1 << k for k, x in enumerate(cards) if x in pool)) for s, pool in about),
        )
        factors.append(_Factor(poly, cards, parts))
    groups: dict[SeatMask, list[Card]] = {}
    for card, mask in undecided.items():
        groups.setdefault(mask, []).append(card)
    last_mask = max(groups, key=lambda mask: len(groups[mask]), default=0)
    last = groups.pop(last_mask, [])
    for mask, cards in groups.items():
        # Two seats: the whole power at once. More: a card at a time is fewer terms.
        size = len(cards) if mask.bit_count() == 2 else 1
        factors += [_Factor(_power(mask, size))] * (len(cards) // size - 1)
        factors.append(_Factor(_power(mask, size), alike=tuple(cards)))
    # Most terms first, while there are few monomials to multiply them by.
    factors.sort(key=lambda f: -len(f.poly))

    # Forward. A monomial is kept as what is left of the hand sizes, the spare bits set.
    before: list[_Poly] = []
    ways: _Poly = {_SPARE + sum(n * one for n, one in zip(left, _ONE, strict=True)): 1}
    for factor in factors:
        before.append(ways)
        after: _Poly = {}
        terms = list(factor.poly.items())
        for m, x in ways.items():
            for e, y in terms:
                k = m - e
                if k & _SPARE == _SPARE:
                    after[k] = after.get(k, 0) + x * y
        ways = after

    # The last group: n cards fill the places left in n! / (n_1! ... n_k!) ways.
    seats = seats_in(last_mask)
    outside = _SPARE | sum((_ONE[s] << (_W - 1)) - _ONE[s] for s in SEATS if s not in seats)
    rest: _Poly = {}
    total = 0
    here = [0] * len(SEATS)
    for m, x in ways.items():
        if m & outside != _SPARE:
            continue
        places = [_exponent(m, s) for s in seats]
        y = factorial(len(last)) // prod(map(factorial, places))
        rest[m] = y
        total += x * y
        for s, n in zip(seats, places, strict=True):
            here[s] += x * y * n
    if not total:
        return None
    for card, seat in known.items():
        anchor[card][seat] = total
    for card in last:
        anchor[card] = [n // len(last) for n in here]

    # Backward. ``pairs``: for each term of a factor, the product of everything else at the
    # monomial the term leaves, from which its cards' counts follow.
    for factor, ways in zip(reversed(factors), reversed(before), strict=True):
        terms = list(factor.poly.items())
        pairs = dict.fromkeys(factor.poly, 0)
        start: _Poly = {}
        for m, x in ways.items():
            finish = 0
            for e, y in terms:
                z = rest.get(m - e)
                if z:
                    finish += y * z
                    pairs[e] += x * z
            if finish:
                start[m] = finish
        rest = start
        for card, part in zip(factor.cards, factor.parts, strict=True):
            for seat, poly in part.items():
                anchor[card][seat] = sum(y * pairs[e] for e, y in poly.items())
        if factor.alike:
            size = sum(_exponent(next(iter(factor.poly)), s) for s in SEATS)
            row = [sum(y * pairs[e] * _exponent(e, s) for e, y in terms) // size for s in SEATS]
            for card in factor.alike:
                anchor[card] = list(row)
    return Coefficients(total, tuple(map(tuple, anchor)))
