"""L1 by one line of APL, beside the Python one (LG3; docs/l1.md §9).

    uv run python scripts/l1_apl.py --apl /path/to/apl.js

``languages/apl/l1.apl`` scales a table of 1s and 0s to the hand sizes. This script takes positions
from games of six B0s and six B1s, for a seat or the public, with full memory, the last 8 events or
none. It gives APL where each card can be (Layer 1's answer) and how many cards each seat holds,
and compares every table with ``fish_rules.deduce.scale``'s, zeros included. It adds the deal,
the slowest position known, and the case worked by hand in docs/l1.md §3.

It fails if an entry differs by more than ``CLOSE``, or if a zero is out of place.

Bot games only, never a person's.
"""

import argparse
import subprocess
import tempfile
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from random import Random
from typing import Final

from asp_cases import MEMORIES, Moment, moments

from fish_rules.cards import CARDS, SEATS
from fish_rules.deduce.scale import scale
from fish_rules.deduce.solve import deduce
from fish_rules.view import project

APL: Final = Path(__file__).parents[1] / "languages/apl"
CLOSE: Final = 1e-7
"""What stopping within 1e-9 can leave to move, ten times over (LG3's plan, §2)."""
A_GAME: Final = 25
AT_A_TIME: Final = 5
"""Positions in one program. This APL takes four times as long over a program twice as long."""
FIRST_SEED: Final = 21_000_000_000
SLOWEST: Final = ("B0", 1_000_672, 0, 142)
"""Players, seed, seat and passes of the slowest position of L1's scoring run (docs/l1.md §4)."""
BY_HAND: Final = ((0b011, 0b011, 0b110, 0b101), (2, 1, 1))
BY_HAND_SAYS: Final = {(0, 0): 0.6983, (2, 2): 0.6034}


@dataclass(frozen=True, slots=True)
class Case:
    name: str
    masks: tuple[int, ...]
    """For each card in play, the seats that may hold it."""
    seats: tuple[int, ...]
    """The seats that hold cards."""
    sizes: tuple[int, ...]
    python: tuple[tuple[float, ...], ...]
    passes: int
    known: int
    """Cards whose holder is known, which the Python sets aside first."""

    def table(self) -> list[list[int]]:
        return [[mask >> seat & 1 for seat in self.seats] for mask in self.masks]


def case(name: str, masks: Sequence[int], sizes: Sequence[int]) -> Case:
    """One position, with the Python's answer. Cards out of play and seats without cards have no
    row and no column: a column of 0s has nothing to scale."""
    holders = [*masks, *[0] * (len(CARDS) - len(masks))]
    hands = [*sizes, *[0] * (len(SEATS) - len(sizes))]
    found = scale(holders, hands)
    cards = [card for card in CARDS if holders[card]]
    seats = tuple(seat for seat in SEATS if hands[seat])
    return Case(
        name=name,
        masks=tuple(holders[card] for card in cards),
        seats=seats,
        sizes=tuple(hands[seat] for seat in seats),
        python=tuple(tuple(found.table[card][seat] for seat in seats) for card in cards),
        passes=found.passes,
        known=sum(holders[card].bit_count() == 1 for card in cards),
    )


def position(name: str, moment: Moment, seat: int | None, remembered: int | None) -> Case | None:
    state, events = moment
    kept = events if remembered is None else events[max(0, len(events) - remembered) :]
    view = project(state, 0 if seat is None else seat, events[-1] if events else None)
    holders = deduce(view, kept, use_hand=seat is not None).holders
    return case(name, holders, view.hand_sizes) if any(view.hand_sizes) else None


def cases(count: int) -> list[Case]:
    who, seed, seat, passes = SLOWEST
    slow = [c for m in moments(who, seed) if (c := position("slowest", m, seat, None))]
    slowest = max(slow, key=lambda c: c.passes)
    if slowest.passes != passes:
        raise AssertionError(f"the slowest position takes {slowest.passes} passes, not {passes}")
    deal = position("deal", moments("B0", FIRST_SEED)[0], 0, None)
    assert deal is not None
    out = [case("by hand", *BY_HAND), deal, slowest]
    game = 0
    while len(out) < count + 3:
        who, seed = ("B0", "B1")[game % 2], FIRST_SEED + game
        rng, played = Random(f"lg3/{seed}"), moments(who, seed)
        for _ in range(A_GAME):
            memory = rng.choice(list(MEMORIES))
            looking = rng.choice([*SEATS, None])
            name = f"{who}, {memory}, {'public' if looking is None else 'a seat'}"
            found = position(name, rng.choice(played), looking, MEMORIES[memory])
            if found and len(out) < count + 3:
                out.append(found)
        game += 1
    return out


