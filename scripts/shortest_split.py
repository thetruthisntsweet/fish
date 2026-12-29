"""How soon can full-size Fish split? The fewest asks from a deal, by a planner (LG25;
docs/common.md).

    uv run --with up-fast-downward python scripts/shortest_split.py twelve --deals 100 --workers 2

A game *splits* when everybody knows more than the public view says, and knows that everybody does
(docs/common.md §1). ``languages/pddl/fish.pddl`` says what an ask is and what it shows the table.
This script writes a deal as a problem, and Fast Downward looks for the fewest asks.

``twelve``: deals in which some set has one card in every hand. The goal is LG10's: every seat shown
to hold a card of the set, and each of its cards left with two seats, in one ring. The planner
proves its plan the shortest for that goal: it is given a count that never asks too much, how many
asks each card still needs.

It plans one deal, seed 0. **The others are the same but for names.** With one card of the set in
every hand, calling the seats of a team, the two teams and the six cards by other names turns any
such deal and first player into any other. So the plan is carried over by name to ``--deals`` deals,
with each of the six seats to begin. Each is played in the real engine from the real deal, and
``fish_research.common`` has to find the split after the last ask and none before it. ``--planned``
has the planner plan that many of the deals by itself as well, for up to a minute each.

``late``: the other deals. They cannot split early (docs/common.md), so the goal is a ring at the
end of the game. Seven sets are called first, two are left, and ``languages/pddl/endgame.pddl`` says
how the planner goes on. It tries which two sets are left and who has the turn, in a random order,
for up to ``--seconds`` each, and takes the first plan it finds. The whole game is then played in
the real engine, calls included, and ``fish_research.common`` says after which ask it first splits.
Nothing here is proved the shortest.

``endings``: can anything beat twelve? ``languages/rust/endings`` looks for endings of two sets
that cost ``--most`` asks or fewer, and for legal runs of asks to them, for ``--seconds`` with each
number of cards in doubt. Each run it finds is played in the real engine, after seven calls.

``rules``: random games of asks from ``--deals`` deals, in the engine and by what ``fish.pddl``
says, read by this script. The same asks must be legal, and the same cards moved, held and ruled
out.
"""

import argparse
import importlib.util
import multiprocessing as mp
import random
import re
import subprocess
import tempfile
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import partial
from itertools import combinations, count, islice, permutations, product
from pathlib import Path
from typing import Final

from fish_research.common import counted_set, group_sizes
from fish_rules.cards import (
    CARDS,
    SEATS,
    SETS,
    Card,
    Seat,
    SetId,
    deal,
    opponent_team,
    set_cards,
    set_of,
    team_of,
    team_seats,
)
from fish_rules.deduce.games import knowledge
from fish_rules.engine import apply, legal_actions
from fish_rules.events import Action, Ask, AskEvent, Assign, CloseWindow, Declare, OpenWindow, Vote
from fish_rules.state import Phase, State, new_game

PDDL: Final = Path(__file__).parents[1] / "languages/pddl"
LISTED: Final = 200_000
"""Steps allowed to list the deals of an ending."""
RUST: Final = Path(__file__).parents[1] / "languages/rust/endings/target/release/endings"
PLANNED: Final = 0
"""The seed the planner plans."""
RINGS: Final = tuple((0, *rest) for rest in permutations(range(1, 6)))
"""Every way round the six seats, both directions."""


def one_each(seed: int) -> list[SetId]:
    """The sets of which every hand is dealt one card."""
    hands = deal(seed)
    return [k for k in SETS if all(sum(set_of(c) == k for c in hand) == 1 for hand in hands)]


def problem(seed: int, first: Seat) -> str:
    """The deal of ``seed`` with ``first`` to begin, in PDDL."""
    hands = deal(seed)
    objects = [
        " ".join(f"s{s}" for s in SEATS) + " - seat",
        " ".join(f"c{c}" for c in CARDS) + " - card",
        " ".join(f"k{k}" for k in SETS) + " - kind",
        " ".join(f"w{w}" for w in range(len(RINGS))) + " - way",
    ]
    facts = [
        "(= (total-cost) 0)",
        f"(turn s{first})",
        *(f"(against s{a} s{b})" for a in SEATS for b in SEATS if team_of(a) != team_of(b)),
        *(f"(of c{c} k{set_of(c)})" for c in CARDS),
        *(f"(dealt s{s} c{c}) (holds s{s} c{c})" for s in SEATS for c in hands[s]),
        *(f"(each k{k})" for k in one_each(seed)),
        *(
            f"(next w{w} s{ring[i]} s{ring[(i + 1) % 6]})"
            for w, ring in enumerate(RINGS)
            for i in range(6)
        ),
    ]
    goal = " ".join(f"(left-two s{s})" for s in SEATS)
    return (
        "(define (problem deal) (:domain fish)\n(:objects "
        + "\n".join(objects)
        + ")\n(:init "
        + "\n".join(facts)
        + f")\n(:goal (and {goal}))\n(:metric minimize (total-cost)))\n"
    )


