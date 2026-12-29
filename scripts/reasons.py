"""Why an ask could be known to miss, as statements for Z3 (LG21; docs/reasons.md).

    uv run python scripts/reasons.py check --games 40
    uv run python scripts/reasons.py find /tmp/reasons.jsonl --games 40
    uv run python scripts/reasons.py find /tmp/two.jsonl --games 150 \\
        --players forgets "one at a time"
    uv run python scripts/reasons.py table /tmp/reasons.jsonl /tmp/two.jsonl
    uv run python scripts/reasons.py plants --games 3
    uv run python scripts/reasons.py write --who B0 --seed 1 --ask 30 > ask.smt2

A certain miss is an ask whose asker could have worked out that it would not hit. ``statements``
writes down, in SMT-LIB, everything the asker was shown: what is on the screen now, which always
holds, and what each past event said, which holds only if the event is remembered. Z3 is then asked
whether the card could be with the player who was asked, if these events are remembered and no
others. It is written from the rules (docs/rules.md) and not from Layer 1.

``check`` holds the answers to Layer 1's: at every ask of some bot games, for that ask with the last
k events remembered, for every k, and for every other legal ask with all of them and with the last
one.

``find`` gives the reason for every certain miss: the smallest set of events that is enough. Where
several are as small, it takes the one whose oldest event is the most recent, then the next oldest,
and so on. Each is tested: with any one of its events forgotten, Z3 has to show a deal where the ask
hits, and that deal is held to the remembered events here. Where the sets smaller than the reason
are few enough (``SAMPLE``), every one of them is tried.

Two more kinds of player are made for this, since it is known what they get wrong. One is a B1 that
remembers 8 events. The other is a B1 that remembers everything and never puts two events together.
``table`` shows whether their reasons can be told apart. Asks where every legal ask was a certain
miss are counted, and then left out, since there was no better one to make.

``plants`` puts one mistake at a time in a copy of the statements, or in the search, and counts how
often the checks notice.

Bot games only, never a person's.
"""

import argparse
import json
import re
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from itertools import combinations
from math import comb
from pathlib import Path
from typing import Any, Final, Self, cast

from check_layer1 import actions_of

from fish_agents.b1 import b1, decide
from fish_agents.memory import FULL, Memory, MemorySetting, Remembering
from fish_agents.play import play_game
from fish_rules.cards import CARDS, SEATS, Card, Seat, set_cards, set_of
from fish_rules.codec import action_from_data
from fish_rules.deduce.history import AtLeastOne, Constraints, seat_mask
from fish_rules.deduce.solve import Deduction, deduce, solve
from fish_rules.engine import apply, legal_asks
from fish_rules.events import Action, Ask, AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.rng import SplitMix64
from fish_rules.state import State, new_game
from fish_rules.view import PlayerView, latest_event, project

FIRST_SEED: Final = 9 * 10**10
WHO: Final = ("random", "B0", "B1", "B2")
FORGETS: Final = "forgets"
"""A B1 that remembers the last 8 events, in seat 0 among five B1s that remember everything."""
ONE_AT_A_TIME: Final = "one at a time"
"""A B1 that remembers everything and never puts two events together, seated the same way."""
KEPT: Final = 8
SAMPLE: Final = 2_000
"""Every set smaller than a reason is tried where there are at most this many."""
MOST_TIES: Final = 200
"""Where more reasons than this are equally small, the search for more of them stops."""


@dataclass(frozen=True, slots=True)
class Moment:
    """Just before an ask: the state, the events so far, and the ask."""

    state: State
    events: tuple[Event, ...]
    ask: Ask


