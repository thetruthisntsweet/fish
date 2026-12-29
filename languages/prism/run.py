"""Asks Storm about the chain in ``lock.prism`` (LG5).

    uv run --with stormpy==2.0.0 python languages/prism/run.py questions.jsonl answers.jsonl

It works nothing out itself and imports nothing from this project. Each question gives the chain's
constants, properties in PRISM's own words, and whether the answers are to be exact fractions or
ordinary decimals. Storm reads the PRISM language; PRISM itself can read ``lock.prism`` too.
"""

import argparse
import json
from pathlib import Path
from typing import Any

import stormpy  # pyright: ignore

CHAIN = Path(__file__).parent / "lock.prism"


def answer(chain: Any, question: dict[str, Any]) -> list[Any]:
    exact = question["exact"]
    constants = ",".join(f"{name}={value}" for name, value in question["constants"].items())
    program, _ = stormpy.instantiate_constants(chain, constants)
    out: list[Any] = []
    asked = stormpy.parse_properties(";".join(question["ask"]), program)
    model = stormpy.build_model[stormpy.Rational if exact else float](program, asked)
    start = model.initial_states[0]
    for one in asked:
        value = stormpy.model_checking(model, one, only_initial_states=True).get_value(start)
        out.append(str(value) if exact else float(value))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("questions", type=Path)
    parser.add_argument("answers", type=Path)
    args = parser.parse_args()
    chain = stormpy.parse_prism_program(str(CHAIN))
    with args.answers.open("w", encoding="utf-8") as out:
        for line in args.questions.read_text(encoding="utf-8").splitlines():
            out.write(json.dumps(answer(chain, json.loads(line))) + "\n")


if __name__ == "__main__":
    main()
