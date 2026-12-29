"""The smallest position and game in which the public view is not common knowledge, by Alloy (LG10;
docs/common.md).

    uv run python scripts/smallest_split.py --alloy /path/to/org.alloytools.alloy.dist.jar

``languages/alloy/split.als`` says what a deal, an ask and a split are. This script writes out every
deal of a given size below it, puts one question at a time to Alloy 6.2, and compares the answer
with the one worked out by hand before (LG10's plan, §2). Alloy answers yes with an example, or no:
there is none of that size. The script fails if an answer is not the expected one.

``--long`` adds a game of eight cards whose split is no ring (about 9 minutes) and the game for six
players: that EL1's twelve asks split it, and that no eleven do. The last takes Alloy's solvers too
long. So Alloy writes it as one large formula, and CaDiCaL
looks for a way to satisfy it, which takes about a quarter of an hour. Run it with
``uv run --with python-sat``.
"""

import argparse
import importlib
import json
import random
import subprocess
import tempfile
import time
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Final, cast

from fish_research.common import groups
from fish_research.mini import Mini, ask, start
from fish_research.mini import asks as legal_asks
from fish_research.ring import possible
from fish_research.size import Shape
from fish_rules.cards import CARDS, SEATS
from fish_rules.deduce.history import AtLeastOne, Constraints

MODEL: Final = Path(__file__).parents[1] / "languages/alloy/split.als"

type Sizes = tuple[int, ...]
"""How many cards each seat holds."""


@dataclass(frozen=True, slots=True)
class Question:
    """``ask`` is a formula to satisfy, or with ``check`` the name of an assertion to break. Teams
    and sets of cards are found by Alloy, up to the numbers given; ``moments`` is one more than
    the asks."""

    words: str
    sizes: Sizes
    ask: str
    expected: bool
    teams: int = 1
    kinds: int = 1
    moments: str = "1"
    check: bool = False
    extra: str = ""
    hard: bool = False
    """Too much for Alloy's own solvers: CaDiCaL answers, without an example."""


def deals(sizes: Sizes) -> list[tuple[int, ...]]:
    """Every way to deal the cards with these hand sizes: who holds card 0, card 1, …"""
    seats = range(len(sizes))
    return [
        deal
        for deal in product(seats, repeat=sum(sizes))
        if all(deal.count(seat) == size for seat, size in zip(seats, sizes, strict=True))
    ]


def scope(sizes: Sizes) -> str:
    seats, cards, every = len(sizes), sum(sizes), len(deals(sizes))
    return f"for 0 but exactly {seats} Seat, exactly {cards} Card, exactly {every} Deal"


def world(sizes: Sizes) -> str:
    """The model, and every deal with these hand sizes."""
    seats, cards, every = len(sizes), sum(sizes), deals(sizes)

    def names(letter: str, count: int, sig: str) -> str:
        return f"one sig {', '.join(f'{letter}{i}' for i in range(count))} extends {sig} {{}}"

    table = " + ".join(
        f"D{i}->({' + '.join(f'C{card}->S{seat}' for card, seat in enumerate(deal))})"
        for i, deal in enumerate(every)
    )
    return "\n".join(
        [
            MODEL.read_text(encoding="utf-8"),
            names("S", seats, "Seat"),
            names("C", cards, "Card"),
            names("D", len(every), "Deal"),
            f"fun at: Deal -> Card -> Seat {{ {table} }}",
            "",
        ]
    )


def model(question: Question) -> str:
    """The model, every deal, and the question."""
    ask = question.ask if question.check else f"{{ {question.ask} }}"
    return "\n".join(
        [
            world(question.sizes),
            question.extra,
            f"{'check' if question.check else 'run'} {ask} {scope(question.sizes)}, "
            f"{question.teams} Team, {question.kinds} Kind, {question.moments} Moment, "
            "1 Game, 5 int",
            "",
        ]
    )