def by_itself(view: PlayerView, events: Sequence[Event]) -> Deduction:
    """What can be known from the screen and one event at a time: a seat is ruled out for a card if
    some event by itself rules it out. The example deal fits the screen and no more."""
    me = view.seat
    others = seat_mask([s for s in SEATS if s != me and view.hand_sizes[s]])
    in_play = tuple(view.scored_by[set_of(c)] is None for c in CARDS)
    screen = [0 if not in_play[c] else 1 << me if c in view.hand else others for c in CARDS]

    def solved(allowed: list[int], need: tuple[AtLeastOne, ...]) -> Deduction:
        return solve(Constraints(me, 0, view.hand_sizes, tuple(allowed), need,
                                 (None,) * len(CARDS), in_play))  # fmt: skip

    alone = solved(screen, ())
    holders = list(alone.holders)
    moved: set[Card] = set()  # since the event being looked at
    for event in reversed(events):
        if not isinstance(event, AskEvent) or not in_play[event.card]:
            continue
        allowed, card, asker = list(screen), event.card, event.asker
        if card not in moved:
            allowed[card] &= 1 << asker if event.success else ~(1 << asker | 1 << event.target)
        rest = tuple(c for c in set_cards(set_of(card)) if c != card)
        some = tuple(c for c in rest if allowed[c] >> asker & 1)
        need = () if asker == me or moved & set(rest) else (AtLeastOne(asker, some),)
        for c, mask in enumerate(solved(allowed, need).holders):
            holders[c] &= mask
        if event.success:
            moved.add(card)
    return replace(alone, holders=tuple(holders))


class OneAtATime:
    """B1's way of playing, given only what ``by_itself`` knows."""

    def act(self, view: PlayerView, memory: Memory, rng: SplitMix64) -> int:
        return decide(view, by_itself(view, memory.events), rng)


def played(who: str, seed: int) -> tuple[Action, ...]:
    if who in WHO:
        return actions_of(who, seed)
    first = b1(MemorySetting.last_k(KEPT)) if who == FORGETS else Remembering(OneAtATime(), FULL)
    record = play_game([first, *(b1(FULL) for _ in SEATS[1:])], seed)
    return tuple(action_from_data(a) for a in cast("list[dict[str, object]]", record["actions"]))


def asks_of(who: str, seed: int) -> Iterator[Moment]:
    """Every ask of a game, or seat 0's where that is the player of interest."""
    state, last = new_game(seed), None
    events: list[Event] = []
    for action in played(who, seed):
        if isinstance(action, Ask) and (who in WHO or action.seat == 0):
            yield Moment(state, tuple(events), action)
        state, records = apply(state, action)
        last = latest_event(records, last)
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]


def statements(moment: Moment) -> tuple[str, list[int]]:
    """What the asker was shown, in SMT-LIB, and how many times each card has moved.

    ``c7.2.4`` says that seat 4 held card 7 after its second move and before its third. ``e12`` says
    that event 12 is remembered. A card stays where it is until it moves, and that is free; where it
    was before a move and where it went are what the event says."""
    state, me = moment.state, moment.ask.seat
    moves = [0] * len(CARDS)
    said: list[str] = []

    def held(card: Card, seat: Seat) -> str:
        return f"c{card}.{moves[card]}.{seat}"

    for event in moment.events:
        shown: list[str] = []
        match event:
            case AskEvent():  # R.3.2, R.3.3
                asker, card = event.asker, event.card
                others = [c for c in set_cards(set_of(card)) if c != card]
                shown.append(f"(not {held(card, asker)})")
                shown.append(f"(or {' '.join(held(c, asker) for c in others)})")
                if event.success:
                    shown.append(held(card, event.target))
                    moves[card] += 1
                    shown.append(held(card, asker))
                else:
                    shown.append(f"(not {held(card, event.target)})")
            case CallEvent():  # R.2.3
                cards = set_cards(event.set_id)
                shown += [held(c, p) for c, p in zip(cards, event.holders, strict=True)]
            case ChoiceEvent():
                pass  # who takes the turn says nothing of where the cards are
        said.append(f"(assert (=> e{event.number} (and true {' '.join(shown)})))")

    lines = ["(set-option :produce-unsat-assumptions true)"]
    lines += [f"(declare-const e{event.number} Bool)" for event in moment.events]
    for card in CARDS:
        for move in range(moves[card] + 1):
            places = [f"c{card}.{move}.{seat}" for seat in SEATS]
            lines += [f"(declare-const {place} Bool)" for place in places]
            lines.append(f"(assert ((_ pbeq 1 1 1 1 1 1 1) {' '.join(places)}))")
    in_play = [c for c in CARDS if state.scored_by[set_of(c)] is None]
    lines.append("; the screen now: the asker's hand (R.2.1), and every hand size (R.2.2)")
    for card in in_play:
        mine = held(card, me)
        lines.append(f"(assert {mine if card in state.hands[me] else f'(not {mine})'})")
    ones = " ".join("1" for _ in in_play)
    for seat in SEATS:
        size = len(state.hands[seat])
        there = " ".join(held(card, seat) for card in in_play)
        lines.append(f"(assert ((_ pbeq {size} {ones}) {there}))")
    lines.append("; what each event said, if it is remembered")
    return "\n".join([*lines, *said]) + "\n", moves


