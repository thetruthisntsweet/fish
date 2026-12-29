"""Layer 1 beside a program that is proved to be right (LG8; docs/deduction.md).

    uv run python scripts/proved_layer1.py --dafny dafny --z3 /usr/bin/z3

``languages/dafny/Deals.dfy`` says what Layer 1 has to answer: a seat is named for a card exactly
when some deal that fits puts it there. This script has Dafny prove the programs that keep that
promise, runs them, and compares their answers with ``fish_rules.deduce.solve``'s:

- **small positions**, with the program that lists every deal, to see that the promise says what we
  mean, and with the fast one;
- **positions of bot games**, with the fast one: random players, B0s, B1s and B2s, the six seats and
  the public view, with full memory, the last 8 events and none.

``--plants`` puts one mistake at a time in a copy of the Dafny. Dafny has to refuse each one. Each
copy is then run all the same, to see whether comparing would have noticed too.

It needs Dafny 2.3.0, Z3 and Mono. No game of a person is used.
"""

import argparse
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from random import Random
from typing import Final

from asp_cases import MEMORIES, moments
from check_layer1 import FIRST_SEEDS

from fish_rules.cards import CARDS, CARDS_PER_SET, SEATS
from fish_rules.deduce.history import AtLeastOne, Constraints, seat_mask, seats_in
from fish_rules.deduce.solve import deduce, solve
from fish_rules.view import project

DAFNY: Final = Path(__file__).parents[1] / "languages/dafny"
LIMIT: Final = 120
"""Seconds that Z3 may take over one lemma or method."""

A_GAME: Final = 4
"""Moments taken from each bot game. Each gives 21 positions: seven views, three memories."""
PLANTS: Final = {
    "the facts left out": (
        "Slow.dfy", "    if !met { return false; }\n", ""),
    "a fact's last card allowed to leave": (
        "Search.dfy", "  only[e].Nothing? || c in P.needs[only[e].fact].cards\n", "  true\n"),
    "a fact's last card never allowed to leave": (
        "Search.dfy", "  only[e].Nothing? || c in P.needs[only[e].fact].cards\n",
        "  only[e].Nothing?\n"),
    "a hand size not kept": (
        "Search.dfy", "        if e == c0 {\n", "        if true {\n"),
    "a way that is not the shortest": (
        "Named.dfy", "  var w: seq<Arrival> :| Shortest(P, d, c0, t0, w);\n", "  var w := any;\n"),
    "one seat too few looked at": (
        "Search.dfy", "  if s == |P.size| then []\n", "  if s + 1 >= |P.size| then []\n"),
}  # fmt: skip


def small(rng: Random) -> Constraints:
    """Up to 7 cards of three sets among 2 to 4 seats, and facts, all true of one deal."""
    seats = rng.randint(2, 4)
    cards = sorted(rng.sample(range(3 * CARDS_PER_SET), rng.randint(2, 7)))
    truth = {card: rng.randrange(seats) for card in cards}
    may = {
        card: {seat, *rng.sample(range(seats), rng.randint(0, seats - 1))}
        for card, seat in truth.items()
    }
    facts: list[AtLeastOne] = []
    for seat in range(seats):
        for first in range(0, 3 * CARDS_PER_SET, CARDS_PER_SET):
            mine = [c for c in cards if first <= c < first + CARDS_PER_SET and seat in may[c]]
            some = [c for c in mine if rng.random() < 0.8]
            if any(truth[c] == seat for c in some) and rng.random() < 0.7:
                facts.append(AtLeastOne(seat, tuple(some)))
    held = list(truth.values())
    return Constraints(
        observer=None,
        start=0,
        sizes=tuple(held.count(seat) for seat in SEATS),
        allowed=tuple(seat_mask(sorted(may.get(card, ()))) for card in CARDS),
        at_least_one=tuple(facts),
        moved=(None,) * len(CARDS),
        in_play=tuple(card in may for card in CARDS),
    )


def from_games(games: int) -> list[Constraints]:
    """What Layer 1 works from at some moments of ``games`` bot games, for every view and memory."""
    out: list[Constraints] = []
    for game in range(games):
        who = list(FIRST_SEEDS)[game % len(FIRST_SEEDS)]
        seed = 8 * 10**10 + game
        played = moments(who, seed)
        for at in sorted(Random(f"lg8/{seed}").sample(range(len(played)), A_GAME)):
            state, events = played[at]
            for seat in (*SEATS, None):
                view = project(state, 0 if seat is None else seat, events[-1] if events else None)
                for kept in MEMORIES.values():
                    known = events if kept is None else events[max(0, len(events) - kept) :]
                    out.append(deduce(view, known, use_hand=seat is not None).constraints)
    return out


def told(c: Constraints, *, slow: bool = False) -> str:
    """The position in ``Run.cs``'s words, with only the cards in play, renumbered, and one deal
    that fits unless the slow program is to answer."""
    cards = [card for card in CARDS if c.allowed[card]]
    number = {card: i for i, card in enumerate(cards)}
    seat_of = {card: seat for seat, hand in enumerate(solve(c).example) for card in hand}
    facts = (f"{f.seat}:{' '.join(str(number[x]) for x in f.cards)}" for f in c.at_least_one)
    return ";".join([
        ",".join(str(c.allowed[card]) for card in cards),
        ",".join(map(str, c.sizes)),
        "|".join(facts),
        "" if slow else ",".join(str(seat_of[card]) for card in cards),
    ])  # fmt: skip


