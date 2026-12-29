"""How often the public view is not common knowledge in bot games (EL1; docs/common.md).

At the deal and after every event of whole games, from the public view with full memory, whether the
deals that fit are all joined (``fish_research.common``):

- **a settled seat**: some seat has no card in doubt, so they are;
- **no open facts**: the theorem says, by looking for a ring;
- **listed**: the groups are found exactly;
- **drawn**: where that needs more than ``LIMIT`` steps, at every ``--every``-th such position
  ``DRAWN`` deals are drawn at random and joined to each other. That is evidence, not proof: a
  second group with a share s of the deals would be missed with chance (1 - s)^20 at most.

Four kinds of game: six random players (``fish_rules.playout``), six B0s, six B1s and six B2s, the
last two with full memory. Bot games only, never a person's.

    uv run python scripts/common.py --workers 10 --json docs/common.json

``--sets`` asks one thing only, of every position and exactly: does the public view split because
of one set, where what is known fixes how many of its cards each seat holds (LG10)? It takes about a
minute.

The same on every machine and for any ``--workers``.
"""

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Final

from check_layer1 import FIRST_SEEDS, actions_of

from fish_agents.layer2 import Deals
from fish_research.common import all_linked, counted_set, group_sizes, ring, settled_seat
from fish_rules.cards import SETS, set_cards
from fish_rules.deduce.games import knowledge
from fish_rules.rng import SplitMix64
from fish_rules.state import new_game

LIMIT: Final = 20_000
DRAWN: Final = 20
OUTCOMES: Final = ("settled seat", "no open facts", "listed", "drawn", "not looked at")


def look(who: str, number: int, every: int) -> tuple[Counter[str], list[dict[str, object]]]:
    """How each position of one game was decided, and every one that is split or not joined."""
    seed = FIRST_SEEDS[who] + number
    out, found = Counter[str](), list[dict[str, object]]()
    large = 0
    for event, d in enumerate(knowledge(new_game(seed), actions_of(who, seed), None)):
        c, possible = d.constraints, d.anchor
        out["positions"] += 1
        if settled_seat(possible) is not None:
            out["settled seat"] += 1
            continue
        circle = ring(possible)
        out["ring"] += circle is not None
        split: object = None
        if not any(
            all(possible[card] != 1 << need.seat for card in need.cards) for need in c.at_least_one
        ):
            out["no open facts"] += 1
            split = circle
        elif sizes := group_sizes(c, possible, LIMIT):
            out["listed"] += 1
            split = sizes if len(sizes) > 1 else None
        else:
            large += 1
            if (large - 1) % every:
                out["not looked at"] += 1
                continue
            out["drawn"] += 1
            deals, rng = Deals(c), SplitMix64(seed + event)
            if not all_linked(c, [deals.draw(rng) for _ in range(DRAWN)]):
                split = "not joined"
        if split is not None:
            out["split"] += 1
            found.append({"games": who, "seed": seed, "event": event, "what": split})
    return out, found


def sets(who: str, number: int) -> Counter[str]:
    """One game's positions: how many have a set in doubt with known counts, and split by one."""
    seed, out = FIRST_SEEDS[who] + number, Counter[str]()
    for d in knowledge(new_game(seed), actions_of(who, seed), None):
        found = [
            counted_set(d.constraints, d.anchor, set_id)
            for set_id in SETS
            if any(d.anchor[card].bit_count() > 1 for card in set_cards(set_id))
        ]
        counted = [sizes for sizes in found if sizes is not None]
        out["positions"] += 1
        out["with such a set"] += bool(counted)
        out["split by one"] += any(len(sizes) > 1 for sizes in counted)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Count positions whose deals split.")
    parser.add_argument("--games", type=int, default=40, help="games of each kind")
    parser.add_argument("--every", type=int, default=5, help="draw at every n-th large position")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--sets", action="store_true", help="only splits by one set")
    args = parser.parse_args()
    if min(args.games, args.every, args.workers) < 1:
        parser.error("--games, --every and --workers must be at least 1")
    jobs = [(who, n, args.every) for n in range(args.games) for who in FIRST_SEEDS]
    totals = {who: Counter[str]() for who in FIRST_SEEDS}
    if args.sets:
        with ProcessPoolExecutor(args.workers) as pool:
            for job, counts in zip(
                jobs, pool.map(sets, *zip(*(job[:2] for job in jobs), strict=True)), strict=True
            ):
                totals[job[0]] += counts
        shown = ("positions", "with such a set", "split by one")
        for who, t in totals.items():
            print(f"{who}: " + ", ".join(f"{t[what]:,} {what}" for what in shown))
        return
    splits: list[dict[str, object]] = []
    with ProcessPoolExecutor(args.workers) as pool:
        for done, (job, (counts, found)) in enumerate(
            zip(jobs, pool.map(look, *zip(*jobs, strict=True)), strict=True), 1
        ):
            totals[job[0]] += counts
            splits += found
            if done % 10 == 0:
                print(f"{done} of {len(jobs)} games", file=sys.stderr, flush=True)
    print("| Games | Positions | " + " | ".join(OUTCOMES) + " | Rings | Split |")
    print("|---" * (len(OUTCOMES) + 4) + "|")
    for who, t in totals.items():
        shown = [t["positions"], *(t[what] for what in OUTCOMES), t["ring"], t["split"]]
        print(f"| {who} | " + " | ".join(f"{n:,}" for n in shown) + " |")
    for split in splits:
        print(split)
    if args.json:
        columns = ("positions", *OUTCOMES, "ring", "split")
        out = {
            "games_of_each": args.games,
            "every": args.every,
            "limit": LIMIT,
            "drawn": DRAWN,
            "counts": {who: {what: t[what] for what in columns} for who, t in totals.items()},
            "splits": splits,
        }
        args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