type Mistake = Callable[[str], str]
MISTAKES: Final[dict[str, Mistake]] = {
    '"held another of its set" left out': lambda t: re.sub(r"\(or [^()]*\)", "", t),
    "a failed ask read as nothing": lambda t: re.sub(
        r"(\(assert \(=> e\d+ \(and true \(not [^()]+\) \(or [^()]*\)) \(not [^()]+\)", r"\1", t
    ),
    "the hand sizes left out": lambda t: re.sub(r"\(assert \(\(_ pbeq \d+( 1){7,}.*\n", "", t),
    "a moved card taken to be where it was": lambda t: re.sub(
        r"(?m)^\(assert \(=> .*$", lambda line: re.sub(r"(c\d+)\.\d+", r"\1.0", line[0]), t
    ),
}
"""Mistakes in the statements. Each changes their text."""


class Z3:
    """One run of Z3 on one moment."""

    def __init__(self, z3: str, moment: Moment, mistake: Mistake | None = None) -> None:
        self.text, self.moves = statements(moment)
        if mistake:
            self.text = mistake(self.text)
        self.process = subprocess.Popen([z3, "-in", "-smt2"], stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, text=True)  # fmt: skip
        self._say(self.text)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.process.kill()
        self.process.communicate()

    def _say(self, text: str) -> None:
        assert self.process.stdin
        self.process.stdin.write(text)

    def _hear(self) -> str:
        assert self.process.stdin
        assert self.process.stdout
        self.process.stdin.flush()
        return self.process.stdout.readline().strip()

    def misses(self, card: Card, target: Seat, remembered: Iterable[int]) -> bool:
        """Whether ``target`` cannot hold ``card``, if these events are remembered."""
        known = " ".join(f"e{number}" for number in remembered)
        self._say(f"(check-sat-assuming (c{card}.{self.moves[card]}.{target} {known}))\n")
        answer = self._hear()
        if answer not in ("sat", "unsat"):
            raise RuntimeError(f"Z3 said {answer!r}")
        return answer == "unsat"

    def first_answer(self) -> list[int]:
        """After "it could not": the remembered events that Z3 says it used."""
        self._say("(get-unsat-assumptions)\n")
        return [int(number) for number in re.findall(r"\be(\d+)\b", self._hear())]

    def deal(self) -> dict[tuple[int, int], Seat]:
        """After "it could hit": where each card was, for each number of moves it had made."""
        names = " ".join(
            f"c{card}.{move}.{seat}"
            for card in CARDS
            for move in range(self.moves[card] + 1)
            for seat in SEATS
        )
        self._say(f'(get-value ({names}))\n(echo "end")\n')
        lines: list[str] = []
        while (line := self._hear()) != "end":
            lines.append(line)
        true = re.findall(r"c(\d+)\.(\d+)\.(\d+) true", " ".join(lines))
        return {(int(card), int(move)): int(seat) for card, move, seat in true}


