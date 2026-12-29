"""Runs ``asker.pl`` on cases (LG23).

    uv run --no-project --with problog==2.3.0 --with pysdd==1.0.7 \\
        python languages/problog/run.py cases.jsonl answers.jsonl

It knows nothing of the game and imports nothing from this project. A case is a few facts in
ProbLog's own words. The answer is the chance of each card at each seat, given what was seen.

ProbLog writes out every way the story can have gone. No two of them can both have happened, so the
chance is the sum over them, and it is summed here in fractions. With ``--compile`` ProbLog does the
whole of it itself, in decimals and without being told that. That is slower, and is there to show
that the sum is right.
"""

import argparse
import json
import sys
import time
from fractions import Fraction
from pathlib import Path
from typing import Any

from problog import get_evaluatable  # pyright: ignore
from problog.evaluator import Semiring  # pyright: ignore
from problog.program import PrologString  # pyright: ignore

PROGRAM = Path(__file__).parent / "asker.pl"
MOST = 10**6
"""A chance is one whole number over another, both small. ProbLog hands it over as a decimal."""


class Ways(Semiring):  # pyright: ignore
    """A sum over ways that exclude each other, in fractions."""

    def one(self) -> Fraction:
        return Fraction(1)

    def zero(self) -> Fraction:
        return Fraction(0)

    def plus(self, a: Fraction, b: Fraction) -> Fraction:
        return a + b

    def times(self, a: Fraction, b: Fraction) -> Fraction:
        return a * b

    def negate(self, a: Fraction) -> Fraction:
        return 1 - a

    def value(self, a: Any) -> Fraction:
        return Fraction(float(a)).limit_denominator(MOST)

    def normalize(self, a: Fraction, z: Fraction) -> Fraction:
        return a

    def result(self, a: Fraction, formula: Any = None) -> Fraction:
        return a

    def is_dsp(self) -> bool:
        return False


def ways(program: str) -> dict[str, str]:
    asked = program + "query(happened).\nquery(at(_, _)).\n"
    semiring = Ways()
    found = get_evaluatable(semiring=semiring).create_from(PrologString(asked))
    said = {str(what): p for what, p in found.evaluate(semiring=semiring).items()}
    happened = said.pop("happened")
    return {what: str(p / happened) for what, p in said.items()}


def compiled(program: str) -> dict[str, float]:
    asked = program + "evidence(happened).\nquery(at(_, _)).\n"
    found = get_evaluatable().create_from(PrologString(asked))
    return {str(what): float(p) for what, p in found.evaluate().items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("cases", type=Path)
    parser.add_argument("answers", type=Path)
    parser.add_argument("--compile", action="store_true", help="let ProbLog do the whole sum")
    args = parser.parse_args()
    sys.setrecursionlimit(100_000)
    program = PROGRAM.read_text(encoding="utf-8")
    with args.answers.open("w", encoding="utf-8") as out:
        for line in args.cases.read_text(encoding="utf-8").splitlines():
            began = time.monotonic()
            case = f"{program}\n{json.loads(line)}\n"
            answer = compiled(case) if args.compile else ways(case)
            out.write(json.dumps({"at": answer, "seconds": time.monotonic() - began}) + "\n")
            out.flush()


if __name__ == "__main__":
    main()
