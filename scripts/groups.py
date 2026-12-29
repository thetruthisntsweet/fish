"""A1's two groups of symmetries, checked by GAP (LG4; docs/symmetry.md).

    uv run python scripts/groups.py --gap /path/to/gap [--fish]

``languages/gap/groups.g`` builds the group of card maps and the group of seat maps from a few
generators, and finds how large they are and what else there could be. This script writes the
library's own lists in front of it (the 18 seat maps, the engine's 18 priority orders, random card
maps and their products), and compares every answer with the one written down before (LG4's plan,
§2). It fails if one is not the expected one.

Then ``languages/gap/deals.g`` counts the deals that are truly different: for each miniature by
writing out every deal, and again by averaging over the group. ``--fish`` averages for the whole of
Fish too, in about three minutes. Here the same numbers are found another way, by counting tables of
how many cards of each set each seat holds.
"""

import argparse
import json
import random
import subprocess
import tempfile
from collections.abc import Sequence
from itertools import product
from math import factorial
from pathlib import Path
from typing import Final

import numpy as np

from fish_research.mini import A, B, C, D, E
from fish_research.size import FISH, Shape
from fish_rules.cards import CARDS, CARDS_PER_SET, NUM_SETS
from fish_rules.priority import priority_order
from fish_rules.symmetry import SEAT_MAPS, CardMap, SeatMap

PROGRAMS: Final = Path(__file__).parents[1] / "languages/gap"
CARD_MAPS: Final = 300
SEEDS: Final = 1000
"""Enough windows that all 18 orders turn up."""

EXPECTED: Final[dict[str, object]] = {
    "card_order": factorial(6) ** 9 * factorial(9),
    "card_keeps_sets": True,
    "card_is_wreath": True,
    "card_moves_every_card_to_every_card": True,
    "orders": 18,
    "rule_example_is_an_order": True,
    "seat_order": 18,
    "seat_structure_is_c3_wr_c2": True,
    "team_keeping": 72,
    "step_keeping": 18,
    "seats_are_step_keeping": True,
    "seats_are_order_keeping": True,
    "step_keeping_keeps_teams": True,
    "seat_moves_every_seat_to_every_seat": True,
    "team_keeping_but_failing": 54,
    # Not in the plan: 6 x 6 ways without a swap, less the 3 x 3 that only turn.
    "reflections": 27,
    "every_reflection_fails": True,
    "our_seats": 18,
    "our_seats_are_the_group": True,
    "our_orders_are_the_orders": True,
    "our_cards": CARD_MAPS,
    "our_cards_in_the_group": True,
    "our_cards_make_the_group": True,
    "our_products": CARD_MAPS + len(SEAT_MAPS) ** 2,
    "our_products_agree": True,
}

SHAPES: Final = {"A": A, "B": B, "C": C, "D": D, "E": E}
KINDS: Final = {"A": (1, 1), "B": (3, 2), "C": (10, 5), "D": (1, 1), "E": (10, 2)}
"""Truly different deals of each miniature, by cards and by cards and seats, from the plan."""


def points(images: Sequence[int]) -> list[int]:
    """A list of images as GAP has it, counting from 1."""
    return [image + 1 for image in images]


def random_card_map(rng: random.Random) -> CardMap:
    def shuffled(size: int) -> list[int]:
        return rng.sample(range(size), size)

    return CardMap(shuffled(NUM_SETS), [shuffled(CARDS_PER_SET) for _ in range(NUM_SETS)])


def our_lists(seed: int) -> str:
    """The library's maps and the engine's orders, as GAP statements."""
    rng = random.Random(seed)
    cards = [random_card_map(rng) for _ in range(CARD_MAPS)]
    seats = [SeatMap(seats) for seats in SEAT_MAPS]

    def images(m: CardMap) -> list[int]:
        return points([m.card(card) for card in CARDS])

    products = [
        [images(m) for m in (a, b, a.compose(b), a.inverse())]
        for a, b in zip(cards, cards[1:] + cards[:1], strict=True)
    ]
    products += [
        [points(m.seats) for m in (a, b, a.compose(b), a.inverse())]
        for a, b in product(seats, repeat=2)
    ]
    lists = {
        "OurSeats": [points(m.seats) for m in seats],
        "OurOrders": [points(o) for o in sorted({priority_order(s, 0) for s in range(SEEDS)})],
        "OurCards": [images(m) for m in cards],
        "OurProducts": products,
    }
    return "".join(f"{name} := {json.dumps(value)};;\n" for name, value in lists.items())