def agrees(moment: Moment, deal: dict[tuple[int, int], Seat], remembered: set[int]) -> bool:
    """Whether a deal fits the screen and what the remembered events said, worked out here."""
    state, me = moment.state, moment.ask.seat
    moves = [0] * len(CARDS)
    for event in moment.events:
        match event:
            case AskEvent():
                asker, card = event.asker, event.card
                before = {c: deal[c, moves[c]] for c in set_cards(set_of(card))}
                fits = before[card] != asker and asker in before.values()
                fits &= (before[card] == event.target) == event.success
                if event.success:
                    moves[card] += 1
                    fits &= deal[card, moves[card]] == asker
            case CallEvent():
                there = tuple(deal[c, moves[c]] for c in set_cards(event.set_id))
                fits = there == event.holders
            case ChoiceEvent():
                fits = True
        if event.number in remembered and not fits:
            return False
    now = {c: deal[c, moves[c]] for c in CARDS if state.scored_by[set_of(c)] is None}
    sizes = [list(now.values()).count(seat) for seat in SEATS]
    return (
        {c for c, seat in now.items() if seat == me} == set(state.hands[me])
        and sizes == [len(hand) for hand in state.hands]
        and now[moment.ask.card] == moment.ask.target
    )


def hitting(sets: Sequence[frozenset[int]], size: int) -> Iterator[frozenset[int]]:
    """Sets of at most ``size`` events with one from each of ``sets``. May repeat one."""

    def more(chosen: frozenset[int]) -> Iterator[frozenset[int]]:
        left = [s for s in sets if not s & chosen]
        if not left:
            yield chosen
        elif len(chosen) < size:
            for event in sorted(min(left, key=len), reverse=True):
                yield from more(chosen | {event})

    yield from more(frozenset())


@dataclass(frozen=True, slots=True)
class Smallest:
    """The reason for one certain miss, oldest event first."""

    events: tuple[int, ...]
    equally_small: int
    """How many sets of that size are enough, this one among them. Counted up to ``MOST_TIES``."""


def smallest(solver: Z3, card: Card, target: Seat, numbers: Sequence[int]) -> Smallest:
    """The smallest set of events that rules ``target`` out.

    Take any set that is not enough and add events for as long as it stays so. What is left over
    has to give at least one event to every reason. So a reason has an event from each such
    leftover, and the smallest sets that do are the only ones to try. A try that is not enough gives
    one leftover more."""
    leftovers: list[frozenset[int]] = []
    enough: set[frozenset[int]] = set()
    size = 0
    while len(enough) <= MOST_TIES:
        for tried in hitting(leftovers, size):
            if len(tried) < size or tried in enough:
                continue
            if solver.misses(card, target, tried):
                enough.add(tried)
                if len(enough) > MOST_TIES:
                    break
                continue
            grown = set(tried)
            for event in reversed(numbers):
                if event not in grown and not solver.misses(card, target, grown | {event}):
                    grown.add(event)
            leftovers.append(frozenset(numbers) - grown)
            break
        else:
            if enough:
                break
            size += 1
    return Smallest(max(tuple(sorted(one)) for one in enough), len(enough))


@dataclass(frozen=True, slots=True)
class Reason:
    """One certain miss and why it was one. Ages are in events: the most recent event is 1."""

    who: str
    seed: int
    ask: int
    asker: Seat
    target: Seat
    card: Card
    forced: bool
    """Every legal ask was a certain miss."""
    cards_left: int
    events_so_far: int
    reason: tuple[int, ...]
    kinds: tuple[str, ...]
    ages: tuple[int, ...]
    equally_small: int
    shortest_memory: int
    """The fewest most recent events that are enough, all of them together (Layer 1)."""
    smaller_tried: int
    """How many smaller sets were tried one by one, or 0 if they are too many."""
    seconds: float


