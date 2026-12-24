"""How well simple beliefs fit together, on bot games (MMA8; docs/coherence.md §4).

At every sixth position of games of six full-memory B1s, for one seat: Layer 1's floor, L1 and B2.
For each: the hand-size gap, facts broken, sets whose six card chances fit no law, calibration.

    uv run python scripts/coherence.py --json coherence.json

The same on every machine and for any ``--workers``. About three minutes on ten cores.
"""

import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from fish_agents.layer2 import count
from fish_agents.memory import FULL
from fish_research.coherence import (
    Calibration,
    Table,
    allowed,
    broken_facts,
    loss,
    scaled,
    size_gap,
    spared,
)
from fish_research.features import deduced, inputs, synthetic_table
from fish_research.synthetic import Player, play, read_record
from fish_research.wholeset import exact, fit
from fish_rules.cards import (
    CARDS,
    NUM_SETS,
    SEATS,
    opponent_team,
    set_cards,
    team_of,
    team_seats,
)

FIRST_SEED = 15_000_000_000
MODELS = ("floor", "L1", "B2")
GROUPS = ("everyone", "teammates", "opponents")


def new_marks() -> dict[str, Calibration]:
    return {f"{model}, {group}": Calibration() for model in MODELS for group in GROUPS}


def positions(number: int) -> tuple[list[dict[str, dict[str, float]]], dict[str, Calibration]]:
    game = read_record(play([Player("b1-v1", FULL)] * 6, FIRST_SEED + number))
    table, hands = synthetic_table(game)
    out: list[dict[str, dict[str, float]]] = []
    marks = new_marks()
    for seen in range(6, len(table.shown), 6):
        seat = (number + seen) % 6
        known = deduced(table, seen, seat, hands[seen][seat])
        c, holders = known.constraints, known.holders
        can = allowed(holders)
        opened = int((can.sum(axis=1) > 1).sum())
        if not opened:
            continue
        sizes = inputs(table, seen, seat, None).public.hand_sizes
        where = {card: s for s, hand in enumerate(hands[seen]) for card in hand}
        true = [where.get(card) for card in CARDS]
        floor: Table = can / np.maximum(can.sum(axis=1, keepdims=True), 1)
        counted = count(c)
        beliefs: dict[str, Table] = {
            "floor": floor,
            "L1": scaled(floor, holders, sizes),
            "B2": np.array([[w / counted.total for w in counted.ways(x)] for x in CARDS]),
        }
        laws = {
            s: exact(c, s)
            for s in range(NUM_SETS)
            if any(can[card].sum() > 1 for card in set_cards(s))
        }
        row: dict[str, dict[str, float]] = {}
        mine = team_of(seat)
        groups = (SEATS, team_seats(mine), team_seats(opponent_team(mine)))
        for name, belief in beliefs.items():
            for group, seats in zip(GROUPS, groups, strict=True):
                marks[f"{name}, {group}"].add(belief, holders, true, seats)
            gaps = broken_facts(belief, c)
            row[name] = {
                "cards": opened,
                "bits": loss(belief, true),
                "gap": float(np.abs(size_gap(belief, sizes)).max()),
                "facts": len(gaps),
                "broken": sum(g > 1e-6 for g in gaps),
                "sets": len(laws),
                "unfit": sum(
                    fit(law, belief[list(set_cards(s))]).agrees < 1 for s, law in laws.items()
                ),
                "spared": spared(belief, scaled(belief, holders, sizes)),
            }
        out.append(row)
    return out, marks


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=40)
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    rows: list[dict[str, dict[str, float]]] = []
    marks = new_marks()
    with ProcessPoolExecutor(args.workers) as pool:
        for n, (found, some) in enumerate(pool.map(positions, range(args.games)), 1):
            rows += found
            for name, more in some.items():
                mark = marks[name]
                mark.count += more.count
                mark.said += more.said
                mark.was += more.was
            if n % 10 == 0:
                print(f"{n} of {args.games} games, {len(rows)} positions", flush=True)
    result: dict[str, object] = {"games": args.games, "positions": len(rows)}
    for name in MODELS:
        total = {key: sum(r[name][key] for r in rows) for key in rows[0][name]}
        gaps = [r[name]["gap"] for r in rows]
        result[name] = {
            "bits per card": round(total["bits"] / total["cards"], 4),
            "bits per card scaling spares": round(total["spared"] / total["cards"], 4),
            "largest hand-size gap, mean": round(float(np.mean(gaps)), 3),
            "largest hand-size gap, most": round(max(gaps), 3),
            "facts broken": f"{total['broken']:.0f} of {total['facts']:.0f}",
            "sets that fit no law": f"{total['unfit']:.0f} of {total['sets']:.0f}",
            "calibration error": {g: round(marks[f"{name}, {g}"].error, 4) for g in GROUPS},
        }
    print(json.dumps(result, indent=2))
    if args.json:
        args.json.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