@dataclass(frozen=True, slots=True)
class Plan:
    asks: tuple[Ask, ...]
    at_least: int
    """What the planner's count says before the first ask: no plan is shorter."""


def variables(task: str) -> dict[str, int]:
    """Fast Downward's number for each fact of the translated task."""
    out: dict[str, int] = {}
    for block in task.split("begin_variable\n")[1:]:
        name, _, size, *values = block.split("\n")
        for value in values[: int(size)]:
            if value.startswith("Atom "):
                out[value.removeprefix("Atom ")] = int(name.removeprefix("var"))
    return out


def plan(planner: Path, seed: int, first: Seat, seconds: int | None = None) -> Plan | None:
    """The fewest asks from this deal, with this seat to begin; None if time runs out."""
    each = one_each(seed)
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        (folder / "deal.pddl").write_text(problem(seed, first), encoding="utf-8")
        driver = planner / "fast-downward.py"
        subprocess.run(
            ["python3", str(driver), "--translate", str(PDDL / "fish.pddl"), "deal.pddl"],
            cwd=folder,
            capture_output=True,
            check=True,
        )
        task = (folder / "output.sas").read_text(encoding="utf-8")
        number = variables(task)
        # For each seat: whether it is ticked off, and what its card has been ruled out for. An ask
        # is about one card, so it never counts for two seats, and the six counts may be added.
        counts = [
            [
                number[fact]
                for fact in (
                    f"left-two(s{s})",
                    *(
                        f"out(c{c}, s{u})"
                        for c in deal(seed)[s]
                        if set_of(c) in each
                        for u in SEATS
                    ),
                )
                if fact in number
            ]
            for s in SEATS
        ]
        patterns = ",".join(str(facts).replace(" ", "") for facts in counts)
        search = (
            f"let(h,cpdbs(patterns=manual_patterns([{patterns}])),"
            "eager(tiebreaking([sum([g(),h]),h,ff()]),reopen_closed=true,f_eval=sum([g(),h])))"
        )
        try:
            ran = subprocess.run(
                [str(planner / "builds/release/bin/downward"), "--search", search],
                input=task,
                cwd=folder,
                capture_output=True,
                text=True,
                check=False,
                timeout=seconds,
            )
        except subprocess.TimeoutExpired:
            return None
        if ran.returncode:
            raise RuntimeError(f"no plan for seed {seed}, seat {first}: {ran.stdout[-500:]}")
        steps = (folder / "sas_plan").read_text(encoding="utf-8")
    found = re.search(r"Initial heuristic value for cpdbs.*?: (\d+)", ran.stdout)
    assert found is not None
    moves = re.findall(r"^\((?:miss|hit) s(\d) s(\d) c(\d+) ", steps, flags=re.MULTILINE)
    return Plan(tuple(Ask(int(s), int(t), int(c)) for s, t, c in moves), int(found[1]))


def splits(seed: int, first: Seat, asks: Sequence[Ask]) -> list[bool]:
    """After each ask, played in the real engine: do one set's cards split the deals?"""
    dealt = replace(new_game(seed), current=first)
    state = dealt
    for ask in asks:
        state, records = apply(state, ask)
        assert any(isinstance(record, AskEvent) for record in records)
    out: list[bool] = []
    for known in list(knowledge(dealt, asks, None))[1:]:
        groups = [
            counted_set(known.constraints, known.anchor, k)
            for k in SETS
            if any(known.anchor[c].bit_count() > 1 for c in set_cards(k))
        ]
        out.append(any(sizes is not None and len(sizes) > 1 for sizes in groups))
    return out


