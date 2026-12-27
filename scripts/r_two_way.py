"""The two-way confirmatory test against R's (LG1; docs/confirmatory.md sections 1 to 5).

    uv run python scripts/r_two_way.py write /tmp/r-check
    Rscript languages/r/two_way.R /tmp/r-check
    uv run python scripts/r_two_way.py compare /tmp/r-check

``write`` makes the tables, ``two_way_cases.csv``, and our own answers, ``python_two_way.csv``,
which the R program does not read. The same tables on every machine:

- **special cases**: each limit and each way of being not testable, and random small tables of
  the kinds that reach the odd corners (denominators below zero, game-level rows, a variance
  below zero, correlations at their limits, rows of 0 over 0);
- **SS1's cohorts**: H1a, H2a and H2c in ``--ss1`` simulated cohorts, half from the grid's
  hardest cell (participation shape 1.5, rho 0.2) and half spread over the other fourteen.

``write --small`` gives the cases kept in ``packages/fish-research/tests/vectors``: no cohorts, and
three random tables of each kind.

``compare`` prints the largest relative difference in each column and exits 1 if any is over its
limit, or if any test ends differently. The limits were fixed before the first comparison (the
LG1 plan, section 6).
"""

import argparse
import csv
import sys
from collections import Counter
from collections.abc import Iterable, Iterator
from itertools import chain
from pathlib import Path
from typing import Any, Final

import numpy as np
from r_compare import apart

from fish_research.confirmatory import twoway
from fish_research.confirmatory.observations import Observations
from fish_research.confirmatory.procedure import from_ss1
from fish_research.ss1.corpus import generate
from fish_research.ss1x.grid import CELLS, NULL, base_settings, root, settings_for

SS1: Final = 200
HARDEST: Final = (1.5, 0.2)
DRAWS: Final = 20
"""Random tables of each kind."""

LIMITS: Final = {
    "estimate": 1e-8, "v_player": 1e-8, "v_game": 1e-8, "v_seat": 1e-8, "se": 1e-8,
    "rho_player": 1e-6, "rho_game": 1e-6, "df": 1e-6,
}  # fmt: skip
SAME: Final = ("players", "games", "replaced", "outcome")
REASONS: Final = {
    None: "tested",
    "the denominator is zero": "no denominator",
    "a single player has observations": "one player",
    "a single game has observations": "one game",
    "one cluster holds the whole denominator": "one cluster",
    "the standard error is zero": "no error",
    "the degrees of freedom are not positive": "no freedom",
}

type Row = tuple[float, float, int | None, int]
"""y, d, player (None for a game row) and game."""
type Table = list[Row]


def observations(table: Table) -> Observations:
    """As T6.6 will build them."""
    seats = [row for row in table if row[2] is not None]
    return Observations.of(
        [y for y, _, _, _ in seats],
        [d for _, d, _, _ in seats],
        [g for _, _, _, g in seats],
        [p for _, _, p, _ in seats],
        [(g, y, d) for y, d, p, g in table if p is None],
    )


def table_of(obs: Observations) -> Table:
    """The other way."""
    table: Table = [
        (float(y), float(d), int(p), int(g))
        for y, d, p, g in zip(obs.y, obs.d, obs.player, obs.game, strict=True)
    ]
    table += [
        (float(y), float(d), None, int(g))
        for y, d, g in zip(obs.game_y, obs.game_d, obs.game_level_game, strict=True)
    ]
    return table


def _draw(rng: np.random.Generator, *, games: int, people: int, by_player: float = 0.0,
          by_game: float = 0.0, noise: float = 1.0, below: float = 0.0,
          level: bool = False, empty: float = 0.0) -> Table:  # fmt: skip
    """A random table of ``games`` games between six (or all) of ``people``. ``below``: how often
    a denominator is negative. ``empty``: how often a row is 0 over 0."""
    player, game = by_player * rng.normal(size=people), by_game * rng.normal(size=games)
    table: Table = []
    for g in range(games):
        for p in rng.choice(people, size=min(6, people), replace=False):
            if rng.random() < empty:
                table.append((0.0, 0.0, int(p), g))
                continue
            d = float(rng.gamma(2.0, 5.0) + 0.1) * (-1 if rng.random() < below else 1)
            error = noise * rng.normal() + player[p] + game[g]
            table.append((float(0.05 * d + error * abs(d) ** 0.5), d, int(p), g))
        if level:
            d = 0.0 if rng.random() < 0.2 else float(rng.normal(0, 4))
            table.append((float(rng.normal()), d, None, g))
    return table


