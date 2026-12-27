"""Test cases for checking the confirmatory tests in R (LG1; docs/confirmatory.md).

Writes two tables. ``cases.csv`` has the data, one row an observation, and is all the R program
reads. ``python.csv`` has our own answers, for ``scripts/r_compare.py``.

    uv run python scripts/r_cases.py --out /tmp/r-check

One clustering at a time (players, then games), with every denominator positive and no game-level
rows: what the R package dfadjust can also do. The same cases on every machine. ``--small --cases
24`` gives the twelve in ``packages/fish-research/tests/vectors``, whose answers from R the tests
hold us to.
"""

import argparse
import csv
from collections.abc import Iterable
from dataclasses import astuple, dataclass, fields
from pathlib import Path
from typing import Final

import numpy as np

from fish_research.confirmatory import twoway
from fish_research.confirmatory.observations import Observations

CASES: Final = 200
SEED: Final = 20261226


@dataclass(frozen=True, slots=True)
class Row:
    """Our answers for one case and one clustering. ``df0``: the degrees of freedom with no
    correlation in the working model (Bell and McCaffrey); ``df``: with it (Imbens and Kolesar)."""

    case: int
    cluster: str
    estimate: float
    se: float
    df0: float
    rho: float
    df: float


def case(n: int) -> Observations:
    """Case ``n``: from 4 games between 8 people up to 150 between 120, from even to very uneven
    play, with an effect of the player, of the game, both or neither."""
    rng = np.random.default_rng([SEED, n])
    games = int(rng.integers(4, 12) if n % 2 else rng.integers(12, 151))
    people = int(rng.integers(8, 13 if n % 2 else 121))
    weight = rng.gamma(1 / rng.choice([0.1, 0.5, 1.5]) ** 2, size=people) + 1e-3
    by_player = rng.choice([0.0, 0.3, 1.0]) * rng.normal(size=people)
    by_game = rng.choice([0.0, 0.3, 1.0]) * rng.normal(size=games)
    y, d, game, player = [], [], [], []
    for g in range(games):
        for p in rng.choice(people, size=6, replace=False, p=weight / weight.sum()):
            size = float(rng.integers(1, 40)) if n % 3 else float(rng.gamma(2.0, 5.0) + 0.01)
            noise = rng.normal() + by_player[p] + by_game[g]
            y.append(0.05 * size + noise * size**0.5)
            d.append(size)
            game.append(g)
            player.append(int(p))
    return Observations.of(y, d, game, player)


def answers(n: int, obs: Observations) -> list[Row]:
    """Our numbers, one clustering at a time, from the parts the two-way test is made of."""
    rows = twoway._rows(obs)  # pyright: ignore[reportPrivateUsage]
    parts = twoway.parts(obs, "CR2")
    correlations = twoway._working_correlation(rows)  # pyright: ignore[reportPrivateUsage]
    out = []
    for i, name in enumerate(("player", "game")):
        signs = (1, 0, 0) if i == 0 else (0, 1, 0)
        rho = (correlations[0], 0.0) if i == 0 else (0.0, correlations[1])
        freedom = twoway._satterthwaite  # pyright: ignore[reportPrivateUsage]
        out.append(
            Row(
                case=n,
                cluster=name,
                estimate=obs.total / obs.denominator,
                se=(parts.player if i == 0 else parts.game) ** 0.5,
                df0=freedom(rows, signs, "CR2"),
                rho=rho[i],
                df=freedom(rows, signs, "CR2", rho),
            )
        )
    return out


def write(out: Path, numbers: Iterable[int]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with (
        (out / "cases.csv").open("w", newline="", encoding="utf-8") as data,
        (out / "python.csv").open("w", newline="", encoding="utf-8") as ours,
    ):
        table, results = csv.writer(data), csv.writer(ours)
        table.writerow(["case", "y", "d", "player", "game"])
        results.writerow([f.name for f in fields(Row)])
        for n in numbers:
            obs = case(n)
            for y, d, p, g in zip(obs.y, obs.d, obs.player, obs.game, strict=True):
                table.writerow([n, repr(float(y)), repr(float(d)), int(p), int(g)])
            results.writerows(astuple(row) for row in answers(n, obs))


def main() -> None:
    parser = argparse.ArgumentParser(description="Write cases for the R check.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cases", type=int, default=CASES)
    parser.add_argument("--small", action="store_true", help="only the cases of 4 to 11 games")
    args = parser.parse_args()
    if args.cases < 1:
        parser.error("--cases must be at least 1")
    numbers = range(1 if args.small else 0, args.cases, 2 if args.small else 1)
    write(args.out, numbers)
    print(f"{len(numbers)} cases in {args.out}")


if __name__ == "__main__":
    main()