def run(alloy: Path, text: str, solver: str, folder: Path) -> Path:
    """Put ``text`` to Alloy. Returns the folder with what it wrote."""
    source, out = folder / "question.als", folder / "out"
    source.write_text(text, encoding="utf-8")
    ran = subprocess.run(
        [
            *("java", "-Xmx5g", "-Djava.awt.headless=true", "-jar", str(alloy), "exec", "-f"),
            *("-c", "*", "-t", "none", "-s", solver, "-o", str(out), str(source)),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if ran.returncode or not (out / "receipt.json").exists():
        raise RuntimeError(f"Alloy could not answer:\n{ran.stderr[-2000:]}")
    return out


def receipt(out: Path) -> dict[str, dict[str, list[dict[str, list[dict[str, object]]]]]]:
    """For each command Alloy ran, what it says of it: ``solution`` if it found any."""
    return json.loads((out / "receipt.json").read_text(encoding="utf-8"))["commands"]


def answer(alloy: Path, question: Question, solver: str) -> dict[str, object] | None:
    """Alloy's example, or None if there is none. For a ``hard`` question the example is empty."""
    with tempfile.TemporaryDirectory() as folder:
        out = run(alloy, model(question), "CNF" if question.hard else solver, Path(folder))
        if question.hard:
            (formula,) = out.glob("*.cnf")
            return {} if satisfiable(formula) else None
        (command,) = receipt(out).values()
    solutions = command.get("solution")
    return solutions[0]["instances"][0] if solutions else None


def satisfiable(formula: Path) -> bool:
    """What CaDiCaL says of a formula."""
    clauses = importlib.import_module("pysat.formula").CNF(from_file=str(formula)).clauses
    with importlib.import_module("pysat.solvers").Solver("cadical153", clauses) as solver:
        return bool(solver.solve())


def shapes(cards: int, seats: int) -> Iterator[Sizes]:
    """The ways to share out ``cards`` among ``seats``, largest hand first: the seats' names do not
    matter where nobody has moved."""
    for sizes in product(range(cards, -1, -1), repeat=seats):
        if sum(sizes) == cards and list(sizes) == sorted(sizes, reverse=True):
            yield sizes


type Asks = tuple[tuple[int, int, int], ...]
"""Who asks whom for which card."""


def example(found: dict[str, object]) -> Asks:
    """The asks of a game Alloy found."""
    atoms = cast(dict[str, dict[str, list[list[str]]]], found["values"])
    moment, asks = atoms["Game$0"]["start"][0][0], list[tuple[int, int, int]]()
    while atoms[moment].get("by"):
        by, of, what = (
            int(atoms[moment][field][0][0].split("$")[0][1:]) for field in ("by", "of", "what")
        )
        asks.append((by, of, what))
        moment = atoms[moment]["next"][0][0]
    return tuple(asks)


# ---------------------------------------------------------------- the same in Python


@dataclass(frozen=True, slots=True)
class Facts:
    """Public facts: for each card the seats it may be with, and who held at least one of which."""

    sizes: Sizes
    may: tuple[tuple[int, ...], ...]
    needs: tuple[tuple[int, tuple[int, ...]], ...]


def by_python(facts: Facts) -> list[int]:
    """The sizes of the groups ``fish_research.common`` finds, for cards of one set of six."""
    allowed = [sum(1 << s for s in seats) for seats in facts.may]
    masks = (*allowed, *[0] * (len(CARDS) - len(allowed)))
    seats = len(facts.sizes)
    c = Constraints(
        observer=None,
        start=0,
        sizes=(*facts.sizes, *[0] * (len(SEATS) - seats)),
        allowed=masks,
        at_least_one=tuple(AtLeastOne(seat, cards) for seat, cards in facts.needs),
        moved=(None,) * len(CARDS),
        in_play=tuple(mask > 0 for mask in masks),
    )
    fitting = possible(c)
    assert fitting is not None
    found = groups(c, fitting, 10**6, range(seats))
    assert found is not None
    return [len(part) for part in found.parts]


def made_up(rng: random.Random) -> Facts:
    """A small position. The masks come from two or three deals, which makes splits common."""
    sizes = rng.choice(((1, 1, 1), (2, 1, 1), (2, 2, 1), (1, 1, 1, 1), (2, 1, 1, 1)))
    some = rng.sample(deals(sizes), rng.randint(2, 3))
    may = tuple(tuple(sorted({deal[c] for deal in some})) for c in range(sum(sizes)))
    needs = [
        (deal_holder, tuple(sorted({card, *(c for c in range(len(may)) if rng.random() < 0.4)})))
        for card, deal_holder in enumerate(some[0])
        if rng.random() < 0.4
    ]
    return Facts(sizes, may, tuple(needs))


def judged(alloy: Path, solver: str, count: int) -> tuple[int, int, int]:
    """Alloy and Python on the same made-up positions: how many, how many split, and on how many
    they differ."""
    rng = random.Random(20261228)
    positions = [made_up(rng) for _ in range(count)]
    split = wrong = 0
    for sizes in sorted({p.sizes for p in positions}):
        mine = [p for p in positions if p.sizes == sizes]
        asks = list[str]()
        for n, p in enumerate(mine):
            may = " + ".join(f"C{c}->S{s}" for c, seats in enumerate(p.may) for s in seats)
            needs = "".join(
                f" and some d.at.S{seat} & ({' + '.join(f'C{c}' for c in cards)})"
                for seat, cards in p.needs
            )
            asks.append(
                f"run q{n} {{ some real: Deal, group: set Deal | "
                f"apart[{{ d: Deal | d.at in {may}{needs} }}, real, group] }} {scope(sizes)}, "
                "1 Team, 1 Kind, 1 Moment, 1 Game, 5 int"
            )
        with tempfile.TemporaryDirectory() as folder:
            said = receipt(run(alloy, world(sizes) + "\n".join(asks), solver, Path(folder)))
        for n, p in enumerate(mine):
            ours = len(by_python(p)) > 1
            split += ours
            wrong += ours != bool(said[f"q{n}"].get("solution"))
    return len(positions), split, wrong


def replayed(sizes: Sizes, set_size: int, moves: Asks) -> list[int]:
    """The groups left after these asks, all missed, by the engine for miniatures: every deal is
    played, and those in which each ask may be made and misses are joined hand by hand."""
    seats = len(sizes)
    shape = Shape(seats // 2, sum(sizes) // set_size, set_size, sum(sizes) // set_size)
    mini, fits = Mini(shape, limit=1_000), list[tuple[int, ...]]()
    for deal in deals(sizes):
        table = start(mini, deal, moves[0][0])
        for by, of, what in moves:
            if table.turn != by or (of, what) not in legal_asks(mini, table):
                break
            table, hit = ask(mini, table, of, what)
            if hit:
                break
        else:
            fits.append(deal)
    up = {deal: deal for deal in fits}

    def top(deal: tuple[int, ...]) -> tuple[int, ...]:
        while up[deal] != deal:
            deal = up[deal]
        return deal

    for seat in range(seats):
        first: dict[tuple[int, ...], tuple[int, ...]] = {}
        for deal in fits:
            hand = tuple(c for c, holder in enumerate(deal) if holder == seat)
            up[top(deal)] = top(first.setdefault(hand, deal))
    return sorted(Counter(map(top, fits)).values(), reverse=True)


NAMED: Final = """pred named {
  Game.real = D0                                 // C0 with S0, and so on
  some t: Team | t.players = S0 + S1 + S2
  Game.start.by = S0 and Game.start.of = S3
}"""
"""For six players only names are fixed: cards of one set are alike, and so are a team's seats."""

EL1: Final = "314 150 502 031 315 153 524 241 405 040 423 232"
"""docs/common.md §4's first game: who asks whom for which card of the last set, 9 to ace."""


FOUR: Final = "020 211 132 303"
"""Four asks in one set, by which four players give the whole set away."""


def given(asks: str, team: str, kind: str) -> str:
    """A predicate for a game with exactly these asks, a team of these seats and a set of these
    cards."""
    lines = ["pred given {", f"  some t: Team | t.players = {team}"]
    lines.append(f"  some k: Kind | k.cards = {kind}")
    at = "Game.start"
    for by, of, what in asks.split():
        lines.append(f"  {at}.by = S{by} and {at}.of = S{of} and {at}.what = C{what}")
        at += ".next"
    return "\n".join([*lines, "}"])


def questions(long: bool) -> Iterator[Question]:
    for sizes in ((1, 1, 1), (2, 1, 1), (1, 1, 1, 1)):
        yield Question(f"a deal is missing, {sizes}", sizes, "whole", False, check=True)
        for claim in ("apart_is_split", "split_is_apart"):
            yield Question(f"{claim} fails, {sizes}", sizes, claim, False, check=True)
    for seats in (3, 4, 5, 6):
        for cards in range(1, seats):
            for sizes in shapes(cards, seats):
                yield Question(
                    f"{seats} seats, {cards} cards {sizes}: two deals with every hand different",
                    sizes,
                    "could_split",
                    False,
                )
    for seats in (3, 4, 5):
        yield Question(f"{seats} seats, {seats} cards: a split", (1,) * seats, "position", True)
    four, ones = "four players, one card each", (1,) * 4
    game = "fair and game_splits"
    pairs = "pred pairs { some t: Team | t.players = S0 + S1 }  // the seats are only names"
    yield Question(
        f"{four}: 4 asks", ones, f"{game} and pairs", True, 2, 1, "exactly 5", extra=pairs
    )
    yield Question(f"{four}: fewer than 4 asks", ones, game, False, 2, 2, "4")
    yield Question(
        f"{four}: 4 asks, not all missed", ones, f"{game} and some hit", False, 2, 2, "5"
    )
    yield Question(
        f"{four}: 4 asks, two sets of two", ones, f"{game} and #Kind = 2", False, 2, 2, "5"
    )
    for sizes in ((1, 1, 1), (1, 1, 1, 1)):
        words = f"{len(sizes)} seats, as many cards, any facts: a split that is no ring"
        yield Question(words, sizes, "position_with_facts", False)
    for sizes in ((2, 1, 1), (2, 1, 1, 1)):
        words = f"{len(sizes)} seats, one card more, facts: a split that is no ring"
        yield Question(words, sizes, "position_with_facts", True)
    if long:
        words = "four players, eight cards, hands of (4, 2, 1, 1): 4 asks, a split that is no ring"
        ask, moments = "fair and given and game_splits_without_ring", "exactly 5"
        extra = given(FOUR, "S0 + S1", "C0 + C1 + C2 + C3")
        yield Question(words, (4, 2, 1, 1), ask, True, 2, 2, moments, extra=extra)
        many, ones = "six players, one card each", (1,) * 6
        played, extra = f"{game} and given", given(EL1, "S0 + S1 + S2", "Card")
        yield Question(
            f"{many}: EL1's 12 asks", ones, played, True, 2, 1, "exactly 13", extra=extra
        )
        short = f"{game} and named"
        yield Question(
            f"{many}: fewer than 12 asks", ones, short, False, 2, 1, "12", extra=NAMED, hard=True
        )


def told(moves: Asks) -> str:
    return "; ".join(f"{by} asks {of} for card {what}" for by, of, what in moves)


def spelled(moves: str) -> Asks:
    return tuple((int(by), int(of), int(what)) for by, of, what in moves.split())


PLAYED: Final = (
    ("four players, one set of four", (1,) * 4, 4, FOUR, [1, 1]),
    ("four players, two sets of four, an even deal", (2,) * 4, 4, FOUR, [24, 24]),
    ("four players, two sets of four, uneven hands", (4, 2, 1, 1), 4, FOUR, [4, 4]),
    ("six players, one set of six", (1,) * 6, 6, EL1, [1, 1]),
)
"""Games to play in Python: hands, cards in a set, asks, and the groups they should leave."""


def main() -> int:
    parser = argparse.ArgumentParser(description="The smallest split, by Alloy.")
    parser.add_argument("--alloy", type=Path, required=True, help="Alloy 6.2's jar")
    parser.add_argument("--solver", default="glucose", help="glucose, minisat or sat4j")
    parser.add_argument("--long", action="store_true", help="also the slow questions")
    parser.add_argument("--made-up", type=int, default=300, help="positions for both to judge")
    args = parser.parse_args()
    wrong, asked = 0, Counter[bool]()
    for question in questions(args.long):
        began = time.monotonic()
        found = answer(args.alloy, question, args.solver)
        said = found is not None
        asked[said] += 1
        wrong += said != question.expected
        mark = "" if said == question.expected else "   NOT AS EXPECTED"
        print(
            f"{'yes' if said else 'no':4}{question.words} ({time.monotonic() - began:.0f} s){mark}"
        )
        if found and "game_splits" in question.ask:
            moves = example(found)
            left = replayed(question.sizes, 4 if len(question.sizes) == 4 else 6, moves)
            wrong += len(left) < 2
            print(f"      {told(moves)}. In Python: groups of {left}")
    print(f"{asked.total()} questions, {asked[True]} yes and {asked[False]} no")
    for words, sizes, set_size, moves, expected in PLAYED:
        left = replayed(sizes, set_size, spelled(moves))
        wrong += left != expected
        print(f"played in Python, {words}: groups of {left}")
    count, split, differ = judged(args.alloy, args.solver, args.made_up)
    wrong += differ + (split == 0)
    print(f"{count} made-up positions, {split} split: Alloy and Python differ on {differ}")
    print(f"{wrong} not as expected" if wrong else "PASS")
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main())
