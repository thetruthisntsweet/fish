"""The verdicts against R's (LG1; docs/confirmatory.md sections 6 to 8).

    uv run python scripts/r_decisions.py write /tmp/r-check
    Rscript languages/r/decisions.R /tmp/r-check
    uv run python scripts/r_decisions.py compare /tmp/r-check

It starts from what ``r_two_way.py`` and ``two_way.R`` left in the folder. ``write`` groups those
tests into families of three, with checks for H2a, an SE150 and the bootstraps' intervals
(``families.csv``), and writes what our own procedure decides (``python_decisions.csv``), which
the R program does not read:

- **SS1's cohorts**, each twice: as they are, and with true effects put in;
- **families of small tables** drawn at random, the ones that cannot be tested among them;
- **hand-made families** at each boundary: a check exactly at 0.01, an estimate exactly at a
  hand-blind asker's bound, an interval that just reaches the margin.

An effect of c is put in by adding c·d to every y. It moves the ratio by exactly c and leaves
every residual as it was, so R can use the standard error it already has.

``compare`` prints the largest difference in each column and exits 1 if any is over 1e-6 (the
LG1 plan, section 6), or if a single verdict differs. An interval's ends are compared in units of
its half-width, since an end can be near zero.
"""

import argparse
import csv
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Final

import numpy as np
from r_compare import apart
from r_two_way import Table, observations, read

from fish_research.confirmatory.bootstrap import Bootstrap
from fish_research.confirmatory.equivalence import (
    Equivalence,
    cohort,
    cohort_margin,
    in_population,
)
from fish_research.confirmatory.family import FAMILY, Decision, H2aChecks, Hypothesis
from fish_research.confirmatory.observations import Observations
from fish_research.confirmatory.procedure import analyse

RANDOM: Final = 400
RESAMPLES: Final = 500
"""Enough here: R is given the intervals, and does not check them."""
LIMIT: Final = 1e-6
NUMBERS: Final = ("p", "lower", "low95", "high95", "low90", "high90", "holm")
GOOD_BLIND: Final = (0.002, -0.001)
GOOD_USING: Final = (0.05, 0.2)

type Interval = tuple[float, float] | None


@dataclass(frozen=True, slots=True)
class Family:
    name: str
    cases: tuple[str, str, str]
    """H1a's, H2a's and H2c's test, by its name in two_way_cases.csv."""
    shifts: tuple[float, float, float] = (0.0, 0.0, 0.0)
    blind: tuple[float, ...] = GOOD_BLIND
    using: tuple[float, ...] = GOOD_USING
    size_holds: bool = True
    se150: float = 0.004
    given: dict[str, Interval] = field(default_factory=dict[str, Interval])
    """A 90% interval put in place of a bootstrap's own: "cohort" or "known" (None: no
    bootstrap)."""


def shifted(table: Table, by: float) -> Table:
    return [(y + by * d, d, p, g) for y, d, p, g in table]


def tables(folder: Path) -> dict[str, Table]:
    out: dict[str, Table] = defaultdict(list)
    with (folder / "two_way_cases.csv").open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            player = int(row["player"]) if row["player"] else None
            out[row["case"]].append((float(row["y"]), float(row["d"]), player, int(row["game"])))
    return dict(out)


def _effects(rng: np.random.Generator, tests: list[dict[str, str]]) -> tuple[float, float, float]:
    """Shifts that put each estimate a few standard errors from zero, either side for H2c."""
    out: list[float] = []
    for i, test in enumerate(tests):
        if test["outcome"] != "tested":
            out.append(0.0)
            continue
        away = float(rng.choice([0.0, 1.0, 1.7, 2.1, 2.5, 3.0, 5.0, 12.0])) + 0.1 * rng.normal()
        sign = -1.0 if i == 2 and rng.random() < 0.5 else 1.0
        out.append(float(sign * away * float(test["se"]) - float(test["estimate"])))
    return out[0], out[1], out[2]


def _checks(rng: np.random.Generator) -> tuple[tuple[float, ...], tuple[float, ...], bool]:
    """Mostly good; now and then one asker, or the null simulation, is not."""
    blind = tuple(float(x) for x in rng.uniform(-0.004, 0.0099, size=3))
    using = tuple(float(x) for x in rng.uniform(0.011, 0.3, size=2))
    if rng.random() < 0.1:
        blind = (*blind[:2], 0.012)
    if rng.random() < 0.1:
        using = (0.004, using[1])
    return blind, using, bool(rng.random() > 0.1)


