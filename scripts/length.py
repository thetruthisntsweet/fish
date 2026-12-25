"""Predict how long a website game takes from the pilot's waits (F2; docs/length.md).

Three assumptions about how much the number of turns varies between games, since the pilot recorded
only the total: not at all, as in a Poisson distribution, and as much for its size as in the first
``--games`` games between six full-memory B1s of the synthetic set (docs/synthetic.md §2), played
again from their seeds. Pilot figures already in the repository and bot games only.

    uv run python scripts/length.py --workers 10 --json docs/length.json

The same on every machine and for any ``--workers``.
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Final

from fish_agents.memory import FULL
from fish_research.length import GAMES, TURNS, Counts, length, near, pilot, poisson, scaled
from fish_research.mix import PARTS
from fish_research.synthetic import Player, play, read_record
from fish_rules.cards import SEATS
from fish_rules.events import Ask

QUANTILES: Final = (0.025, 0.05, 0.25, 0.5, 0.75, 0.95, 0.975)


def asks(number: int) -> int:
    """How many asks one of the B1 games had."""
    first = next(part.first_seed for part in PARTS if part.name == "b1-self")
    record = read_record(play([Player("b1-v1", FULL)] * len(SEATS), first + number))
    return sum(isinstance(action, Ask) for action in record.actions)


def assumptions(bot_asks: list[int]) -> dict[str, Counts]:
    mean = TURNS / GAMES
    return {"fixed": near(mean), "poisson": poisson(mean), "as b1": scaled(bot_asks, mean)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Predict how long a game takes.")
    parser.add_argument("--games", type=int, default=200, help="B1 games to take turns from")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    if min(args.games, args.workers) < 1:
        parser.error("--games and --workers must be at least 1")
    with ProcessPoolExecutor(args.workers) as pool:
        bot_asks = list(pool.map(asks, range(args.games), chunksize=2))
    out: dict[str, object] = {"b1_asks": bot_asks}
    print("| Turns vary | Mean, min | SD | " + " | ".join(f"{q:.1%}" for q in QUANTILES) + " |")
    print("|---" * (3 + len(QUANTILES)) + "|")
    for name, turns in assumptions(bot_asks).items():
        r = length(pilot(turns))
        mean = sum(n * x for n, x in turns.items())
        row = {
            "turns_sd": sum((n - mean) ** 2 * x for n, x in turns.items()) ** 0.5,
            "mean_min": r.mean / 60,
            "sd_min": r.variance**0.5 / 60,
            "quantiles_min": {str(q): r.quantile(q) / 60 for q in QUANTILES},
        }
        out[name] = row
        shown = [f"{row['mean_min']:.2f}", f"{row['sd_min']:.2f}"]
        shown += [f"{r.quantile(q) / 60:.2f}" for q in QUANTILES]
        print(f"| {name} (SD {row['turns_sd']:.1f}) | " + " | ".join(shown) + " |")
    if args.json:
        args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