def kind(event: Event) -> str:
    match event:
        case AskEvent():
            return "hit" if event.success else "miss"
        case CallEvent():
            return "call"
        case _:
            return "choice"


def reason_for(z3: str, who: str, seed: int, number: int, moment: Moment) -> Reason | None:
    """The reason for an ask, tested, or None if it was not a certain miss."""
    state, events, ask = moment.state, moment.events, moment.ask
    view = project(state, ask.seat, events[-1] if events else None)
    holders = deduce(view, events).holders
    if holders[ask.card] >> ask.target & 1:
        return None
    legal = legal_asks(ask.seat, state.hands[ask.seat], view.hand_sizes)
    began = time.perf_counter()
    numbers = [e.number for e in events]
    with Z3(z3, moment) as solver:
        found = smallest(solver, ask.card, ask.target, numbers)
        seconds = time.perf_counter() - began
        for event in found.events:
            rest = set(found.events) - {event}
            if solver.misses(ask.card, ask.target, rest) or not agrees(moment, solver.deal(), rest):
                raise AssertionError(f"{who} {seed}, ask {number}: event {event} is not needed")
        size = len(found.events)
        tried = sum(comb(len(numbers), n) for n in range(size))
        if tried <= SAMPLE:
            for n in range(size):
                for less in combinations(numbers, n):
                    if solver.misses(ask.card, ask.target, less):
                        raise AssertionError(f"{who} {seed}, ask {number}: {less} is enough")

    def known(kept: int) -> bool:
        recent = events[len(events) - kept :]
        return not deduce(view, recent).holders[ask.card] >> ask.target & 1

    by_number = {e.number: e for e in events}
    return Reason(
        who=who, seed=seed, ask=number, asker=ask.seat, target=ask.target, card=ask.card,
        forced=all(not holders[one.card] >> one.target & 1 for one in legal),
        cards_left=sum(view.hand_sizes), events_so_far=len(events), reason=found.events,
        kinds=tuple(kind(by_number[n]) for n in found.events),
        ages=tuple(numbers[-1] + 1 - n for n in found.events),
        equally_small=found.equally_small,
        shortest_memory=next(k for k in range(len(events) + 1) if known(k)),
        smaller_tried=tried if tried <= SAMPLE else 0, seconds=round(seconds, 2),
    )  # fmt: skip


def reasons_of(z3: str, who: str, seed: int) -> list[Reason]:
    found = (reason_for(z3, who, seed, i, m) for i, m in enumerate(asks_of(who, seed)))
    return [one for one in found if one]


def find(z3: str, out: Path, games: int, workers: int, players: Sequence[str]) -> None:
    """Writes the reasons game by game, so that a run that is stopped keeps what it has."""
    jobs = [(who, FIRST_SEED + n) for n in range(games) for who in players]
    rows: list[Reason] = []
    with out.open("w", encoding="utf-8") as file, ProcessPoolExecutor(workers) as pool:
        for got in pool.map(reasons_of, [z3] * len(jobs), *zip(*jobs, strict=True)):
            rows += got
            file.writelines(json.dumps(asdict(one)) + "\n" for one in got)
            file.flush()
    print(f"{len(rows):,} certain misses, each with a reason that needs all its events; "
          f"{sum(r.smaller_tried > 0 for r in rows):,} with every smaller set tried")  # fmt: skip