def run(gap: str, program: str, before: str = "") -> dict[str, object]:
    """What a GAP program says, one "name value" a line."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "in.g"
        path.write_text(f"SizeScreen([4096, 24]);;\n{before}{program}\nQUIT;\n")
        done = subprocess.run(
            [gap, "-q", "--quitonbreak", str(path)],
            capture_output=True,
            text=True,
            check=False,
        )
    if done.returncode or "rror" in done.stdout + done.stderr:
        raise SystemExit(f"GAP stopped:\n{done.stdout}{done.stderr}")
    said: dict[str, object] = {}
    for line in done.stdout.splitlines():
        if not line or line.startswith("#"):
            continue
        name, _, value = line.partition(" ")
        said[name] = {"true": True, "false": False}.get(value, value)
        if value.isdigit():
            said[name] = int(value)
    return said


# ---------------------------------------------------------------- different deals, by tables


def seat_changes(team: int) -> list[tuple[int, ...]]:
    """Each team turned, and the teams swapped or not: ``out[seat]`` is where it goes."""
    turned = [
        (*((i + a) % team for i in range(team)), *(team + (i + b) % team for i in range(team)))
        for a, b in product(range(team), repeat=2)
    ]
    return turned + [tuple((s + team) % (2 * team) for s in m) for m in turned]


def tables(shape: Shape, change: Sequence[int]) -> int:
    """How many deals, cards' names aside, a seat change leaves alone.

    Such a deal is a pile of rows, one a set, each saying how many of its cards each seat holds. A
    seat change leaves the pile alone if it holds each row as often as the row it turns into, so
    the pile is made of whole rounds of rows. ``ways[held]`` counts the piles by what the seats
    hold, one kind of round at a time.
    """
    seats, hand = 2 * shape.team, shape.sets * shape.set_size // (2 * shape.team)
    ways = np.zeros((hand + 1,) * seats, dtype=np.int64)
    ways[(0,) * seats] = 1
    seen: set[tuple[int, ...]] = set()
    for row in product(range(shape.set_size + 1), repeat=seats):
        if sum(row) != shape.set_size or row in seen:
            continue
        rounds: list[tuple[int, ...]] = []
        while row not in rounds:
            rounds.append(row)
            moved = [0] * seats
            for seat, held in enumerate(row):
                moved[change[seat]] = held
            row = tuple(moved)
        seen.update(rounds)
        needs = [sum(held) for held in zip(*rounds, strict=True)]
        more = ways.copy()
        for times in range(1, hand // max(needs) + 1):
            to = tuple(slice(times * n, None) for n in needs)
            more[to] += ways[tuple(slice(0, hand + 1 - times * n) for n in needs)]
        ways = more
    return int(ways[(hand,) * seats])


def kinds(shape: Shape) -> tuple[int, int]:
    """Truly different deals: cards' names aside, and seats' names aside too."""
    alone = [tables(shape, change) for change in seat_changes(shape.team)]
    if sum(alone) % len(alone):
        raise AssertionError("an average over a group has to be a whole number")
    return alone[0], sum(alone) // len(alone)


def deals(shape: Shape) -> int:
    seats = 2 * shape.team
    cards = shape.sets * shape.set_size
    return factorial(cards) // factorial(cards // seats) ** seats


def compare(said: dict[str, object], expected: dict[str, object]) -> bool:
    good = True
    for name in expected | said:
        if name not in expected:
            print(f"     {name}: {said[name]}")
            continue
        same = said.get(name) == expected[name]
        good &= same
        print(f"{'same' if same else 'NOT '} {name}: {said.get(name)}")
    return good


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("--gap", default="gap", help="the gap program")
    parser.add_argument("--fish", action="store_true", help="count Fish's deals in GAP too")
    parser.add_argument("--seed", type=int, default=0, help="for the random card maps")
    args = parser.parse_args()
    said = run(args.gap, (PROGRAMS / "groups.g").read_text(), our_lists(args.seed))
    good = compare(said, EXPECTED)

    games = dict(SHAPES)
    if args.fish:
        games["Fish"] = FISH
    expected: dict[str, object] = {}
    for name, shape in games.items():
        by_cards, by_seats = kinds(shape)
        if name in KINDS and KINDS[name] != (by_cards, by_seats):
            raise SystemExit(f"{name}: {by_cards} and {by_seats}, not {KINDS[name]} as planned")
        expected |= {f"{name}_cards_by_average": by_cards, f"{name}_seats_by_average": by_seats}
        if name in KINDS:
            expected |= {
                f"{name}_deals": deals(shape),
                f"{name}_cards_by_orbits": by_cards,
                f"{name}_seats_by_orbits": by_seats,
                f"{name}_teams_by_orbits": by_seats,
            }
    rows = [
        [name, 2 * shape.team, shape.set_size, shape.sets, name in KINDS]
        for name, shape in games.items()
    ]
    said = run(args.gap, (PROGRAMS / "deals.g").read_text(), f"Games := {json.dumps(rows)};;\n")
    good &= compare(said, expected)
    if not good:
        raise SystemExit("GAP and Python do not agree")


if __name__ == "__main__":
    main()
