"""Print what the rules alone predict about hands (C3; docs/baselines.md).

Run: ``uv run python scripts/baselines.py`` for Markdown tables, ``--json out.json`` to also
write every number, as an exact fraction ("p/q") beside its decimal. Every figure comes from
``fish_research.baselines`` and is exact; nothing is simulated.
"""

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

from fish_research.baselines import (
    FISH,
    Asker,
    expected_whole_sets,
    first_ask_card_with_opponents,
    first_ask_success,
    hand_distribution,
    hand_holds_a_whole_set,
    named_set_distribution,
    named_set_holding,
    some_team_dealt_a_whole_set,
    team_dealt_set,
)

CARD_WORDS = ("none", "one card", "two", "three", "four", "five", "all six")


def figures() -> dict[str, Fraction]:
    """Every C3 figure for Fish, by a short name."""
    out = {
        f"hand holds {CARD_WORDS[k]} of a given set": p for k, p in enumerate(hand_distribution())
    }
    out |= {
        "hand holds some whole set": hand_holds_a_whole_set(),
        "a given team is dealt a given whole set": team_dealt_set(),
        "whole sets dealt to the two teams, expected": expected_whole_sets(),
        "some team is dealt at least one whole set": some_team_dealt_a_whole_set(),
        "first ask succeeds": first_ask_success(),
        "first ask's card is with some opponent": first_ask_card_with_opponents(),
    }
    for asker in Asker:
        out[f"cards held of the named set, {asker}"] = named_set_holding(asker)
    return out


def _decimal(x: Fraction) -> str:
    return f"{float(x):.4f}" if x >= Fraction(1, 1000) else f"{float(x):.2e}"


def _exact(x: Fraction) -> str:
    return f"{x.numerator:,} / {x.denominator:,}" if x.denominator != 1 else f"{x.numerator:,}"


def table() -> str:
    lines = [
        f"What the rules alone predict ({FISH.cards} cards, {FISH.sets} sets of {FISH.per_set}, "
        f"{FISH.hand} to each of {FISH.seats} seats)",
        "",
        "| Quantity | Exact | Decimal |",
        "| --- | --- | --- |",
    ]
    lines += [f"| {name} | {_exact(x)} | {_decimal(x)} |" for name, x in figures().items()]
    lines += [
        "",
        "At the first ask, the chance the named set is one the asker holds h cards of",
        "",
        "| Asker | " + " | ".join(f"h = {h}" for h in range(1, FISH.per_set)) + " |",
        "| --- |" + " --- |" * (FISH.per_set - 1),
    ]
    for asker in Asker:
        dist = named_set_distribution(asker)
        lines.append(
            f"| {asker} | " + " | ".join(f"{float(p):.4f}" for p in dist[1 : FISH.per_set]) + " |"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print what the rules alone predict about hands.")
    parser.add_argument("--json", type=Path, help="also write every figure to this file")
    args = parser.parse_args(argv)
    print(table())
    if args.json is not None:
        data = {
            name: {"exact": f"{x.numerator}/{x.denominator}", "decimal": float(x)}
            for name, x in figures().items()
        }
        data |= {
            f"named set distribution, {asker}": [
                f"{p.numerator}/{p.denominator}" for p in named_set_distribution(asker)
            ]
            for asker in Asker
        }
        args.json.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