def carried(asks: Sequence[Ask], seed: int, first: Seat) -> tuple[Ask, ...]:
    """The plan ``asks`` for one deal under the names that make it a plan for another."""
    old, new = asks[0].seat, first
    # Seats: the one who begins, the two after it in its team, then the other team from its start.
    order = [[(3 * team_of(s) + (s + i) % 3) for i in range(3)] for s in (old, new)]
    for seats in order:
        seats += [s for s in SEATS if team_of(s) != team_of(seats[0])]
    seat = dict(zip(*order, strict=True))
    before = {set_of(c): c for c in deal(PLANNED)[old]}[set_of(asks[0].card)]
    old_set, new_set = set_of(before), one_each(seed)[0]
    holder = {c: s for s in SEATS for c in deal(PLANNED)[s] if set_of(c) == old_set}
    held = {s: c for s in SEATS for c in deal(seed)[s] if set_of(c) == new_set}
    return tuple(Ask(seat[a.seat], seat[a.target], held[seat[holder[a.card]]]) for a in asks)


def good(seed: int, first: Seat, asks: Sequence[Ask]) -> bool:
    """Whether the engine allows the asks, and they split the deals with the last and not before."""
    after = splits(seed, first, asks)
    return after == [False] * (len(after) - 1) + [True]


def carries(asks: Sequence[Ask], start: tuple[int, Seat]) -> bool:
    return good(*start, carried(asks, *start))


def begins(seed: int) -> Seat:
    first = new_game(seed).current
    assert first is not None
    return first


# ---------------------------------------------------------------- the other deals


type Ending = tuple[tuple[SetId, SetId], Seat]
"""The two sets left, and who has the turn."""


def endings(seed: int) -> list[Ending]:
    """Every ending in which each seat still holds a card, in a random order."""
    hands = deal(seed)
    out = [
        (left, first)
        for left in combinations(SETS, 2)
        if all(any(set_of(c) in left for c in hand) for hand in hands)
        for first in SEATS
    ]
    random.Random(seed).shuffle(out)
    return out


def ending(seed: int, left: tuple[SetId, SetId], first: Seat) -> str:
    """The last two sets of this deal, in PDDL."""
    cards = [c for k in left for c in set_cards(k)]
    own = {c: s for s in SEATS for c in deal(seed)[s] if c in cards}
    objects = [
        " ".join(f"s{s}" for s in SEATS) + " - seat",
        " ".join(f"c{c}" for c in cards) + " - card",
        " ".join(f"k{k}" for k in left) + " - kind",
        " ".join(f"w{w}" for w in range(len(RINGS))) + " - way",
    ]
    facts = [
        "(= (total-cost) 0) (start)",
        f"(turn s{first})",
        *(f"(against s{a} s{b})" for a in SEATS for b in SEATS if team_of(a) != team_of(b)),
        *(f"(of c{c} k{set_of(c)})" for c in cards),
        *(f"(dealt s{s} c{c}) (holds s{s} c{c}) (double s{s} c{c})" for c, s in own.items()),
        *(
            f"(next w{w} s{ring[i]} s{ring[(i + 1) % 6]})"
            for w, ring in enumerate(RINGS)
            for i in range(6)
        ),
    ]
    goal = " ".join(f"(done c{c})" for c in cards)
    return (
        "(define (problem ending) (:domain endgame)\n(:objects "
        + "\n".join(objects)
        + ")\n(:init "
        + "\n".join(facts)
        + f")\n(:goal (and {goal}))\n(:metric minimize (total-cost)))\n"
    )


def asked(planner: Path, seconds: int, text: str) -> tuple[Ask, ...] | None:
    """Any plan for an ending, or None if there is none or time runs out."""
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        (folder / "ending.pddl").write_text(text, encoding="utf-8")
        subprocess.run(
            [
                *("python3", str(planner / "fast-downward.py"), "--alias", "lama-first"),
                *("--overall-time-limit", str(seconds)),
                *(str(PDDL / "endgame.pddl"), "ending.pddl"),
            ],
            cwd=folder,
            capture_output=True,
            check=False,
        )
        found = folder / "sas_plan"
        if not found.exists():
            return None
        steps = found.read_text(encoding="utf-8")
    moves = re.findall(r"^\((?:miss|hit) s(\d) s(\d) c(\d+) ", steps, flags=re.MULTILINE)
    return tuple(Ask(int(s), int(t), int(c)) for s, t, c in moves)