def special() -> Iterator[tuple[str, Table]]:
    """The hand-made tables, then the random ones."""
    plain: Table = [(1.0, 2.0, 0, 0), (2.0, 3.0, 1, 0), (0.5, 1.0, 0, 1), (-1.0, 4.0, 2, 1)]
    yield "plain", plain
    yield "denominator of zero", [(1.0, 2.0, 0, 0), (2.0, -2.0, 1, 1)]
    yield "one player", [(1.0, 2.0, 0, 0), (2.0, 3.0, 0, 1), (1.0, 1.0, 0, 2)]
    yield "one player beside game rows", [(1.0, 2.0, 0, 0), (1.0, 1.0, None, 0), (2.0, 3.0, 0, 1)]
    yield "no players at all", [(1.0, 2.0, None, 0), (2.0, 3.0, None, 1)]
    yield "one game", [(1.0, 2.0, 0, 0), (2.0, 3.0, 1, 0), (1.0, 1.0, 2, 0)]
    yield "one player and one game", [(1.0, 2.0, 0, 0)]
    yield "one player once the empty rows go", [*plain[:1], (0.0, 0.0, 1, 0), (1.0, 1.0, 0, 1)]
    yield "one game once the empty rows go", [*plain[:2], (0.0, 0.0, 0, 1), (0.0, 0.0, None, 2)]
    yield "a row with a total over nothing", [*plain, (1.0, 0.0, 3, 1)]
    yield "a player holding everything", [
        (1.0, 5.0, 0, 0), (2.0, 3.0, 0, 1), (1.0, 0.0, 1, 0), (1.0, 0.0, 1, 1)]  # fmt: skip
    yield "a game that gained over nothing", [*plain, (0.7, 0.0, None, 0)]
    yield "a game with only its own row", [*plain, (0.7, 1.5, None, 7)]
    yield "no error at all", [(2 * d, d, p, g) for _, d, p, g in plain]
    yield "every row empty", [(0.0, 0.0, 0, 0), (0.0, 0.0, 1, 1)]
    yield "a replacement that is zero", [
        (1.0, 1.0, 0, 0), (-1.0, 1.0, 0, 1), (-1.0, 1.0, 1, 0), (1.0, 1.0, 1, 1)]  # fmt: skip
    yield "two equal replacements", [
        (3.0, 1.0, 0, 0), (-2.0, 1.0, 0, 1), (-2.0, 1.0, 1, 0), (1.0, 1.0, 1, 1)]  # fmt: skip
    # In sixteenths and smaller, so that both programs get exactly 1/128 for its ratio.
    extra = [3, -1, 2, -4, 1, 5, -2, -3, 4, -6, 0, 2, -1, 3, -5, 2]
    yield "a ratio of 1/128 exactly", [
        (0.0625 + x / 1024, 8.0, i % 4, i // 4) for i, x in enumerate(extra)]  # fmt: skip
    kinds: dict[str, dict[str, Any]] = {
        "ordinary": {},
        "negative denominators": {"below": 0.15},
        "game rows": {"level": True},
        "negative denominators and game rows": {"below": 0.15, "level": True},
        "empty rows": {"empty": 0.2, "level": True},
        "alike within a player": {"by_player": 40.0},
        "alike within a game": {"by_game": 40.0},
        "alike both ways": {"by_player": 40.0, "by_game": 40.0, "noise": 0.1},
    }
    for kind, (name, options) in enumerate(kinds.items()):
        for n in range(DRAWS):
            rng = np.random.default_rng([20261227, kind, n])
            games, people = int(rng.integers(3, 15)), int(rng.integers(6, 15))
            yield f"{name} {n}", _draw(rng, games=games, people=people, **options)
    # The 0.95 limit on each correlation shows only when the other is above zero too, since the
    # limit on the two together would hide it. Found by search.
    for larger, of_player, of_game, seeds in (
        ("player", 40.0, 10.0, (16, 57, 61, 110, 170)),
        ("game", 10.0, 40.0, (4, 8, 483, 531, 562)),
    ):
        for i, n in enumerate(seeds):
            rng = np.random.default_rng([20261229, n])
            games, people = int(rng.integers(3, 15)), int(rng.integers(6, 15))
            table = _draw(rng, games=games, people=people, by_player=of_player,
                          by_game=of_game, noise=0.1)  # fmt: skip
            yield f"one limit beside the other, the {larger} {i}", table
    # A variance below zero is rare: the first tables of a search that have one, half with each
    # replacement.
    wanted = Counter(player=DRAWS // 2, game=DRAWS // 2)
    n = 0
    while wanted.total():
        rng = np.random.default_rng([20261228, n])
        table = _draw(rng, games=int(rng.integers(3, 6)), people=int(rng.integers(2, 5)))
        parts = twoway.parts(observations(table), "CR2")
        larger = "player" if parts.player >= parts.game else "game"
        if parts.total < 0 and wanted[larger]:
            wanted[larger] -= 1
            yield f"variance below zero, the {larger} part {wanted[larger]}", table
        n += 1


def cohorts(count: int) -> Iterator[tuple[str, Table]]:
    """H1a, H2a and H2c in ``count`` of SS1's cohorts with no true effect."""
    others = [cell for cell in CELLS if cell != HARDEST]
    for k in range(count):
        cell = HARDEST if k % 2 else others[(k // 2) % len(others)]
        corpus = generate(settings_for(base_settings(cell), NULL), root("lg1"), k)
        test = corpus.test_set("cohort")
        for name, question in (("H1a", "rq1"), ("H2a", "rq2"), ("H2c", "h2c")):
            fallback = question == "rq1" and corpus.uses_fallback
            obs = from_ss1(test, question, fallback=fallback)  # type: ignore[arg-type]
            yield f"{name} in cohort {k} ({cell[0]} / {cell[1]})", table_of(obs)


def answer(table: Table) -> dict[str, float | int | str | None]:
    """Ours, in the columns of the R program."""
    obs = observations(table)
    result = twoway.one_sided(obs, "t", variance="CR2", dof="imbens-kolesar")
    out: dict[str, float | int | str | None] = dict.fromkeys((*LIMITS, *SAME))
    out |= {"players": obs.players, "games": obs.games, "outcome": REASONS[result.reason]}
    if obs.denominator != 0:
        out["estimate"] = result.estimate
    if out["outcome"] in ("tested", "no error"):
        parts = twoway.parts(obs, "CR2")
        out |= {"v_player": parts.player, "v_game": parts.game, "v_seat": parts.seat}
        out |= {"replaced": str(parts.total < 0).upper(), "se": 0.0}
    if result.testable:
        rows = twoway._rows(obs)  # pyright: ignore[reportPrivateUsage]
        rho = twoway._working_correlation(rows)  # pyright: ignore[reportPrivateUsage]
        out |= {"se": result.se, "df": result.df, "rho_player": rho[0], "rho_game": rho[1]}
        assert out["replaced"] == str(result.fallback).upper()
    return out


def save(folder: Path, named: Iterable[tuple[str, Table]]) -> int:
    """The tables, and our own answers beside them."""
    folder.mkdir(parents=True, exist_ok=True)
    count = 0
    with (
        (folder / "two_way_cases.csv").open("w", newline="", encoding="utf-8") as data,
        (folder / "python_two_way.csv").open("w", newline="", encoding="utf-8") as ours,
    ):
        cases, results = csv.writer(data), csv.writer(ours)
        cases.writerow(["case", "y", "d", "player", "game"])
        results.writerow(["case", *SAME, *LIMITS])
        for name, table in named:
            for y, d, p, g in table:
                cases.writerow([name, repr(y), repr(d), "" if p is None else p, g])
            found = answer(table)
            results.writerow([name, *(found[c] for c in SAME), *(found[c] for c in LIMITS)])
            count += 1
    return count


def write(folder: Path, ss1: int, only: int | None = None) -> int:
    """``only``: keep just the random tables numbered below it."""

    def kept(name: str) -> bool:
        last = name.rsplit(" ", 1)[-1]
        return only is None or not last.isdigit() or int(last) < only

    named = ((name, table) for name, table in chain(special(), cohorts(ss1)) if kept(name))
    return save(folder, named)


def read(path: Path) -> dict[str, dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        return {row["case"]: row for row in csv.DictReader(file)}


def compare(folder: Path) -> bool:
    ours, theirs = read(folder / "python_two_way.csv"), read(folder / "r_two_way.csv")
    if ours.keys() != theirs.keys():
        raise ValueError("the two files have different cases")
    good = True
    for case, row in ours.items():
        for column in SAME:
            if row[column] != theirs[case][column]:
                good = False
                print(f"DIFFERS: {case}: {column} is {row[column]!r}, R says "
                      f"{theirs[case][column]!r}")  # fmt: skip
        for column in LIMITS:
            if (row[column] == "") != (theirs[case][column] == ""):
                good = False
                print(f"DIFFERS: {case}: only one has {column}")
    print(f"{len(ours)} tests: {dict(Counter(row['outcome'] for row in ours.values()))}")
    print("| Column | Largest relative difference | Case | Limit | |\n|---|---|---|---|---|")
    for column, limit in LIMITS.items():
        size, case = max(
            (apart(float(row[column]), float(theirs[case][column])), case)
            for case, row in ours.items()
            if row[column] != "" and theirs[case][column] != ""
        )
        good &= size <= limit
        print(f"| {column} | {size:.1e} | {case} | {limit:.0e} "
              f"| {'agrees' if size <= limit else 'DIFFERS'} |")  # fmt: skip
    return good


def main() -> None:
    parser = argparse.ArgumentParser(description="Check the two-way test against R's.")
    parser.add_argument("step", choices=("write", "compare"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--ss1", type=int, default=SS1, help="how many of SS1's cohorts")
    parser.add_argument("--small", action="store_true", help="only the tests' own cases")
    args = parser.parse_args()
    if args.step == "write":
        few = args.small
        count = write(args.folder, 0 if few else args.ss1, 3 if few else None)
        print(f"{count} tests in {args.folder}")
    elif not compare(args.folder):
        sys.exit(1)


if __name__ == "__main__":
    main()
