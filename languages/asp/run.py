"""Asks Clingo where each card can be, by the page of rules in ``where.lp`` (LG2).

    uv run --with clingo==5.8.3 python languages/asp/run.py --by-hand
    uv run --with clingo==5.8.3 python languages/asp/run.py positions.jsonl clingo.jsonl

It works nothing out itself. For each position it gives the solver ``where.lp`` and the position's
facts, and asks for every seat that some answer gives each card (Clingo's "brave" reasoning), and,
where at most ``--count`` deals fit, how many there are. Imports nothing from this project.

``--by-hand`` runs the positions of ``by_hand.json``, whose answers were worked out on paper.
"""

import argparse
import json
import sys
import time
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from typing import Any

import clingo  # pyright: ignore

HERE = Path(__file__).parent


def answers(facts: str, *options: str, rules: Path) -> Iterator[list[Any]]:
    """What the solver shows, one answer set at a time."""
    control = clingo.Control([*options, "--warn=none"])  # kept here until the search is over
    control.load(str(rules))
    control.add("base", [], facts)
    control.ground([("base", [])])
    found = False
    with control.solve(yield_=True) as models:
        for model in models:
            found = True
            yield model.symbols(shown=True)
        result = models.get()
    if result.satisfiable is not found or not (result.exhausted or "--models" in options[0]):
        raise RuntimeError(f"the search did not finish: {result}")


def where(facts: str, rules: Path) -> dict[int, list[int]] | None:
    """Each card in play, and the seats some deal gives it; None if no deal fits."""
    last = None
    for shown in answers(facts, "--enum-mode=brave", rules=rules):
        last = shown  # each adds seats to the one before; the last has them all
    if last is None:
        return None
    seats: dict[int, list[int]] = {}
    for atom in last:
        card, seat = (argument.number for argument in atom.arguments)
        seats.setdefault(card, []).append(seat)
    return {card: sorted(seats[card]) for card in sorted(seats)}


def deals(facts: str, most: int, rules: Path) -> int | None:
    """How many deals fit, or None if more than ``most``."""
    found = sum(1 for _ in answers(facts, f"--models={most + 1}", rules=rules))
    return found if found <= most else None


def answer(line: str, most: int, rules: Path) -> dict[str, Any]:
    position = json.loads(line)
    seats = where(position["facts"], rules)
    count = deals(position["facts"], most, rules) if most and position.get("count") else None
    return {"id": position["id"], "seats": seats, "deals": count}


def by_hand(rules: Path) -> bool:
    good = True
    for position in json.loads((HERE / "by_hand.json").read_text(encoding="utf-8")):
        want = position["seats"]
        want = None if want is None else {int(card): seats for card, seats in want.items()}
        got = where(position["facts"], rules), deals(position["facts"], 1_000, rules)
        right = got == (want, position["deals"])
        good &= right
        print(f"{'right' if right else 'WRONG'}: {position['name']}")
        if not right:
            print(f"  by hand: {want}, {position['deals']} deals\n  Clingo:  {got[0]}, {got[1]}")
    return good


def main() -> int:
    parser = argparse.ArgumentParser(description="Where can each card be? Ask Clingo.")
    parser.add_argument("positions", type=Path, nargs="?")
    parser.add_argument("answers", type=Path, nargs="?")
    parser.add_argument("--by-hand", action="store_true")
    parser.add_argument("--count", type=int, default=100_000, help="count up to this many deals")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--rules", type=Path, default=HERE / "where.lp")
    args = parser.parse_args()
    if args.by_hand:
        return 0 if by_hand(args.rules) else 1
    if args.positions is None or args.answers is None:
        parser.error("give the positions and where to write the answers, or --by-hand")
    began = time.perf_counter()
    lines = args.positions.read_text(encoding="utf-8").splitlines()
    ask = partial(answer, most=args.count, rules=args.rules)
    with (
        ProcessPoolExecutor(args.workers) as pool,
        args.answers.open("w", encoding="utf-8") as out,
    ):
        for n, found in enumerate(pool.map(ask, lines, chunksize=20), 1):
            out.write(json.dumps(found) + "\n")
            if n % 1_000 == 0:
                print(f"{n:,} of {len(lines):,}", file=sys.stderr, flush=True)
    print(f"{len(lines):,} positions in {time.perf_counter() - began:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