def called(dealt: State, left: tuple[SetId, SetId], first: Seat) -> tuple[Action, ...]:
    """The seven other sets, called one after another before any ask, all wrongly. They score four
    to three, the last for the team of ``first``, which votes to give it the turn."""
    state, actions = dealt, list[Action]()

    def act(action: Action) -> None:
        nonlocal state
        state, _ = apply(state, action)
        actions.append(action)

    gone = [k for k in SETS if k not in left]
    for n, set_id in enumerate(gone):
        scores = team_of(first) if n % 2 == 0 else opponent_team(team_of(first))
        caller, mates = team_seats(opponent_team(scores))[0], team_seats(opponent_team(scores))
        true = [state.holder(card) for card in set_cards(set_id)]
        named = next(names for names in product(mates, repeat=len(true)) if list(names) != true)
        act(OpenWindow())
        act(Declare(caller, set_id))
        act(CloseWindow())
        act(Assign(caller, named))
        assert state.choice is not None
        turn = first if n == len(gone) - 1 else state.choice.candidates[0]
        for voter in team_seats(scores):
            act(Vote(voter, turn))
    assert state.current == first
    return tuple(actions)


def splits_after(dealt: State, calls: Sequence[Action], asks: Sequence[Ask]) -> int | None:
    """The ask after which the deals first split, by listing them exactly; None if they never do."""
    state = dealt
    for action in (*calls, *asks):
        state, _ = apply(state, action)
    known = list(knowledge(dealt, (*calls, *asks), None))[-len(asks) :]
    for n, d in enumerate(known, 1):
        sizes = group_sizes(d.constraints, d.anchor, LISTED)
        if sizes is not None and len(sizes) > 1:
            return n
    return None


@dataclass(frozen=True, slots=True)
class Late:
    seed: int
    left: tuple[SetId, SetId]
    first: Seat
    asks: tuple[Ask, ...]
    tried: int


def late(planner: Path, seconds: int, most: int, seed: int) -> Late | None:
    """A game from this deal that splits late, cut off at the ask that splits it."""
    for tried, (left, first) in enumerate(endings(seed)[:most], 1):
        asks = asked(planner, seconds, ending(seed, left, first))
        if asks is None:
            continue
        last = splits_after(new_game(seed), called(new_game(seed), left, first), asks)
        if last is None:
            raise RuntimeError(f"seed {seed}, {left}, {first}: the engine sees no split")
        return Late(seed, left, first, asks[:last], tried)
    return None


# ---------------------------------------------------------------- can anything beat twelve?


SHAPES: Final = tuple((a, b) for a in range(3, 7) for b in range(1, a + 1) if a + b >= 7)
"""How many cards of each of the last two sets are in doubt."""


def around(holders: Sequence[Seat]) -> State:
    """A deal in which these seats hold the cards of sets 0 and 1, in order, and chance the rest."""
    hands = [[c for c, s in enumerate(holders) if s == seat] for seat in SEATS]
    rest = [c for c in CARDS if c >= len(holders)]
    random.Random("".join(map(str, holders))).shuffle(rest)
    for hand in hands:
        while len(hand) < len(CARDS) // len(SEATS):
            hand.append(rest.pop())
    return replace(new_game(0), hands=tuple(tuple(sorted(hand)) for hand in hands))


def dealt_one_each(game: str) -> bool:
    """Whether one of the two sets was dealt one card to each seat."""
    holders = game.split()[2]
    return any(len(set(half)) == len(SEATS) for half in (holders[:6], holders[6:]))


def ends(rust: Path, seconds: int, most: int, shape: tuple[int, int]) -> tuple[str, list[str]]:
    """What the Rust says of a shape, and each of its runs that splits in the real engine."""
    ran = subprocess.run(
        [str(rust), str(seconds), "1", str(most), *map(str, shape)],
        capture_output=True,
        text=True,
        check=True,
    )
    good: list[str] = []
    *lines, first, second = ran.stdout.splitlines()
    for line in lines:
        _, holders, *moves = line.split()
        dealt = around([int(s) for s in holders])
        asks = [Ask(*map(int, move.split("-"))) for move in moves]
        calls = called(dealt, (0, 1), asks[0].seat)
        last = splits_after(dealt, calls, asks)
        if last is not None:
            good.append(f"{last} asks: {holders} {' '.join(moves[:last])}")
    return f"{first}; {second}", good


# ---------------------------------------------------------------- the PDDL beside the engine


type Tree = str | list[Tree]
type Fact = tuple[str, ...]


def read(text: str) -> Tree:
    """A PDDL file as nested lists."""
    words = re.findall(r"[()]|[^\s()]+", re.sub(r";.*", "", text))
    stack: list[list[Tree]] = [[]]
    for word in words:
        if word == "(":
            stack.append([])
        elif word == ")":
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(word)
    return stack[0][0]