def copied(z3: str, folder: Path) -> None:
    """A copy of ``languages/dafny`` in ``folder``, and a Z3 that this Dafny can use."""
    for path in DAFNY.iterdir():
        shutil.copy(path, folder)
    # A newer Z3 no longer knows one setting that Dafny 2.3.0 sends, and complains at each use.
    prover = folder / "z3"
    prover.write_text(f"#!/bin/sh\nsed -u '/:model_compress/d' | exec {z3} \"$@\"\n")
    prover.chmod(0o755)


def judged(dafny: str, folder: Path, name: str) -> tuple[bool, str]:
    """Whether Dafny accepts one file, and what it said."""
    done = subprocess.run([dafny, "/compile:0", f"/timeLimit:{LIMIT}",
                           f"/proverOpt:PROVER_PATH={folder / 'z3'}", name],
                          cwd=folder, capture_output=True, text=True, check=False)  # fmt: skip
    said = done.stdout.strip()
    return not done.returncode and said.endswith(" 0 errors"), said


def prove(dafny: str, folder: Path) -> None:
    for path in sorted(folder.glob("*.dfy")):
        if told_not_proved := re.findall(
            r"\bassume\b|\{:axiom|\{:verify|\{:extern", path.read_text()
        ):
            raise SystemExit(f"{path.name} takes something on trust: {told_not_proved}")
        accepted, said = judged(dafny, folder, path.name)
        if not accepted:
            raise SystemExit(f"Dafny does not accept {path.name}:\n{said}")
        print(f"{path.name}: {said.splitlines()[-1]}")


def build(dafny: str, folder: Path) -> Path:
    """Builds ``Run.cs`` on both programs, whether they are proved or not."""
    subprocess.run([dafny, "/noVerify", "/compile:2", "/spillTargetCode:3", "Search.dfy"],
                   cwd=folder, capture_output=True, check=True)  # fmt: skip
    subprocess.run(["mcs", "-nowarn:0162,0164,0168,0219,1717,1718", "-r:System.Numerics.dll",
                    "-out:run.exe", "Search.cs", "Run.cs"],
                   cwd=folder, capture_output=True, check=True)  # fmt: skip
    return folder / "run.exe"


def plants(
    dafny: str, z3: str, positions: Sequence[Constraints], played: Sequence[Constraints]
) -> bool:
    """Each mistake in a copy of its own: whether Dafny refuses it, and at how many of the small
    positions either program then differs from Layer 1, and of the bot games the fast one."""
    all_refused = True
    print("| Mistake | Dafny | Small, slow | Small, fast | Games, fast |\n|---|---|---|---|---|")
    for mistake, (name, was, now) in PLANTS.items():
        with tempfile.TemporaryDirectory() as made:
            folder = Path(made)
            copied(z3, folder)
            text = (folder / name).read_text()
            if text.count(was) != 1:
                raise SystemExit(f"{name} has changed: {was!r} is not there once")
            (folder / name).write_text(text.replace(was, now))
            accepted, said = judged(dafny, folder, name)
            if not accepted and "resolution/type errors" in said:
                raise SystemExit(f"{mistake}: not even a program:\n{said}")
            all_refused &= not accepted
            run = build(dafny, folder)
            runs = ((positions, True), (positions, False), (played, False))
            differ = [compare(run, at, slow=slow, show=0)["different"] for at, slow in runs]
        cells = " | ".join(f"{n:,}" for n in differ)
        print(f"| {mistake} | {'ACCEPTED' if accepted else 'refused'} | {cells} |", flush=True)
    return all_refused


def compare(
    run: Path, positions: Sequence[Constraints], *, slow: bool = False, show: int = 3
) -> Counter[str]:
    lines = "".join(told(c, slow=slow) + "\n" for c in positions)
    said = subprocess.run(["mono", str(run)], input=lines, capture_output=True, text=True,
                          check=True)  # fmt: skip
    count: Counter[str] = Counter()
    for c, line in zip(positions, said.stdout.splitlines(), strict=True):
        ours = [mask for mask in solve(c).anchor if mask]
        theirs = [int(mask) for mask in line.split(",")] if line[0].isdigit() else line
        count["positions"] += 1
        count["with facts"] += bool(c.at_least_one)
        count["cards"] += len(ours)
        narrowed = [m for m in c.allowed if m]
        count["seats that may be"] += sum(len(seats_in(m)) for m in narrowed)
        count["seats named"] += sum(len(seats_in(m)) for m in ours)
        if ours != theirs:
            count["different"] += 1
            if count["different"] <= show:
                print(f"DIFFERENT {told(c)}: Python {ours}, Dafny {theirs}")
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("--dafny", default="dafny")
    parser.add_argument("--z3", default="/usr/bin/z3")
    parser.add_argument("--small", type=int, default=2000, help="how many small positions")
    parser.add_argument("--games", type=int, default=48, help="how many bot games")
    parser.add_argument("--plants", action="store_true", help="plant mistakes instead")
    args = parser.parse_args()
    rng = Random("lg8")
    positions = [small(rng) for _ in range(args.small)]
    if args.plants:
        if not plants(args.dafny, args.z3, positions, from_games(args.games)):
            raise SystemExit("Dafny accepts a mistake")
        return
    with tempfile.TemporaryDirectory() as made:
        folder = Path(made)
        copied(args.z3, folder)
        prove(args.dafny, folder)
        run = build(args.dafny, folder)
        rows = {
            "small positions, the slow program": compare(run, positions, slow=True),
            "small positions, the fast one": compare(run, positions),
            "bot games, the fast one": compare(run, from_games(args.games)),
        }
    for name, count in rows.items():
        print(f"{name}: " + ", ".join(f"{what} {n:,}" for what, n in count.items()))
    if any(count["different"] for count in rows.values()):
        raise SystemExit("Dafny and Layer 1 do not agree")


if __name__ == "__main__":
    main()
