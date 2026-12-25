"""Predict how long a website game takes from the pilot's waits, and compare it with the pilot (F2;
docs/length.md).

Three assumptions about how much the number of turns varies between games, since the pilot recorded
only the total: not at all, as in a Poisson distribution, and as much for its size as in the first
``--games`` games between six full-memory B1s of the synthetic set (docs/synthetic.md §2), played
again from their seeds. Pilot figures already in the repository and bot games only.

**The comparison** (F2 Game Length Plan §4, fixed before the prediction was made): 17 games are
drawn from the prediction ``DRAWS`` times. The middle matches if the pilot's median is inside the
middle 95% of theirs, and the spread if the width of its middle half is inside the middle 95% of
theirs.

**Shorter limits**: a wait over the new limit is cut to it, and nothing else changes.

    uv run python scripts/length.py --workers 10 --json docs/length.json

The same on every machine and for any ``--workers``.
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Final, cast

import numpy as np

from fish_agents.memory import FULL
from fish_research.length import (
    GAMES,
    MEDIAN_MIN,
    TURNS,
    WIDTH_MIN,
    Counts,
    Length,
    length,
    limited,
    near,
    of_games,
    pilot,
    poisson,
    scaled,
)
from fish_research.mix import PARTS
from fish_research.synthetic import Player, play, read_record
from fish_rules.cards import SEATS
from fish_rules.events import Ask

DRAWS: Final = 200_000
SEED: Final = 20261225
LIMITS: Final[dict[str, dict[str, float]]] = {
    "turn 45 s": {"turn": 45},
    "turn 30 s": {"turn": 30},
    "turn 20 s": {"turn": 20},
    "assignment 20 s": {"assign": 20},
    "choice 10 s": {"choice": 10},
}
"""Shorter limits, in seconds, in place of 60, 30 and 15."""
QUANTILES: Final = (0.025, 0.05, 0.25, 0.5, 0.75, 0.95, 0.975)


def asks(number: int) -> int:
    """How many asks one of the B1 games had."""
    first = next(part.first_seed for part in PARTS if part.name == "b1-self")
    record = read_record(play([Player("b1-v1", FULL)] * len(SEATS), first + number))
    return sum(isinstance(action, Ask) for action in record.actions)


def assumptions(bot_asks: list[int]) -> dict[str, Counts]:
    mean = TURNS / GAMES
    return {"fixed": near(mean), "poisson": poisson(mean), "as b1": scaled(bot_asks, mean)}


def compare(r: Length) -> dict[str, object]:
    """The rule of the plan's section 4."""
    middle, width = of_games(r, GAMES, DRAWS, np.random.default_rng(SEED))
    out: dict[str, object] = {}
    for name, drawn, seen in (("median", middle, MEDIAN_MIN), ("width", width, WIDTH_MIN)):
        minutes = drawn / 60
        low, high = np.quantile(minutes, (0.025, 0.975))
        out[name] = {
            "pilot": seen,
            "low": float(low),
            "high": float(high),
            "matches": bool(low <= seen <= high),
            "share_at_least_the_pilot": float((minutes >= seen).mean()),
        }
    return out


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
        out[name] = row | {"compared": compare(r)}
        shown = [f"{row['mean_min']:.2f}", f"{row['sd_min']:.2f}"]
        shown += [f"{r.quantile(q) / 60:.2f}" for q in QUANTILES]
        print(f"| {name} (SD {row['turns_sd']:.1f}) | " + " | ".join(shown) + " |")
    print()
    for name in assumptions(bot_asks):
        print(name, json.dumps(cast("dict[str, object]", out[name])["compared"]))
    usual = length(pilot()).mean / 60
    print(f"\nusual mean {usual:.2f} min")
    shorter: dict[str, float] = {}
    for name, limits in LIMITS.items():
        shorter[name] = length(limited(pilot(), **limits)).mean / 60
        print(f"{name}: {shorter[name]:.2f} min, {(usual - shorter[name]) * 60:.0f} s shorter")
    out["limits_mean_min"] = {"as now": usual, **shorter}
    # A turn over its limit goes to a bot (R.8.4), which costs more than the time it saves.
    over = {str(s): 1 - float(pilot().turn.below(np.array([s]))[0]) for s in (45.0, 30.0, 20.0)}
    a_game = {s: 1 - (1 - x) ** (TURNS / GAMES) for s, x in over.items()}
    out["turns_over"] = {"share": over, "games_with_one": a_game}
    print("turns over", over, "games with at least one", a_game)
    # The most calls R.7 allows. The same number of choices and votes, some now one person's.
    most = replace(pilot(), calls=near(9))
    out["nine_calls_mean_min"] = length(most).mean / 60
    print(f"nine calls in every game: {length(most).mean / 60:.2f} min")
    if args.json:
        args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
