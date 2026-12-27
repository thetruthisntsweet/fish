"""Compare R's answers with ours (LG1; docs/confirmatory.md).

    uv run python scripts/r_compare.py /tmp/r-check

Reads ``python.csv`` and ``r_one_way.csv`` there. Prints the largest relative difference in each
column and exits 1 if any is over its limit, which was fixed before the first comparison (the LG1
plan, section 6): 1e-8 for the estimate and standard error, 1e-6 for the rest.
"""

import argparse
import csv
import math
import sys
from pathlib import Path
from typing import Final

LIMITS: Final = {"estimate": 1e-8, "se": 1e-8, "df0": 1e-6, "rho": 1e-6, "df": 1e-6}

type Key = tuple[int, str]
type Table = dict[Key, dict[str, float]]


def read(path: Path) -> Table:
    with path.open(encoding="utf-8", newline="") as file:
        return {
            (int(row["case"]), row["cluster"]): {name: float(row[name]) for name in LIMITS}
            for row in csv.DictReader(file)
        }


def apart(ours: float, theirs: float) -> float:
    """The relative difference; infinite if either is not a number."""
    if math.isnan(ours) or math.isnan(theirs):
        return math.inf
    largest = max(abs(ours), abs(theirs))
    return abs(ours - theirs) / largest if largest > 0 else 0.0


def worst(ours: Table, theirs: Table) -> dict[str, tuple[float, Key]]:
    """The largest difference in each column, and where it is."""
    if ours.keys() != theirs.keys():
        raise ValueError("the two files have different cases")
    return {
        name: max((apart(ours[key][name], theirs[key][name]), key) for key in ours)
        for name in LIMITS
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare R's answers with ours.")
    parser.add_argument("folder", type=Path)
    folder: Path = parser.parse_args().folder
    ours, theirs = read(folder / "python.csv"), read(folder / "r_one_way.csv")
    failed = False
    print(f"{len(ours)} answers")
    print("| Column | Largest relative difference | Case | Limit | |\n|---|---|---|---|---|")
    for name, (size, (n, cluster)) in worst(ours, theirs).items():
        good = size <= LIMITS[name]
        failed |= not good
        print(f"| {name} | {size:.1e} | {n}, by {cluster} | {LIMITS[name]:.0e} "
              f"| {'agrees' if good else 'DIFFERS'} |")  # fmt: skip
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
