"""EL1's ring theorem in Lean (LG7; docs/common.md §10): the proof, and the definitions run.

    uv run python scripts/ring_lean.py --lean /path/to/bin

``languages/lean/Ring.lean`` holds the definitions and the theorem. This script has Lean check the
proof, and fails if it rests on anything but Lean's own three axioms or skips a step.

A proof is only as good as its sentence. ``Small.lean`` holds programs that are proved to answer
what the definitions say. The script gives them small positions, and compares the groups and the
ring with ``fish_research.common``:

- every position of 3 seats with up to 5 cards in doubt, and of 4 seats with up to 4;
- random positions of 4 and 5 seats and up to 7 cards, made to have rings often.

Nothing here is a person's game, or a game at all.
"""

import argparse
import os
import re
import subprocess
import tempfile
from collections import Counter
from collections.abc import Iterator, Sequence
from itertools import combinations_with_replacement, product
from pathlib import Path
from random import Random
from typing import Final

from fish_research.common import groups, ring
from fish_research.ring import possible
from fish_rules.cards import CARDS, SEATS
from fish_rules.deduce.history import Constraints, seats_in

LEAN: Final = Path(__file__).parents[1] / "languages/lean"
PROOF: Final = ("Ring", "Count", "Loops", "Rings", "Only", "Theorem", "Lock")
PROGRAM: Final = ("Ring", "Count", "Small", "Run")
AXIOMS: Final = {"propext", "Classical.choice", "Quot.sound"}
PROVED: Final = ("Fish.ring_theorem", "Fish.ring_theorem_any", "Fish.only_one_can_win")
MANY: Final = 10**6

type Position = tuple[tuple[int, ...], tuple[int, ...]]
"""For each card the seats it may be with, as a mask; and the hand sizes."""


def every(seats: int, most: int) -> Iterator[Position]:
    """Up to ``most`` cards that may each be with two seats or more, and every way to share them."""
    pairs_up = [mask for mask in range(1 << seats) if mask.bit_count() >= 2]
    for n in range(1, most + 1):
        for masks in combinations_with_replacement(pairs_up, n):
            shares = {
                tuple(where.count(s) for s in range(seats))
                for where in product(*map(seats_in, masks))
            }
            for sizes in sorted(shares):
                yield masks, sizes


def at_random(rng: Random) -> Position:
    seats = rng.randint(4, 5)
    name = rng.sample(range(seats), seats)
    masks: list[int] = []
    held = [0] * seats
    for n in range(rng.randint(seats, 7)):
        seat = n % seats if rng.random() < 0.95 else rng.randrange(seats)
        may = [name[seat], name[(seat + 1) % seats]]
        if rng.random() < 0.05:
            may = rng.sample(range(seats), rng.randint(1, 3))
        masks.append(sum(1 << s for s in may))
        held[rng.choice(may)] += 1
    return tuple(masks), tuple(held)


def python(at: Position) -> tuple[list[int], tuple[int, ...] | None]:
    """The sizes of the groups, and the ring."""
    masks, sizes = at
    seats = range(len(sizes))
    allowed = (*masks, *[0] * (len(CARDS) - len(masks)))
    c = Constraints(
        None,
        0,
        (*sizes, *[0] * (len(SEATS) - len(sizes))),
        allowed,
        (),
        (None,) * len(CARDS),
        tuple(mask > 0 for mask in allowed),
    )
    found = possible(c)
    assert found is not None
    parts = groups(c, found, MANY, seats)
    assert parts is not None
    return [len(part) for part in parts.parts], ring(found, seats)


def round_the_same(one: Sequence[int], other: Sequence[int]) -> bool:
    """The same ring, from another seat or the other way round."""
    k = len(one)
    turned = [[*other[i:], *other[:i]] for i in range(k)]
    return any(list(one) in (t, t[::-1]) for t in turned)


def lean(bin_: Path, folder: Path, name: str) -> str:
    """Checks one file, and returns what Lean had to say about it."""
    path = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "LEAN_PATH": str(folder)}
    # Lean names what it writes after the path it is given, so it is run in the folder.
    to = ["-o", str(folder / f"{name}.olean"), "-c", str(folder / f"{name}.c")]
    done = subprocess.run([str(bin_ / "lean"), *to, f"{name}.lean"], capture_output=True,
                          text=True, check=False, env=path, cwd=LEAN)  # fmt: skip
    if done.returncode or "sorry" in done.stdout:
        raise SystemExit(f"Lean does not accept {name}.lean:\n{done.stdout}{done.stderr}")
    return done.stdout


def proved(bin_: Path, folder: Path) -> None:
    said = "".join(lean(bin_, folder, name) for name in PROOF)
    rests = dict(re.findall(r"'(\S+)' depends on axioms: \[([^\]]*)\]", said))
    for name in PROVED:
        on = {axiom.strip() for axiom in rests[name].split(",")}
        if not on <= AXIOMS:
            raise SystemExit(f"{name} rests on {sorted(on)}")
        print(f"proved: {name}, resting on {', '.join(sorted(on))}")


def build(bin_: Path, folder: Path) -> Path:
    for name in PROGRAM:
        lean(bin_, folder, name)
    out = folder / "run"
    path = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}"}
    written = [str(folder / f"{name}.c") for name in PROGRAM]
    subprocess.run([str(bin_ / "leanc"), "-O2", "-o", str(out), *written], check=True, env=path)
    return out


def compare(run: Path, positions: Sequence[Position]) -> bool:
    lines = "".join(
        " ".join(map(str, (len(sizes), len(masks), *masks, *sizes))) + "\n"
        for masks, sizes in positions
    )
    said = subprocess.run([str(run)], input=lines, capture_output=True, text=True, check=True)
    total: Counter[int] = Counter()
    split: Counter[int] = Counter()
    different = 0
    for at, line in zip(positions, said.stdout.splitlines(), strict=True):
        sizes, whole, seats = line.split("|")
        parts, order = python(at)
        theirs = None if seats == "none" else [int(s) for s in seats.split()]
        good = sizes == str(parts) and (whole == "split") == (len(parts) > 1)
        good &= (theirs is None) == (order is None)
        if theirs is not None and order is not None:
            good &= round_the_same(theirs, order)
        k = len(at[1])
        total[k] += 1
        split[k] += len(parts) > 1
        if not good:
            different += 1
            if different <= 5:
                print(f"DIFFERENT {at}: Lean {line}, Python {parts} {order}")
    for k in sorted(total):
        print(f"{k} seats: {total[k]:,} positions, {split[k]:,} of them split")
    print(f"{different} different")
    return not different


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("--lean", type=Path, required=True, help="the folder with lean and leanc")
    parser.add_argument("--random", type=int, default=600, help="how many random positions")
    args = parser.parse_args()
    rng = Random("lg7")
    positions = [*every(3, 5), *every(4, 4), *(at_random(rng) for _ in range(args.random))]
    with tempfile.TemporaryDirectory() as folder:
        proved(args.lean, Path(folder))
        if not compare(build(args.lean, Path(folder)), positions):
            raise SystemExit("Lean and fish_research.common do not agree")


if __name__ == "__main__":
    main()