def action(name: str, part: str) -> list[tuple[bool, Fact]]:
    """What an action of fish.pddl needs or does: facts with ``?`` names, and whether they hold."""
    domain = read((PDDL / "fish.pddl").read_text(encoding="utf-8"))
    (body,) = [x for x in domain if isinstance(x, list) and x[:2] == [":action", name]]
    facts = body[body.index(part) + 1]
    out: list[tuple[bool, Fact]] = []
    for fact in facts[1:]:
        assert isinstance(fact, list)
        if fact[0] == "increase":
            continue
        true = fact[0] != "not"
        inner = fact if true else fact[1]
        assert isinstance(inner, list)
        out.append((true, tuple(str(word) for word in inner)))
    return out


def under(fact: Fact, names: dict[str, str]) -> Fact:
    return tuple(names.get(word, word) for word in fact)


def beside(seed: int, asks: int = 60) -> str | None:
    """A random game of asks from this deal, in the engine and in the PDDL side by side. After every
    ask the same asks are legal, and a card is held by a seat, has moved, and is ruled out for a
    seat in the one as in the other. Returns the first difference."""
    rng = random.Random(seed)
    hands = deal(seed)
    facts: set[Fact] = {("chosen",), ("turn", f"s{begins(seed)}")}
    facts |= {
        ("against", f"s{a}", f"s{b}") for a in SEATS for b in SEATS if team_of(a) != team_of(b)
    }
    facts |= {("of", f"c{c}", f"k{set_of(c)}") for c in CARDS}
    facts |= {("holds", f"s{s}", f"c{c}") for s in SEATS for c in hands[s]}
    needs = {name: action(name, ":precondition") for name in ("miss", "hit")}
    does = {name: action(name, ":effect") for name in ("miss", "hit")}
    state, asked_so_far = new_game(seed), list[Ask]()

    def allowed(s: Seat, t: Seat, c: Card) -> tuple[str, dict[str, str]] | None:
        for name, need in needs.items():
            for x in set_cards(set_of(c)):
                names: dict[str, str] = dict(
                    zip(
                        ("?s", "?t", "?c", "?x", "?k"),
                        (f"s{s}", f"s{t}", f"c{c}", f"c{x}", f"k{set_of(c)}"),
                        strict=True,
                    )
                )
                if all((under(fact, names) in facts) == true for true, fact in need):
                    return name, names
        return None

    for _ in range(asks):
        if state.phase is not Phase.TURN:
            break
        assert state.current is not None
        legal = {a for a in legal_actions(state, state.current) if isinstance(a, Ask)}
        ours = {Ask(s, t, c) for s in SEATS for t in SEATS for c in CARDS if allowed(s, t, c)}
        # The PDDL leaves out that the seat asked holds a card, and says so.
        ours = {a for a in ours if state.hands[a.target]}
        if legal != ours:
            return f"seed {seed}, after {len(asked_so_far)}: legal asks differ: {legal ^ ours}"
        if not legal:
            break
        ask = rng.choice(sorted(legal, key=lambda a: (a.target, a.card)))
        found = allowed(ask.seat, ask.target, ask.card)
        assert found is not None
        name, names = found
        gone = {under(fact, names) for true, fact in does[name] if not true}
        facts = (facts - gone) | {under(fact, names) for true, fact in does[name] if true}
        state, _ = apply(state, ask)
        asked_so_far.append(ask)
        *_, known = knowledge(new_game(seed), asked_so_far, None)
        for c in CARDS:
            moved = known.constraints.moved[c] is not None
            if moved != (("moved", f"c{c}") in facts):
                return f"seed {seed}, after {len(asked_so_far)}: has {c} moved?"
            if state.holder(c) != next(s for s in SEATS if ("holds", f"s{s}", f"c{c}") in facts):
                return f"seed {seed}, after {len(asked_so_far)}: who holds {c}?"
            seen = {s for s in SEATS if ("out", f"c{c}", f"s{s}") in facts}
            told = {s for s in SEATS if not known.constraints.allowed[c] >> s & 1}
            if not moved and seen != told:
                return (
                    f"seed {seed}, after {len(asked_so_far)}: {c} is ruled out for {seen}, {told}"
                )
    return None


def installed() -> Path:
    spec = importlib.util.find_spec("up_fast_downward")
    if spec is None or spec.origin is None:
        raise SystemExit("run this with: uv run --with up-fast-downward")
    return Path(spec.origin).parent / "downward"


