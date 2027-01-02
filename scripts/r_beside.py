"""R beside the confirmatory analysis (LG1; docs/r-check.md).

    uv run python scripts/r_beside.py FOLDER            # what T6.6 saved there
    uv run python scripts/r_beside.py FOLDER --example  # one of SS1's cohorts, to try it

T6.6 calls ``save`` with its tables and its ``Report``. This then runs ``two_way.R`` and
``decisions.R`` on those tables, compares both with the report, and exits 1 if any number is
apart by more than its limit or any verdict differs. Under D143 a software fault stops the
analysis until its cause is found, and a disagreement here counts as one. R never replaces the
registered result.

The tables say how each person played in each game, so for the real ones FOLDER stays outside the
repository, with the backups. What is printed holds no one person's numbers.

It needs R, and nothing beyond base R.
"""

import argparse
import shutil
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Final

import numpy as np
import r_decisions
import r_two_way

from fish_research.confirmatory.family import FAMILY, H2aChecks, Hypothesis
from fish_research.confirmatory.observations import Observations
from fish_research.confirmatory.procedure import Report, analyse, from_ss1
from fish_research.ss1.corpus import generate
from fish_research.ss1x.grid import NULL, base_settings, root, settings_for

REPOSITORY: Final = Path(__file__).resolve().parents[1]
FILES: Final = ("two_way_cases.csv", "python_two_way.csv", "families.csv", "python_decisions.csv")


def save(folder: Path, cohort_obs: Mapping[Hypothesis, Observations], report: Report,
         se150: float) -> None:  # fmt: skip
    """What R needs, and what ``report`` found. ``report`` must hold both equivalence results and
    H2a's checks, as the registered analysis does."""
    here, known = report.cohort_equivalence, report.in_population_equivalence
    checks, first = report.h2a_checks, report.decisions["H1a"].companion
    if here is None or known is None or checks is None or first is None:
        raise ValueError("the report lacks H2a's checks or an equivalence result")
    for h in FAMILY:
        obs = cohort_obs[h]
        if np.any((obs.d == 0) & (obs.y != 0)):
            raise ValueError(f"{h} has a player row with a total over nothing")
    r_two_way.save(folder, ((h, r_two_way.table_of(cohort_obs[h])) for h in FAMILY))
    family = r_decisions.Family(
        "the family",
        ("H1a", "H2a", "H2c"),
        blind=tuple(checks.hand_blind.values()),
        using=tuple(checks.hand_using.values()),
        size_holds=checks.size_holds,
        se150=se150,
    )
    boots = {
        which: boot.interval90 if boot.available else None
        for which, boot in (("cohort", first), ("known", report.in_population["H1a"]))
    }
    ours = r_decisions.decided(family.name, report.decisions, here, known)
    r_decisions.save(folder, [r_decisions.asked(family, boots)], [ours])


def example(folder: Path) -> None:
    """One of SS1's cohorts and its in-population set, through the whole procedure."""
    corpus = generate(settings_for(base_settings((1.0, 0.1)), NULL), root("lg1"), 0)
    test = corpus.test_set("cohort")
    fallback = corpus.uses_fallback
    obs: dict[Hypothesis, Observations] = {
        "H1a": from_ss1(test, "rq1", fallback=fallback),
        "H2a": from_ss1(test, "rq2"),
        "H2c": from_ss1(test, "h2c"),
    }
    known = from_ss1(corpus.test_set("in_population"), "rq1", fallback=fallback)
    checks = H2aChecks({"never looks": 0.002}, {"looks": 0.05}, True)
    report = analyse(
        obs, {"H1a": known}, seed=1, h2a_checks=checks, seating=None, evenings=None, se150=0.004
    )
    save(folder, obs, report, 0.004)


def run(folder: Path) -> bool:
    """The two R programs, then both comparisons."""
    missing = [name for name in FILES if not (folder / name).is_file()]
    if missing:
        raise FileNotFoundError(f"{folder} has no {', '.join(missing)}")
    program = shutil.which("Rscript")
    if program is None:
        raise FileNotFoundError("Rscript was not found: install R first")
    for old in ("r_two_way.csv", "r_decisions.csv"):
        (folder / old).unlink(missing_ok=True)
    for script in ("two_way.R", "decisions.R"):
        path = REPOSITORY / "languages" / "r" / script
        subprocess.run([program, str(path), str(folder)], check=True)
    tests = r_two_way.compare(folder)
    return r_decisions.compare(folder) and tests


def main() -> None:
    parser = argparse.ArgumentParser(description="Run R beside the confirmatory analysis.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--example", action="store_true", help="save one of SS1's cohorts first")
    args = parser.parse_args()
    if args.example:
        example(args.folder)
    if not run(args.folder):
        print("R AND PYTHON DISAGREE. Stop, and find out why (D143).")
        sys.exit(1)
    print("R and Python agree.")


if __name__ == "__main__":
    main()
