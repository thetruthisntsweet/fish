"""A miniature Fish as a tree of public histories, for ``fish_research.teams`` to solve (GT2).

``tree(m)`` lists every public history of a miniature with the deals that fit it. A player's type is
the hand it was dealt: with the public history, that gives the hand it holds now.

**One history of each kind.** Shuffling the sets, or the cards within a set, changes nothing in the
rules (docs/symmetry.md). So the cards are renamed in the order they are first mentioned, and
histories that become the same are kept once. With one set and no calls before the run-out, seats of
a team are interchangeable too, and are renamed the same way.

**What the engine settles by votes and seeds** (docs/rules.md) is simplified here:

- who may call in a window: the player whose turn it is has the first chance, then the seats
  alternate between the teams, as in R.8.1, whose order is drawn by lot;
- who takes the turn after a call: the caller chooses if its team scored (R.5.2), and otherwise the
  scoring team's first seat, in place of the vote;
- who calls in a run-out: each seat of the team is equally likely, as the seed makes it (R.6.2).
  No miniature solved here reaches a run-out with more than one set in play, and ``tree`` refuses
  a game that does.
"""

from collections.abc import Iterator, Mapping
from enum import StrEnum
from itertools import combinations, product
from typing import Final

from fish_research.mini import (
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
from fish_research.teams import End, Game, Link, Node, Option, Relabel

type Event = tuple[str | int | bool | tuple[int, ...], ...]
type Events = tuple[Event, ...]
type Names = tuple[tuple[int, ...], tuple[int, ...]]
"""New names for the cards, and for the seats."""
type Way = tuple[Event, int, list[tuple[int, Names, float]]]
"""An action, the types that may take it, and the nodes it can lead to."""


class Calls(StrEnum):
    """Which calls a player may make before a run-out."""

    ALL = "all"
    SENSIBLE = "sensible"
    """Those that agree with the caller's own hand. Any other is sure to be wrong."""
    NONE = "none"
    """Only with one set: while both teams hold cards, every call of it is wrong and loses the
    game, so no plan is better for having it."""


class Misses(StrEnum):
    """What a team may do with a **certain miss**: an ask that cannot hit in any deal that fits the
    asker's own hand and what is public. Where a player has no other ask, it may always make one,
    and that does not count as one here."""

    FREE = "free"
    BANNED = "banned"
    MUTED = "muted"
    """Allowed, but all that is seen is that it was a certain miss, and who was asked. The card is
    not, so it can say nothing beyond the choice to pass the turn."""


MUTE: Final = -1
"""In place of the card in a muted certain miss."""


def _names(m: Mini, events: Events, *, seats_too: bool) -> Names:
    """Names in the order of first mention, and the rest in their old order."""
    g = m.shape
    sets: list[int] = []
    cards: dict[int, list[int]] = {s: [] for s in range(g.sets)}
    seats: list[list[int]] = [[0], []] if seats_too else [[], []]

    def mention(card: int) -> None:
        set_id = card // g.set_size
        if set_id not in sets:
            sets.append(set_id)
        if card not in cards[set_id]:
            cards[set_id].append(card)

    for event in events:
        if event[0] in ("ask", "note"):
            _, target, card, _ = event
            assert isinstance(target, int)
            assert isinstance(card, int)
            if card != MUTE:
                mention(card)
            if seats_too and target not in seats[team(g, target)]:
                seats[team(g, target)].append(target)
        elif event[0] == "call":
            _, _, set_id, named, holders = event
            assert isinstance(set_id, int)
            assert isinstance(named, tuple)
            assert isinstance(holders, tuple)
            rows = sorted(zip(named, holders, cards_of(g, set_id), strict=True))
            for _, _, card in rows:
                mention(card)
    sets += [s for s in range(g.sets) if s not in sets]
    new_cards = [0] * (g.sets * g.set_size)
    for i, set_id in enumerate(sets):
        order = cards[set_id] + [c for c in cards_of(g, set_id) if c not in cards[set_id]]
        for j, card in enumerate(order):
            new_cards[card] = i * g.set_size + j
    new_seats = [0] * g.seats
    for side in (0, 1):
        own = [s for s in range(g.seats) if team(g, s) == side]
        order = seats[side] + [s for s in own if s not in seats[side]]
        for seat, name in zip(order, own, strict=True):
            new_seats[seat] = name
    return tuple(new_cards), tuple(new_seats)


def rename_event(m: Mini, event: Event, names: Names) -> Event:
    """What happened, in the new names."""
    cards, seats = names
    if event[0] in ("ask", "note"):
        _, target, card, hit = event
        assert isinstance(target, int)
        assert isinstance(card, int)
        return (event[0], seats[target], card if card == MUTE else cards[card], hit)
    if event[0] == "call":
        _, caller, set_id, named, holders = event
        assert isinstance(caller, int)
        assert isinstance(set_id, int)
        assert isinstance(named, tuple)
        assert isinstance(holders, tuple)
        rows = sorted(
            (cards[c], seats[a], seats[b])
            for c, a, b in zip(cards_of(m.shape, set_id), named, holders, strict=True)
        )
        new = rows[0][0] // m.shape.set_size
        return ("call", seats[caller], new, tuple(r[1] for r in rows), tuple(r[2] for r in rows))
    if event[0] == "turn":
        assert isinstance(event[1], int)
        return (event[0], seats[event[1]])
    return event


def _rename_place(place: Place, names: Names) -> Place:
    cards, seats = names
    out: list[int | None] = [None] * len(place)
    for card, holder in enumerate(place):
        out[cards[card]] = None if holder is None else seats[holder]
    return tuple(out)


def _rename_table(m: Mini, t: Table, names: Names) -> Table:
    scored: list[int | None] = [None] * m.shape.sets
    for set_id, side in enumerate(t.scored):
        scored[names[0][set_id * m.shape.set_size] // m.shape.set_size] = side
    turn = None if t.turn is None else names[1][t.turn]
    return Table(_rename_place(t.place, names), tuple(scored), turn, t.stage, t.side, t.asks)


def _swaps(m: Mini, *, seats_too: bool) -> Iterator[Names]:
    """Renamings that generate every shuffle: of two cards of a set, two neighbouring sets, or two
    seats of a team. Seat 0 keeps its name, since it is the one that moves first."""
    g = m.shape
    cards, seats = tuple(range(g.sets * g.set_size)), tuple(range(g.seats))

    def swap(of: tuple[int, ...], a: int, b: int) -> tuple[int, ...]:
        return tuple(b if x == a else a if x == b else x for x in of)

    for a, b in combinations(cards, 2):
        if a // g.set_size == b // g.set_size:
            yield swap(cards, a, b), seats
    for a in range(g.sets - 1):
        both = cards
        for x, y in zip(cards_of(g, a), cards_of(g, a + 1), strict=True):
            both = swap(both, x, y)
        yield both, seats
    if seats_too:
        for a, b in combinations(seats[1:], 2):
            if team(g, a) == team(g, b):
                yield cards, swap(seats, a, b)


def polled(m: Mini, turn: int) -> tuple[int, ...]:
    """The order in which seats may call in a window, from the player whose turn it is."""
    n = m.shape.team
    first, second = (turn // n) * n, (1 - turn // n) * n
    return tuple(seat for i in range(n) for seat in (first + (turn - first + i) % n, second + i))


def tree(
    m: Mini,
    calls: Calls = Calls.SENSIBLE,
    misses: tuple[Misses, Misses] = (Misses.FREE, Misses.FREE),
    *,
    prize: tuple[float, float] = (0.0, 0.0),
    record: bool = False,
    fold: bool = True,
) -> Game:
    """The miniature from seat 0's turn, over every deal. ``misses``: the rule for each team.
    ``prize``: what team 0 is paid, on top of the game, for each certain miss team 0 and team 1
    make. ``record``: end every ask in a note as well, worth nothing, so that a plan's reach says
    who asks for what (``fish_research.misses``). Without ``fold``, every history is kept apart."""
    g = m.shape
    if calls is Calls.NONE and g.sets > 1:
        raise ValueError("only with one set are calls before the run-out sure to lose")
    seats_too = calls is Calls.NONE
    swaps = list(_swaps(m, seats_too=seats_too)) if fold else []
    window = m.anyone and calls is not Calls.NONE
    plain = tuple(range(g.sets * g.set_size)), tuple(range(g.seats))
    every = list(deals(g))
    chance = 1 / len(every)

    ids: dict[Events, int] = {(): 0}
    todo: list[tuple[Events, dict[Place, Table]]] = [
        ((), {place: start(m, place, 0) for place in every})
    ]
    kept: list[tuple[list[tuple[int, ...]], ...]] = []  # each node's hands, by seat
    acted: list[frozenset[int]] = [frozenset()]
    nodes: list[Node] = []
    raw: list[tuple[int | None, list[Way], End | None]] = []
    notes: dict[int, float] = {}  # nodes that only pay for the ask before them, and how much

    def hands(fits: dict[Place, Table]) -> tuple[list[tuple[int, ...]], ...]:
        return tuple(sorted({hand(place, s) for place in fits}) for s in range(g.seats))

    def follow(
        events: Events, event: Event, fits: dict[Place, Table], done: frozenset[int]
    ) -> tuple[int, Names] | None:
        """The node after ``event``, or None if every way on from here is worth nothing."""
        t = next(iter(fits.values()))
        if t.stage is Stage.OVER and winner(m, t) is None:
            return None
        events = (*events, event)
        names = _names(m, events, seats_too=seats_too) if fold else plain
        key = tuple(rename_event(m, e, names) for e in events)
        if key not in ids:
            ids[key] = len(todo)
            todo.append(
                (
                    key,
                    {_rename_place(p, names): _rename_table(m, t, names) for p, t in fits.items()},
                )
            )
            acted.append(frozenset(names[1][s] for s in done))
        return ids[key], names

    def options(
        events: Events,
        fits: dict[Place, Table],
        done: frozenset[int],
        ways: dict[Event, dict[Place, tuple[Event, Table]]],
        mover: int,
        types: list[tuple[int, ...]],
    ) -> list[Way]:
        """An option for each way to act, split by what it shows."""
        out: list[Way] = []
        for label, results in ways.items():
            shown: dict[Event, dict[Place, Table]] = {}
            legal = 0
            for place, (event, after) in results.items():
                shown.setdefault(event, {})[place] = after
                legal |= 1 << types.index(hand(place, mover))
            links = [follow(events, e, then, done | {mover}) for e, then in shown.items()]
            out.append((label, legal, [(*link, 1.0) for link in links if link is not None]))
        return out

    def note(
        events: Events, label: Event, fits: dict[Place, Table], done: frozenset[int], pays: float
    ) -> tuple[int, Names, float]:
        """An end reached as well as what follows an ask, by the deals in ``fits``."""
        _, target, card = label
        event: Event = ("note", target, card, "prize" if pays else "record")
        names = _names(m, (*events, event), seats_too=seats_too) if fold else plain
        key = tuple(rename_event(m, e, names) for e in (*events, event))
        if key not in ids:
            ids[key] = len(todo)
            notes[len(todo)] = pays
            renamed = {_rename_place(p, names): _rename_table(m, u, names) for p, u in fits.items()}
            todo.append((key, renamed))
            acted.append(frozenset(names[1][s] for s in done))
        return ids[key], names, 1.0

    def calling(
        fits: dict[Place, Table], caller: int, ways: dict[Event, dict[Place, tuple[Event, Table]]]
    ) -> None:
        side = [s for s in range(g.seats) if team(g, s) == team(g, caller)]
        everything = list(product(side, repeat=g.set_size))
        for place, t in fits.items():
            for set_id in range(g.sets):
                if t.scored[set_id] is not None:
                    continue
                choice = everything
                if calls is not Calls.ALL:
                    choice = sensible(m, t.place, caller, set_id)
                holders = tuple(-1 if h is None else h for h in t.place)
                holders = tuple(holders[c] for c in cards_of(g, set_id))
                for named in choice:
                    event: Event = ("call", caller, set_id, named, holders)
                    ways.setdefault(event[:4], {})[place] = (
                        event,
                        call(m, t, caller, set_id, named),
                    )

    at = 0
    while at < len(todo):
        events, fits = todo[at]
        done = acted[at]
        types = hands(fits)
        kept.append(types)
        t = next(iter(fits.values()))
        mover: int | None = None
        chosen: list[Way] = []
        end: End | None = None
        last = t.stage is Stage.RUNOUT and t.scored.count(None) == 1
        if at in notes or t.stage is Stage.OVER or last:
            same: list[Relabel] = []
            for names in swaps:
                if tuple(rename_event(m, e, names) for e in events) == events:
                    same.append(_relabel(types, types, names))
            rows = [tuple(h.index(hand(p, s)) for s, h in enumerate(types)) for p in fits]
            if at in notes:
                paid = notes[at] or 1.0
                pays = tuple((row, paid * chance) for row in rows)
                end = End(pays, tuple(same), record=notes[at] == 0)
            elif t.stage is Stage.OVER:
                pay = chance if winner(m, t) == 0 else -chance
                end = End(tuple((row, pay) for row in rows), tuple(same))
            else:
                assert t.side is not None
                good, bad = (_guess_worth(m, t, right=right) for right in (True, False))
                end = End(tuple((r, chance) for r in rows), tuple(same), t.side, good, bad)
        elif t.stage is Stage.RUNOUT:
            raise NotImplementedError("a run-out with more than one set in play")
        elif t.stage is Stage.CHOICE:
            caller = events[-1][1]
            assert isinstance(caller, int)
            assert t.side is not None
            mover = caller if team(g, caller) == t.side else t.side * g.team
            ways = {}
            for s in may_choose(m, t):
                event = ("turn", s)
                ways[event] = {p: (event, choose(m, u, s)) for p, u in fits.items()}
            chosen = options(events, fits, done, ways, mover, types[mover])
        else:
            assert t.turn is not None
            passes = 0
            while passes < len(events) and events[-1 - passes][0] == "pass":
                passes += 1
            ways = {}
            sure: dict[Event, dict[Place, Table]] = {}  # each certain miss, where it is one
            prized = prize[team(g, t.turn)]
            if window and passes < g.seats:
                mover = polled(m, t.turn)[passes]
                ways[("pass",)] = {p: (("pass",), u) for p, u in fits.items()}
                calling(fits, mover, ways)
            else:
                mover = t.turn
                rule = misses[team(g, mover)]
                live = _live(m, fits, mover)
                for place, u in fits.items():
                    some = live[hand(place, mover)]
                    for target, card in asks(m, u):
                        certain = bool(some) and (target, card) not in some
                        if certain and rule is Misses.BANNED:
                            continue
                        after, hit = ask(m, u, target, card)
                        shown = MUTE if certain and rule is Misses.MUTED else card
                        event = ("ask", target, shown, hit)
                        ways.setdefault(event[:3], {})[place] = (event, after)
                        if certain:
                            sure.setdefault(event[:3], {})[place] = u
                if calls is not Calls.NONE:
                    calling(fits, mover, ways)
            chosen = options(events, fits, done, ways, mover, types[mover])
            for label, _, links in chosen:
                if label[0] != "ask":
                    continue
                if prized and label in sure:
                    links.append(note(events, label, sure[label], done | {mover}, prized))
                if record:
                    made = {place: fits[place] for place in ways[label]}
                    links.append(note(events, label, made, done | {mover}, 0.0))
        raw.append((mover, chosen, end))
        at += 1

    for i, (mover, chosen, end) in enumerate(raw):
        nodes.append(
            Node(
                types=tuple(len(h) for h in kept[i]),
                acted=acted[i],
                seat=mover,
                options=tuple(
                    Option(
                        legal,
                        tuple(
                            Link(child, _relabel(kept[i], kept[child], names), p)
                            for child, names, p in links
                        ),
                        label,
                        ranked=label[:1] == ("ask",),
                    )
                    for label, legal, links in chosen
                ),
                end=end,
            )
        )
    sides = tuple(tuple(s for s in range(g.seats) if team(g, s) == side) for side in (0, 1))
    return Game((sides[0], sides[1]), tuple(nodes))


def _live(
    m: Mini, fits: Mapping[Place, Table], mover: int
) -> dict[tuple[int, ...], set[tuple[int, int]]]:
    """For each hand the player was dealt, the asks that could hit in some deal that fits."""
    out: dict[tuple[int, ...], set[tuple[int, int]]] = {}
    for place, t in fits.items():
        some = out.setdefault(hand(place, mover), set())
        some.update((target, card) for target, card in asks(m, t) if t.place[card] == target)
    return out


def _relabel(
    here: tuple[list[tuple[int, ...]], ...], there: tuple[list[tuple[int, ...]], ...], names: Names
) -> Relabel:
    cards, seats = names
    out: list[tuple[int, tuple[int, ...]]] = []
    for s, own in enumerate(here):
        index = {held: i for i, held in enumerate(there[seats[s]])}
        moved = (tuple(sorted(cards[c] for c in held)) for held in own)
        out.append((seats[s], tuple(index.get(held, -1) for held in moved)))
    return tuple(out)


def _guess_worth(m: Mini, t: Table, *, right: bool) -> float:
    """What the last call of a run-out is worth to the team making it."""
    g = m.shape
    assert t.side is not None
    set_id = t.scored.index(None)
    named = [t.place[c] for c in cards_of(g, set_id)]
    seats = [s for s in named if s is not None]
    if not right and g.team > 1:
        first = t.side * g.team
        seats[0] = first if seats[0] != first else first + 1
    won = winner(m, call(m, t, t.side * g.team, set_id, seats))
    return 0.0 if won is None else 1.0 if won == t.side else -1.0