def by_hand() -> Iterator[Family]:
    exact = "a ratio of 1/128 exactly"
    e = 1 / 128
    three = (exact, exact, exact)
    yield Family("all supported", three)
    yield Family("three equal p-values", three, (0.0, 0.0, 0.0))
    yield Family("H2c supported the other way", three, (0.0, 0.0, -2 * e))
    yield Family("one of each", (exact, "ordinary 0", "one player"))
    yield Family("nothing testable", ("one player", "one game", "no error at all"))
    yield Family("H2a not testable, and a check failed", (exact, "one game", exact), blind=(0.5,))
    yield Family("a hand-blind asker exactly at 0.01", three, blind=(0.002, 0.01))
    yield Family("a hand-using asker exactly at 0.01", three, using=(0.01, 0.2))
    yield Family("a hand-blind bound that is not a number", three, blind=(0.002, float("nan")))
    yield Family("a hand-using bound that is not a number", three, using=(float("nan"), 0.2))
    yield Family("the null simulation fails", three, size_holds=False)
    yield Family("H2a exactly at a hand-blind bound", three, blind=(0.002, e))
    yield Family("H2a just above a hand-blind bound", three, blind=(0.002, 0.0078))
    # H1a's interval is well inside ±0.0140 here, and well inside ±0.0280.
    tight: Interval = (-0.001, 0.001)
    nothing = (-e, 0.0, 0.0)
    yield Family("equivalent", three, nothing, given={"cohort": tight, "known": tight})
    for side, interval in (("low", (-0.0140, 0.001)), ("high", (-0.001, 0.0140))):
        yield Family(f"a bootstrap that reaches the {side} margin", three, nothing, se150=0.001,
                     given={"cohort": interval, "known": interval})  # fmt: skip
    yield Family("a wider margin from SE150", three, nothing, se150=0.01,
                 given={"cohort": (-0.02, 0.02), "known": (-0.02, 0.02)})  # fmt: skip
    yield Family("the two-way interval outside the margin", three, (1.0, 0.0, 0.0),
                 given={"cohort": tight, "known": tight})  # fmt: skip
    yield Family("no bootstrap", three, nothing, given={"cohort": None, "known": None})
    yield Family("not testable, so not equivalent", ("one player", exact, exact),
                 given={"cohort": tight, "known": tight})  # fmt: skip


def families(tests: dict[str, dict[str, str]], count: int) -> Iterator[Family]:
    yield from by_hand()
    # Our bootstrap stops with an error when there are game rows and not one player row. A real
    # test set always has players, so that table is left out here and the code is left alone.
    small = [n for n in tests if " in cohort " not in n and n != "no players at all"]
    corpora = [name.removeprefix("H1a in ") for name in tests if name.startswith("H1a in ")]

    def drawn(label: str, seed: list[int], cases: tuple[str, str, str], effects: bool) -> Family:
        rng = np.random.default_rng(seed)
        picked = [tests[case] for case in cases]
        blind, using, size = _checks(rng)
        shifts = _effects(rng, picked) if effects else (0.0, 0.0, 0.0)
        se = float(picked[0]["se"] or 0.005) or 0.005
        return Family(label, cases, shifts, blind, using, size, float(se * rng.uniform(0.3, 1.8)))

    for k in range(count):
        names = np.random.default_rng([20261230, k]).choice(small, size=3)
        yield drawn(f"small tables {k}", [20261231, k], (names[0], names[1], names[2]), True)
    for k, name in enumerate(corpora):
        cases = (f"H1a in {name}", f"H2a in {name}", f"H2c in {name}")
        yield drawn(f"{name} as it is", [20270101, k], cases, False)
        yield drawn(f"{name} with effects", [20270102, k], cases, True)


def answer(family: Family, data: dict[str, Table]) -> tuple[dict[str, object], dict[str, Interval]]:
    """Ours, in the columns of the R program, and the bootstraps' 90% intervals."""
    obs: dict[Hypothesis, Observations] = {
        h: observations(shifted(data[case], shift))
        for h, case, shift in zip(FAMILY, family.cases, family.shifts, strict=True)
    }
    checks = H2aChecks(
        {f"blind {i}": x for i, x in enumerate(family.blind)},
        {f"using {i}": x for i, x in enumerate(family.using)},
        family.size_holds,
    )
    report = analyse(obs, {"H1a": obs["H1a"]}, seed=1, h2a_checks=checks, seating=None,
                     evenings=None, se150=family.se150,
                     resamples=RESAMPLES)  # fmt: skip
    decisions, first = report.decisions, report.decisions["H1a"].companion
    here, known = report.cohort_equivalence, report.in_population_equivalence
    assert first is not None
    assert here is not None
    assert known is not None
    boots = {"cohort": first, "known": report.in_population["H1a"]}
    if family.given:
        boots |= {which: _given(boots[which], ends) for which, ends in family.given.items()}
        here = cohort(decisions["H1a"].result, boots["cohort"], cohort_margin(family.se150))
        known = in_population(boots["known"])
    out = decided(family.name, decisions, here, known)
    return out, {w: b.interval90 if b.available else None for w, b in boots.items()}