def twelve(planner: Path, args: argparse.Namespace) -> int:
    first = plan(planner, PLANNED, begins(PLANNED))
    assert first is not None
    asks, wrong = first.asks, 0
    print(f"seed {PLANNED}: {len(asks)} asks, and no plan has fewer than {first.at_least}")
    print("; ".join(f"{a.seat} asks {a.target} for {a.card}" for a in asks))
    wrong += len(asks) != first.at_least or not good(PLANNED, begins(PLANNED), asks)

    seeds = list(islice((seed for seed in count() if one_each(seed)), args.deals))
    starts = [(seed, seat) for seed in seeds for seat in SEATS]
    with mp.get_context("spawn").Pool(args.workers) as pool:
        works = sum(pool.imap_unordered(partial(carries, asks), starts))
    wrong += len(starts) - works
    print(f"carried over to {len(starts)} starts, seeds {seeds[0]} to {seeds[-1]}: {works} work")

    late, least = 0, set[tuple[int, int]]()
    for seed in seeds[: args.planned]:
        own = plan(planner, seed, begins(seed), seconds=60)
        if own is None:
            late += 1
            continue
        least.add((len(own.asks), own.at_least))
        wrong += not good(seed, begins(seed), own.asks)
    if args.planned:
        print(
            f"planned by itself: {args.planned - late}, out of time: {late}; asks, least: {least}"
        )
    print(f"{wrong} wrong" if wrong else "PASS")
    return 1 if wrong else 0


def others(planner: Path, args: argparse.Namespace) -> int:
    seeds = list(islice((seed for seed in count() if not one_each(seed)), args.deals))
    found = 0
    with mp.get_context("spawn").Pool(args.workers) as pool:
        work = partial(late, planner, args.seconds, args.tries)
        for seed, game in zip(seeds, pool.imap(work, seeds), strict=True):
            if game is None:
                print(f"seed {seed}: none found in {args.tries} endings", flush=True)
                continue
            found += 1
            asks = " ".join(f"{a.seat}-{a.target}-{a.card}" for a in game.asks)
            print(
                f"seed {seed}: sets {game.left} left, {game.first} first: splits after "
                f"{len(game.asks)} asks (ending {game.tried}): {asks}",
                flush=True,
            )
    print(f"{found} of {len(seeds)} deals; the engine and EL1's code agree on each")
    return 0


def rules(args: argparse.Namespace) -> int:
    with mp.get_context("spawn").Pool(args.workers) as pool:
        faults = [fault for fault in pool.imap_unordered(beside, range(args.deals)) if fault]
    print("\n".join(faults[:5]))
    print(f"{args.deals} random games beside the engine: {len(faults)} differ")
    return 1 if faults else 0


def endings_left(args: argparse.Namespace) -> int:
    """Every shape of the last two sets, for ``--seconds`` each."""
    fewest = Counter[str]()
    with mp.get_context("spawn").Pool(args.workers) as pool:
        work = partial(ends, RUST, args.seconds, args.most)
        for said, good in pool.imap(work, SHAPES):
            print(said, flush=True)
            if good:
                others = sum(not dealt_one_each(game) for game in good)
                print(
                    f"    {len(good)} of them split in the real engine, {others} with no set dealt "
                    f"one each. One: {min(good, key=dealt_one_each)}",
                    flush=True,
                )
            fewest.update(game.split()[0] for game in good)
    print("games by asks: " + ", ".join(f"{n} in {k}" for k, n in sorted(fewest.items())))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="How soon full-size Fish can split.")
    parser.add_argument("what", choices=("twelve", "late", "endings", "rules"))
    parser.add_argument("--deals", type=int, default=100)
    parser.add_argument("--planned", type=int, default=0, help="twelve: deals planned by itself")
    parser.add_argument("--seconds", type=int, default=60, help="late, endings: for each one")
    parser.add_argument("--tries", type=int, default=12, help="late: endings for each deal")
    parser.add_argument("--most", type=int, default=12, help="endings: the most asks")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--planner", type=Path, help="Fast Downward's folder, if not installed")
    args = parser.parse_args()
    if args.what == "rules":
        return rules(args)
    if args.what == "endings":
        return endings_left(args)
    planner = args.planner or installed()
    return twelve(planner, args) if args.what == "twelve" else others(planner, args)


if __name__ == "__main__":
    raise SystemExit(main())
