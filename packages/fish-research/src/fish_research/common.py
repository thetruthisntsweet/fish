"""Is the public view common knowledge? (EL1; docs/common.md)

Take every deal that fits what the table has seen (``Constraints`` for the public view, full
memory). A seat sees its own hand and what is public, so it cannot tell two of these deals apart
when it holds the same hand in both. Join two deals when some seat cannot. A fact is common
knowledge when it holds in every deal joined to the real one by any number of steps (Aumann, 1976).
So the public view is common knowledge exactly when all the deals are joined, and otherwise the
``groups`` they fall into are what it misses: everyone knows which group is the real one, knows that
everyone knows it, and so on.

**The theorem** (docs/common.md §2). For three seats or more, and only the seats each card may be
with and the hand sizes, the deals split into groups exactly when the cards in doubt can each be
with two seats and those pairs form one ring round every seat (``ring``). The groups are then told
apart by how many cards sit one step round (``ring_groups``).

**With facts.** A "held at least one of these" fact can take away the deals in between, so it can
split deals that no ring splits, and it can also leave a ring with one group. With facts open the
groups are listed (``groups``). One thing holds with facts too: if some seat has no card in doubt,
its hand is the same in every deal and they are all joined (``settled_seat``).
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from math import comb, factorial, prod

from fish_rules.cards import CARDS, SEATS, Card, Hand, Seat, SetId, set_cards, set_of
from fish_rules.deduce.history import Constraints, HistoryError, SeatMask, seats_in
from fish_rules.deduce.solve import solve

type Placing = tuple[Seat, ...]
"""For each card in doubt, in order, its holder: a deal, since the other cards never move."""


def in_doubt(possible: Sequence[SeatMask]) -> tuple[Card, ...]:
    """The cards more than one seat may hold. ``possible``: for each card, the seats that hold it
    in some fitting deal (the ``anchor`` of ``fish_rules.deduce.solve``)."""
    return tuple(card for card in CARDS if possible[card].bit_count() > 1)


def settled_seat(possible: Sequence[SeatMask], seats: Sequence[Seat] = SEATS) -> Seat | None:
    """A seat no card in doubt can be with, or None. If there is one, every deal is joined."""
    touched = 0
    for card in in_doubt(possible):
        touched |= possible[card]
    return next((seat for seat in seats if not touched >> seat & 1), None)


def ring(possible: Sequence[SeatMask], seats: Sequence[Seat] = SEATS) -> tuple[Seat, ...] | None:
    """The seats in order round the ring, from the lowest towards its lower neighbour, if the cards
    in doubt can each be with two seats and those pairs form one ring round all of ``seats``."""
    if len(seats) < 3:
        raise ValueError("a ring needs at least three seats")
    pairs = {possible[card] for card in in_doubt(possible)}
    if any(pair.bit_count() != 2 for pair in pairs):
        return None
    beside: dict[Seat, list[Seat]] = {seat: [] for seat in seats}
    for a, b in map(seats_in, sorted(pairs)):
        if a not in beside or b not in beside:
            return None
        beside[a].append(b)
        beside[b].append(a)
    if any(len(both) != 2 for both in beside.values()):
        return None
    first = min(seats)
    order = [first, min(beside[first])]
    while len(order) < len(seats):
        a, b = beside[order[-1]]
        following = b if a == order[-2] else a
        if following == first:
            return None  # a smaller ring closed first
        order.append(following)
    return tuple(order)


def ring_groups(c: Constraints, possible: Sequence[SeatMask], order: Sequence[Seat]) -> list[int]:
    """How many deals are in each group when the cards in doubt form the ring ``order`` and ``c``
    has no "at least one" fact left to meet. Of the n cards between two neighbours, x are with the
    second; one group's x are the next group's less one, all the way round."""
    n = len(order)
    between = [0] * n
    place = {seat: i for i, seat in enumerate(order)}
    needs = [c.sizes[seat] for seat in order]
    for card in CARDS:
        a = [place[seat] for seat in seats_in(possible[card]) if seat in place]
        if len(a) == 1:
            needs[a[0]] -= 1
        elif a:
            low, high = sorted(a)
            between[high if (low, high) == (0, n - 1) else low] += 1
    # Seat i holds x[i - 1] of the cards before it and between[i] - x[i] of those after it.
    out: list[int] = []
    for start in range(between[0] + 1):
        x = [start]
        for i in range(1, n):
            x.append(between[i] + x[-1] - needs[i])
        # The first seat's hand comes out right too, since the hands and the cards add up alike.
        if all(0 <= x[i] <= between[i] for i in range(n)):
            ways = 1
            for i in range(n):
                ways *= comb(between[i], x[i])
            out.append(ways)
    return out


def listed(c: Constraints, possible: Sequence[SeatMask], limit: int) -> list[Placing] | None:
    """Every fitting deal, facts included, or None if there are more than ``limit``."""
    cards = in_doubt(possible)
    room = list(c.sizes)
    for card in CARDS:
        mask = possible[card]
        if mask.bit_count() == 1:
            room[seats_in(mask)[0]] -= 1
    where = {card: i for i, card in enumerate(cards)}
    # A fact still open is checked once its last card in doubt is placed.
    due: list[list[tuple[Seat, tuple[int, ...]]]] = [[] for _ in cards]
    for need in c.at_least_one:
        if any(possible[card] == 1 << need.seat for card in need.cards):
            continue
        places = tuple(where[card] for card in need.cards if card in where)
        if not places:
            return []
        due[max(places)].append((need.seat, places))
    choices = [seats_in(possible[card]) for card in cards]
    out: list[Placing] = []
    placed: list[Seat] = []

    def place() -> bool:
        i = len(placed)
        if i == len(cards):
            out.append(tuple(placed))
            return len(out) <= limit
        for seat in choices[i]:
            if not room[seat]:
                continue
            placed.append(seat)
            room[seat] -= 1
            met = all(any(placed[p] == who for p in places) for who, places in due[i])
            carry_on = place() if met else True
            room[seat] += 1
            placed.pop()
            if not carry_on:
                return False
        return True

    return out if place() else None


@dataclass(frozen=True, slots=True)
class Groups:
    """The deals of a position in the groups their steps join, largest first. ``cards``: the cards
    in doubt, which each deal places in order."""

    cards: tuple[Card, ...]
    parts: tuple[tuple[Placing, ...], ...]

    @property
    def split(self) -> bool:
        return len(self.parts) > 1


def groups(
    c: Constraints, possible: Sequence[SeatMask], limit: int, seats: Sequence[Seat] = SEATS
) -> Groups | None:
    """The groups by listing every deal, or None if there are more than ``limit``. ``seats``: the
    seats at the table, for games of fewer than six."""
    deals = listed(c, possible, limit)
    if deals is None:
        return None
    lead = list(range(len(deals)))

    def find(i: int) -> int:
        while lead[i] != i:
            lead[i] = lead[lead[i]]
            i = lead[i]
        return i

    for seat in seats:
        first: dict[int, int] = {}
        for i, deal in enumerate(deals):
            hand = sum(1 << k for k, holder in enumerate(deal) if holder == seat)
            j = first.setdefault(hand, i)
            if j != i:
                lead[find(i)] = find(j)
    parts: dict[int, list[Placing]] = {}
    for i, deal in enumerate(deals):
        parts.setdefault(find(i), []).append(deal)
    ordered = sorted(parts.values(), key=lambda part: (-len(part), part))
    return Groups(in_doubt(possible), tuple(tuple(part) for part in ordered))


@dataclass(frozen=True, slots=True)
class _Kind:
    """Cards in doubt that nothing tells apart: the seats they may be with, how many there are, and
    for each of those seats the open facts one of them would meet there, as a mask."""

    cards: tuple[Card, ...]
    seats: tuple[Seat, ...]
    meets: tuple[int, ...]


def _kinds(
    c: Constraints, possible: Sequence[SeatMask]
) -> tuple[list[_Kind], tuple[int, ...], int]:
    """The kinds, the places each seat has for them, and the mask of open facts. A set's kinds come
    together, and those no fact mentions last, so few facts are open at a time."""
    room = list(c.sizes)
    doubt = in_doubt(possible)
    for card in CARDS:
        if possible[card].bit_count() == 1:
            room[seats_in(possible[card])[0]] -= 1
    facts = [
        need
        for need in c.at_least_one
        if not any(possible[card] == 1 << need.seat for card in need.cards)
    ]
    alike: dict[tuple[bool, int, SeatMask, tuple[int, ...]], list[Card]] = {}
    for card in doubt:
        seats = seats_in(possible[card])
        meets = tuple(
            sum(1 << i for i, need in enumerate(facts) if need.seat == s and card in need.cards)
            for s in seats
        )
        free = not any(meets)
        alike.setdefault((free, 0 if free else set_of(card), possible[card], meets), []).append(
            card
        )
    kinds = [_Kind(tuple(cards), seats_in(key[2]), key[3]) for key, cards in sorted(alike.items())]
    return kinds, tuple(room), (1 << len(facts)) - 1


def shares(n: int, most: Sequence[int]) -> Iterator[tuple[int, ...]]:
    """Every way to share ``n`` cards among places that take at most ``most`` each."""
    if len(most) == 1:
        if n <= most[0]:
            yield (n,)
        return
    for first in range(min(n, most[0]) + 1):
        for rest in shares(n - first, most[1:]):
            yield (first, *rest)


def group_sizes(c: Constraints, possible: Sequence[SeatMask], limit: int) -> list[int] | None:
    """How many deals are in each group, largest first, as ``groups`` would list them; None if that
    needs more than ``limit`` steps.

    Two cards of one kind can trade places between two seats, which leaves four hands alone. So the
    deals that give every seat the same number of each kind are all joined, and two such classes are
    joined when some seat holds the same number of each kind in both. That leaves far fewer to list
    than the deals themselves, and is as exact."""
    kinds, room, full = _kinds(c, possible)
    if not kinds:
        return [1]
    # Forward, every (places left, facts met) and the shares on from it; then backward, how many
    # classes each can still finish, so that the walk through them meets no dead end.
    onward: list[
        dict[tuple[tuple[int, ...], int], list[tuple[tuple[int, ...], int, tuple[int, ...]]]]
    ]
    onward = [{} for _ in kinds]
    reached: set[tuple[tuple[int, ...], int]] = {(room, 0)}
    steps = 0
    for i, kind in enumerate(kinds):
        after: set[tuple[tuple[int, ...], int]] = set()
        for left, met in reached:
            options: list[tuple[tuple[int, ...], int, tuple[int, ...]]] = []
            for share in shares(len(kind.cards), [left[s] for s in kind.seats]):
                now, new = list(left), met
                for s, k, meets in zip(kind.seats, share, kind.meets, strict=True):
                    now[s] -= k
                    if k:
                        new |= meets
                options.append((tuple(now), new, share))
                steps += 1
            if steps > limit:
                return None
            onward[i][left, met] = options
            after.update((left, met) for left, met, _ in options)
        reached = after
    end = (tuple(0 for _ in room), full)
    alive: dict[tuple[tuple[int, ...], int], int] = {end: 1} if end in reached else {}
    counts: list[dict[tuple[tuple[int, ...], int], int]] = [alive]
    for table in reversed(onward):
        earlier: dict[tuple[tuple[int, ...], int], int] = {}
        for state, options in table.items():
            ways = sum(alive.get((left, met), 0) for left, met, _ in options)
            if ways:
                earlier[state] = ways
        alive = earlier
        counts.append(alive)
    counts.reverse()
    if counts[0].get((room, 0), 0) > limit:
        return None

    classes: list[tuple[tuple[int, ...], ...]] = []

    def walk(i: int, state: tuple[tuple[int, ...], int], chosen: list[tuple[int, ...]]) -> None:
        if i == len(kinds):
            classes.append(tuple(chosen))
            return
        for left, met, share in onward[i][state]:
            if (left, met) in counts[i + 1]:
                walk(i + 1, (left, met), [*chosen, share])

    if (room, 0) in counts[0]:
        walk(0, (room, 0), [])
    lead = list(range(len(classes)))

    def find(i: int) -> int:
        while lead[i] != i:
            lead[i] = lead[lead[i]]
            i = lead[i]
        return i

    for seat in range(len(room)):
        at = [(n, kind.seats.index(seat)) for n, kind in enumerate(kinds) if seat in kind.seats]
        first: dict[tuple[int, ...], int] = {}
        for i, chosen in enumerate(classes):
            j = first.setdefault(tuple(chosen[n][k] for n, k in at), i)
            if j != i:
                lead[find(i)] = find(j)
    sizes: dict[int, int] = {}
    for i, chosen in enumerate(classes):
        ways = 1
        for kind, share in zip(kinds, chosen, strict=True):
            ways *= factorial(len(kind.cards)) // prod(map(factorial, share))
        sizes[find(i)] = sizes.get(find(i), 0) + ways
    return sorted(sizes.values(), reverse=True)


def counted_set(c: Constraints, possible: Sequence[SeatMask], set_id: SetId) -> list[int] | None:
    """If what is known fixes how many of a set's cards each seat holds: the groups that set's cards
    alone fall into, largest first. None if it does not fix that, or the set was gone at the anchor.

    More than one group splits the whole position, whatever is open elsewhere: a seat with the same
    hand in two deals has the same cards of this set in both, so no step leads from one group to
    another. A fact is always about one set, and with the counts fixed the set's cards do not touch
    the other cards' places, so every placing that fits the set is part of some fitting deal.

    The count takes a seat's known cards of the set, and one more if a fact about it is still open.
    So no seat has more than one that is not known, and what its facts say of that card is already
    in ``possible``."""
    cards = set_cards(set_id)
    if not all(possible[card] for card in cards):
        return None
    counts = [0] * len(c.sizes)
    for card in cards:
        if possible[card].bit_count() == 1:
            counts[seats_in(possible[card])[0]] += 1
    for seat in {
        need.seat
        for need in c.at_least_one
        if set_of(need.cards[0]) == set_id
        and all(possible[card] != 1 << need.seat for card in need.cards)
    }:
        counts[seat] += 1
    if sum(counts) != len(cards):
        return None
    only = tuple(possible[card] if card in cards else 0 for card in CARDS)
    alone = replace(c, allowed=only, sizes=tuple(counts), at_least_one=())
    found = groups(alone, only, factorial(len(cards)), range(len(counts)))
    assert found is not None
    return [len(part) for part in found.parts]


def linked(c: Constraints, one: Sequence[Hand], other: Sequence[Hand]) -> bool:
    """Whether two fitting deals are joined by at most two steps: some seat holds the same hand in
    both, or some deal gives one seat its hand in ``one`` and another seat its hand in ``other``.
    False does not show that they are not joined."""
    if any(set(a) == set(b) for a, b in zip(one, other, strict=True)):
        return True
    for a in SEATS:
        for b in SEATS:
            mine, theirs = set(one[a]), set(other[b])
            if a == b or mine & theirs:
                continue
            allowed = tuple(
                1 << a if card in mine
                else 1 << b if card in theirs
                else mask & ~(1 << a | 1 << b)
                for card, mask in enumerate(c.allowed)
            )  # fmt: skip
            if any(c.allowed[card] and not allowed[card] for card in CARDS):
                continue
            try:
                solve(replace(c, allowed=allowed))
            except HistoryError:
                continue
            return True
    return False


def all_linked(c: Constraints, deals: Sequence[Sequence[Hand]]) -> bool:
    """Whether ``deals`` are all joined by steps found with ``linked``. True is certain for these
    deals and is evidence for the rest: if they were drawn at random, a second group with a share s
    of the deals would have been missed with chance (1 - s) to their number, at most."""
    joined, left = [deals[0]], list(deals[1:])
    while left:
        for i, deal in enumerate(left):
            if any(linked(c, deal, known) for known in reversed(joined)):
                joined.append(left.pop(i))
                break
        else:
            return False
    return True