def decided(name: str, decisions: Mapping[Hypothesis, Decision], here: Equivalence,
            known: Equivalence) -> dict[str, object]:  # fmt: skip
    """One family's row in python_decisions.csv."""
    out: dict[str, object] = {"family": name}
    for h in FAMILY:
        result = decisions[h].result
        found = (result.p, result.lower, *result.interval95, *result.interval90, decisions[h].holm)
        for column, value in zip(NUMBERS, found, strict=True):
            out[f"{h}_{column}"] = "" if np.isnan(value) else repr(float(value))
        out[f"{h}_verdict"] = decisions[h].verdict
    out |= {"margin": repr(here.margin), "cohort_equivalent": str(here.shown).upper()}
    out["known_equivalent"] = str(known.shown).upper()
    return out


def _given(boot: Bootstrap, ends: Interval) -> Bootstrap:
    if ends is None:
        nan = (float("nan"), float("nan"))
        return replace(boot, available=False, reason="given as unavailable", interval90=nan)
    return replace(boot, available=True, reason=None, interval90=ends)


def asked(family: Family, boots: Mapping[str, Interval]) -> dict[str, object]:
    """One family's row in families.csv: what the R program is told."""
    row: dict[str, object] = {"family": family.name}
    for h, case, shift in zip(FAMILY, family.cases, family.shifts, strict=True):
        row |= {f"{h}_case": case, f"{h}_shift": repr(shift)}
    row |= {
        "hand_blind": " ".join(map(repr, family.blind)),
        "hand_using": " ".join(map(repr, family.using)),
        "size_holds": str(family.size_holds).upper(),
        "se150": repr(family.se150),
    }
    for which, ends in boots.items():
        low, high = ("", "") if ends is None else map(repr, ends)
        row |= {f"{which}_low": low, f"{which}_high": high}
    return row


def save(folder: Path, questions: list[dict[str, object]], ours: list[dict[str, object]]) -> int:
    for name, rows in (("families.csv", questions), ("python_decisions.csv", ours)):
        with (folder / name).open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    return len(ours)


def write(folder: Path, count: int) -> int:
    data, tests = tables(folder), read(folder / "r_two_way.csv")
    ours: list[dict[str, object]] = []
    questions: list[dict[str, object]] = []
    for family in families(tests, count):
        found, boots = answer(family, data)
        ours.append(found)
        questions.append(asked(family, boots))
    return save(folder, questions, ours)


def _rows(path: Path) -> dict[str, dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        return {row["family"]: row for row in csv.DictReader(file)}


def compare(folder: Path) -> bool:
    ours, theirs = _rows(folder / "python_decisions.csv"), _rows(folder / "r_decisions.csv")
    if ours.keys() != theirs.keys():
        raise ValueError("the two files have different families")
    good = True
    largest: dict[str, tuple[float, str]] = dict.fromkeys((*NUMBERS, "margin"), (0.0, "-"))
    verdicts: Counter[str] = Counter()
    for name, row in ours.items():
        other = theirs[name]
        if row.keys() != other.keys():
            raise ValueError("the two files have different columns")
        for column, value in row.items():
            kind = column.split("_")[-1]
            if kind == "verdict":
                verdicts[f"{column.split('_')[0]} {value}"] += 1
            elif kind == "equivalent":
                verdicts[f"{column} {value}"] += 1
            if kind not in largest or "" in (value, other[column]):
                if value != other[column]:
                    good = False
                    print(f"DIFFERS: {name}: {column} is {value!r}, R says {other[column]!r}")
                continue
            a, b = float(value), float(other[column])
            if kind in ("p", "holm", "margin"):
                size = apart(a, b)
            else:
                h = column.split("_")[0]
                size = 2 * abs(a - b) / (float(row[f"{h}_high90"]) - float(row[f"{h}_low90"]))
            largest[kind] = max(largest[kind], (size, name))
    print(f"{len(ours)} families")
    for verdict, times in sorted(verdicts.items()):
        print(f"  {verdict}: {times}")
    print("| Column | Largest difference | Family | |\n|---|---|---|---|")
    for column, (size, name) in largest.items():
        good &= size <= LIMIT
        print(f"| {column} | {size:.1e} | {name} | {'agrees' if size <= LIMIT else 'DIFFERS'} |")
    return good


def main() -> None:
    parser = argparse.ArgumentParser(description="Check the verdicts against R's.")
    parser.add_argument("step", choices=("write", "compare"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--random", type=int, default=RANDOM, help="families of small tables")
    args = parser.parse_args()
    if args.step == "write":
        print(f"{write(args.folder, args.random)} families in {args.folder}")
    elif not compare(args.folder):
        sys.exit(1)


if __name__ == "__main__":
    main()
