"""How large each miniature Fish is (GT2; docs/miniature.md).

For miniatures A to D (``fish_research.mini``), after each number of asks with no call made, from
any deal and seat 0's turn: public histories, states, information sets of the player whose turn it
is and of all the seats, and choices of ask. Each stops before the first layer over ``--most``
states.

    uv run python scripts/mini_sizes.py --json docs/mini-sizes.json

The same on every machine.
"""

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from typing import Final

from fish_research.mini import A, B, C, D, Mini, layers

MINIS: Final = {
    "A": Mini(A, 9),
    "B": Mini(B, 9),
    "C": Mini(C, 9),
    "D": Mini(D, 9, before=(4, 4)),
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure the miniatures.")
    parser.add_argument("--most", type=int, default=3_000_000, help="states in a layer")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    if args.most < 1:
        parser.error("--most must be at least 1")
    out: dict[str, list[dict[str, int]]] = {}
    print("| Mini | Asks made | Histories | States | Turn's sets | All seats' sets | Asks open |")
    print("|---" * 7 + "|")
    for name, m in MINIS.items():
        out[name] = [asdict(layer) for layer in layers(m, args.most)]
        for n, layer in enumerate(out[name]):
            print(f"| {name} | {n} | " + " | ".join(f"{x:,}" for x in layer.values()) + " |")
    if args.json:
        args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