def table(files: Sequence[Path]) -> None:
    rows = [json.loads(line) for file in files for line in file.read_text("utf-8").splitlines()]
    kinds = [who for who in (*WHO, FORGETS, ONE_AT_A_TIME) if any(r["who"] == who for r in rows)]

    def middle(numbers: list[int]) -> str:
        low, half, high = (sorted(numbers)[len(numbers) * q // 4] for q in (1, 2, 3))
        return f"{half} ({low} to {high})"

    print("| Players | Certain misses | Forced | 1 event | 2 | 3 | 4 or more | Oldest event, ago "
          "| Shortest memory that is enough | ... of 8 or less |\n|" + "---|" * 10)  # fmt: skip
    free: dict[str, list[dict[str, Any]]] = {}
    for who in kinds:
        mine = [r for r in rows if r["who"] == who]
        free[who] = [r for r in mine if not r["forced"]]
        cells = [who, f"{len(mine):,}", f"{len(mine) - len(free[who]):,}"]
        if free[who]:
            size = Counter(min(len(r["reason"]), 4) for r in free[who])
            cells += [f"{size[n]:,} ({size[n] / len(free[who]):.0%})" for n in (1, 2, 3, 4)]
            memory = [r["shortest_memory"] for r in free[who]]
            cells += [middle([max(r["ages"]) for r in free[who]]), middle(memory)]
            cells.append(f"{sum(m <= KEPT for m in memory):,}")
        print("| " + " | ".join([*cells, *("" for _ in range(10 - len(cells)))]) + " |")
    print("\n| Cards left | " + " | ".join(f"{w}: misses, with 1 event" for w in kinds if free[w])
          + " |\n|---|" + "---|" * sum(bool(free[w]) for w in kinds))  # fmt: skip
    for low, high in ((37, 54), (19, 36), (1, 18)):
        cells = [f"{high} to {low}"]
        for who in kinds:
            if free[who]:
                here = [r for r in free[who] if low <= r["cards_left"] <= high]
                one = sum(len(r["reason"]) == 1 for r in here)
                cells.append(f"{len(here):,}, {one / len(here):.0%}" if here else "0")
        print("| " + " | ".join(cells) + " |")


def compare(z3: str, moment: Moment) -> Counter[str]:
    """Z3 beside Layer 1 at one ask. Raises ``AssertionError`` at the first difference."""
    state, events, ask = moment.state, moment.events, moment.ask
    view = project(state, ask.seat, events[-1] if events else None)
    legal = legal_asks(ask.seat, state.hands[ask.seat], view.hand_sizes)
    count: Counter[str] = Counter(asks=1)
    with Z3(z3, moment) as solver:
        for kept in range(len(events) + 1):
            recent = events[len(events) - kept :]
            holders = deduce(view, recent).holders
            asked: Sequence[Ask] = legal if kept in (1, len(events)) else (ask,)
            for one in asked:
                ours = not holders[one.card] >> one.target & 1
                theirs = solver.misses(one.card, one.target, (e.number for e in recent))
                if ours != theirs:
                    raise AssertionError(f"{one}, last {kept} events: Layer 1 {ours}, Z3 {theirs}")
                count["questions"] += 1
                count["certain"] += ours
                if one == ask and kept == len(events):
                    count["certain misses made"] += ours
                if one == ask and kept == 1:
                    count["known from the last event"] += ours
    return count


def plants(z3: str, games: int) -> None:
    """How many asks show each mistake: a legal ask judged otherwise than Layer 1 judges it, with
    everything remembered or with the last event only."""
    noticed: Counter[str] = Counter()
    asks = misses = longer = 0
    for who in ("random", "B0"):
        for seed in range(FIRST_SEED, FIRST_SEED + games):
            for moment in asks_of(who, seed):
                asks += 1
                view = project(moment.state, moment.ask.seat,
                               moment.events[-1] if moment.events else None)  # fmt: skip
                legal = legal_asks(view.seat, view.hand, view.hand_sizes)
                memories = (moment.events, moment.events[-1:])
                right = [deduce(view, kept).holders for kept in memories]
                for name, mistake in MISTAKES.items():
                    with Z3(z3, moment, mistake) as solver:
                        noticed[name] += any(
                            solver.misses(one.card, one.target, (e.number for e in kept))
                            == bool(holders[one.card] >> one.target & 1)
                            for kept, holders in zip(memories, right, strict=True)
                            for one in legal
                        )
                ask = moment.ask
                numbers = [e.number for e in moment.events]
                with Z3(z3, moment) as solver:
                    if solver.misses(ask.card, ask.target, numbers):
                        misses += 1
                        first = solver.first_answer()
                        found = smallest(solver, ask.card, ask.target, numbers)
                        longer += len(first) > len(found.events)
    print("| Mistake | Noticed at |\n|---|---|")
    for name in MISTAKES:
        print(f"| {name} | {noticed[name]:,} of {asks:,} asks |")
    print(f"| Z3's first answer taken as the smallest | {longer:,} of {misses:,} certain misses |")
    if min(*noticed.values(), longer) == 0 or len(noticed) < len(MISTAKES):
        raise SystemExit("a mistake was not noticed")


def one_game(z3: str, who: str, seed: int) -> Counter[str]:
    out: Counter[str] = Counter(games=1)
    for i, moment in enumerate(asks_of(who, seed)):
        try:
            out += compare(z3, moment)
        except AssertionError as wrong:
            raise AssertionError(f"{who} {seed}, ask {i}: {wrong}") from wrong
    return out


def check(z3: str, games: int, workers: int) -> None:
    jobs = [(who, FIRST_SEED + n) for n in range(games) for who in WHO]
    columns = ("games", "asks", "certain misses made", "known from the last event", "questions",
               "certain")  # fmt: skip
    totals = {who: Counter[str]() for who in WHO}
    began = time.perf_counter()
    with ProcessPoolExecutor(workers) as pool:
        done = pool.map(one_game, [z3] * len(jobs), *zip(*jobs, strict=True))
        for (who, _), count in zip(jobs, done, strict=True):
            totals[who] += count
    print(f"| Players | {' | '.join(columns)} |\n|{'---|' * (len(columns) + 1)}")
    for who, count in totals.items():
        print(f"| {who} | {' | '.join(f'{count[c]:,}' for c in columns)} |")
    print(f"Z3 and Layer 1 agree at every question. {time.perf_counter() - began:.0f} s")


def main() -> None:
    parser = argparse.ArgumentParser(description="Why an ask could be known to miss (LG21).")
    parser.add_argument("step", choices=("check", "find", "table", "plants", "write"))
    parser.add_argument(
        "files", type=Path, nargs="*", help="where find writes, or what table reads"
    )
    parser.add_argument("--z3", default="z3")
    parser.add_argument("--games", type=int, default=5, help="games of each kind of player")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--players", nargs="+", choices=(*WHO, FORGETS, ONE_AT_A_TIME), default=WHO)
    parser.add_argument("--who", choices=WHO, default="B0")
    parser.add_argument("--seed", type=int, default=FIRST_SEED)
    parser.add_argument("--ask", type=int, default=0, help="which ask of the game, from 0")
    args = parser.parse_args()
    if args.step == "check":
        check(args.z3, args.games, args.workers)
        return
    if args.step == "find":
        if len(args.files) != 1:
            parser.error("find needs one file to write")
        find(args.z3, args.files[0], args.games, args.workers, args.players)
        return
    if args.step == "plants":
        plants(args.z3, args.games)
        return
    if args.step == "table":
        table(args.files)
        return
    moment = list(asks_of(args.who, args.seed))[args.ask]
    text, moves = statements(moment)
    card, target = moment.ask.card, moment.ask.target
    sys.stdout.write(f"; {args.who} {args.seed}, ask {args.ask}: seat {moment.ask.seat} asks seat "
                     f"{target} for card {card}\n{text}; could it hit?\n"
                     f"(check-sat-assuming (c{card}.{moves[card]}.{target} "
                     f"{' '.join(f'e{e.number}' for e in moment.events)}))\n")  # fmt: skip


if __name__ == "__main__":
    main()