def ask(apl: str, given: Sequence[Case], program: str) -> list[tuple[list[float], int]]:
    """Each table read across, and the passes, as APL prints them.

    The names used here are not used in the programs: this APL lets a function change an outer name.
    """
    lines = [program]
    for c in given:
        cells = " ".join(str(cell) for row in c.table() for cell in row)
        lines.append(f"Table←{len(c.masks)} {len(c.seats)}⍴{cells}")  # noqa: RUF001
        lines.append(f"Hands←,{' '.join(map(str, c.sizes))}")
        lines += ["⎕←,Hands L1 Table", "⎕←Hands Passes Table"]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "in.apl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        done = subprocess.run(
            ["node", apl, str(path)], capture_output=True, text=True, check=False, timeout=120
        )
    if done.returncode:
        raise SystemExit(f"APL stopped:\n{done.stderr[-1500:]}")
    said = done.stdout.replace("¯", "-").splitlines()
    if len(said) != 2 * len(given):
        raise SystemExit(f"{len(said)} lines for {len(given)} positions")
    return [
        ([float(x) for x in table.split()], int(passes))
        for table, passes in zip(said[::2], said[1::2], strict=True)
    ]


def compare(given: Sequence[Case], said: Sequence[tuple[list[float], int]]) -> bool:
    kinds: Counter[str] = Counter()
    entries = zeros = misplaced = far = more = same = fewer = 0
    worst, where = 0.0, ""
    most = 0
    for c, (table, passes) in zip(given, said, strict=True):
        ours = [p for row in c.python for p in row]
        if len(ours) != len(table):
            raise SystemExit(f"{c.name}: {len(table)} entries, not {len(ours)}")
        off = max((abs(a - b) for a, b in zip(ours, table, strict=True)), default=0.0)
        if off > worst:
            worst, where = off, f"{c.name}, {c.passes} passes"
        far += off > CLOSE
        misplaced += any((a == 0) != (b == 0) for a, b in zip(ours, table, strict=True))
        entries += len(ours)
        zeros += ours.count(0.0)
        kinds[c.name] += 1
        most = max(most, passes)
        # A table with every holder known takes the Python no pass at all.
        python = max(c.passes, 1)
        more, same, fewer = more + (passes > python), same + (passes == python), fewer + (
            passes < python
        )  # fmt: skip
        if passes < python:
            print(f"fewer: {c.name}, {passes} here and {python} in Python, {c.known} cards known")
        if c.name == "by hand":
            for (card, seat), p in BY_HAND_SAYS.items():
                print(f"by hand: card {card}, seat {seat}: {table[card * 3 + seat]:.4f}, not {p}"
                      if abs(table[card * 3 + seat] - p) > 5e-5 else
                      f"by hand: card {card}, seat {seat}: {p}")  # fmt: skip
        if c.name == "deal":
            print("deal: other seats", sorted({round(p, 12) for p in table if 0 < p < 1}))
        if c.name == "slowest":
            print(f"slowest: {passes} passes here, {c.passes} in Python, off by {off:.1e}")
    for name, n in sorted(kinds.items()):
        print(f"  {name}: {n:,}")
    print(f"{len(given):,} positions, {entries:,} entries, {zeros:,} of them 0")
    print(f"largest difference {worst:.1e} ({where}); {far} positions beyond {CLOSE}")
    print(f"{misplaced} positions with a 0 out of place")
    print(f"passes: more in {more:,}, the same in {same:,}, fewer in {fewer:,}; most {most}")
    print(f"{sum(c.known > 0 for c in given):,} positions have a card whose holder is known")
    return not (far or misplaced)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("--apl", required=True, help="lib/apl.js of the npm package apl 0.1.15")
    parser.add_argument("--positions", type=int, default=2000)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    given = cases(args.positions)
    program = "".join((APL / name).read_text(encoding="utf-8") for name in ("l1.apl", "passes.apl"))
    batches = [given[i : i + AT_A_TIME] for i in range(0, len(given), AT_A_TIME)]
    with ThreadPoolExecutor(args.workers) as pool:
        said = [
            one for batch in pool.map(lambda b: ask(args.apl, b, program), batches) for one in batch
        ]
    if not compare(given, said):
        raise SystemExit("APL and Python do not agree")


if __name__ == "__main__":
    main()
