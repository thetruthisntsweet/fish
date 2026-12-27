"""Our variance and degrees of freedom against R's (LG1; docs/confirmatory.md, languages/r).

``vectors/r_one_way.csv`` holds the answers of dfadjust, the R package of Michal Kolesár, one of
the method's authors, for the tables in ``vectors/r_cases.csv``: one clustering at a time, every
denominator positive. ``vectors/r_two_way.csv`` holds the answers of ``languages/r/two_way.R``, a
second program written from docs/confirmatory.md, for the whole two-way test and each way it can
stop; ``vectors/r_decisions.csv`` those of ``languages/r/decisions.R`` for the p-values, intervals,
Holm's correction, verdicts and equivalence. ``languages/r/README.md`` says how to make them again.
The limits are those fixed in LG1's plan before the first comparison.
"""

import csv
import math
from collections import defaultdict
from dataclasses import replace
from functools import cache
from pathlib import Path
from typing import Final

import pytest

from fish_research.confirmatory import twoway
from fish_research.confirmatory.bootstrap import Bootstrap
from fish_research.confirmatory.equivalence import cohort, cohort_margin, in_population
from fish_research.confirmatory.family import FAMILY, H2aChecks, Hypothesis, decide
from fish_research.confirmatory.observations import Observations
from fish_research.confirmatory.procedure import two_way_test

VECTORS: Final = Path(__file__).parent / "vectors"


def tables() -> dict[int, Observations]:
    columns: dict[int, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    with (VECTORS / "r_cases.csv").open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            for name in ("y", "d", "player", "game"):
                columns[int(row["case"])][name].append(float(row[name]))
    return {n: Observations.of(c["y"], c["d"], c["game"], c["player"]) for n, c in columns.items()}


def theirs() -> list[dict[str, str]]:
    with (VECTORS / "r_one_way.csv").open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def test_dfadjust_gives_the_same_answers() -> None:
    found = tables()
    answers = theirs()
    assert len(answers) == 2 * len(found) == 24
    for row in answers:
        obs = found[int(row["case"])]
        rows = twoway._rows(obs)  # pyright: ignore[reportPrivateUsage]
        rho_p, rho_g = twoway._working_correlation(rows)  # pyright: ignore[reportPrivateUsage]
        parts = twoway.parts(obs, "CR2")
        player = row["cluster"] == "player"
        signs = (1, 0, 0) if player else (0, 1, 0)
        rho = (rho_p, 0.0) if player else (0.0, rho_g)
        freedom = twoway._satterthwaite  # pyright: ignore[reportPrivateUsage]
        ours = {
            "estimate": obs.total / obs.denominator,
            "se": (parts.player if player else parts.game) ** 0.5,
            "df0": freedom(rows, signs, "CR2"),
            "rho": max(rho),
            "df": freedom(rows, signs, "CR2", rho),
        }
        for name, value in ours.items():
            limit = 1e-8 if name in ("estimate", "se") else 1e-6
            assert value == pytest.approx(float(row[name]), rel=limit, abs=1e-12), (row, name)


def test_the_cases_have_and_lack_correlation() -> None:
    rhos = [float(row["rho"]) for row in theirs()]
    assert any(rho == 0 for rho in rhos)
    assert any(rho > 0.3 for rho in rhos)


REASONS: Final = {
    "tested": None,
    "no denominator": "the denominator is zero",
    "one player": "a single player has observations",
    "one game": "a single game has observations",
    "one cluster": "one cluster holds the whole denominator",
    "no error": "the standard error is zero",
}


def read(name: str) -> list[dict[str, str]]:
    with (VECTORS / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


@cache
def two_way_tables() -> dict[str, Observations]:
    """Built from the rows as they come, those of 0 over 0 included (D174)."""
    rows: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in read("r_two_way_cases.csv"):
        rows[row["case"]].append(row)
    out = {}
    for name, table in rows.items():
        seats = [row for row in table if row["player"]]
        level = [
            (int(row["game"]), float(row["y"]), float(row["d"]))
            for row in table
            if not row["player"]
        ]
        out[name] = Observations.of(
            [float(row["y"]) for row in seats],
            [float(row["d"]) for row in seats],
            [int(row["game"]) for row in seats],
            [int(row["player"]) for row in seats],
            level,
        )
    return out


TWO_WAY: Final = {row["case"]: row for row in read("r_two_way.csv")}


@pytest.mark.parametrize("name", TWO_WAY)
def test_the_second_program_gives_the_same_two_way_test(name: str) -> None:
    obs, want = two_way_tables()[name], TWO_WAY[name]
    got = twoway.one_sided(obs, "t", variance="CR2", dof="imbens-kolesar")
    assert got.reason == REASONS[want["outcome"]]
    assert (got.players, got.games) == (int(want["players"]), int(want["games"]))
    if want["estimate"]:
        assert got.estimate == pytest.approx(float(want["estimate"]), rel=1e-8)
    if not got.testable:
        assert got.p == 1.0
        return
    assert got.fallback == (want["replaced"] == "TRUE")
    parts = twoway.parts(obs, "CR2")
    rho = twoway._working_correlation(twoway._rows(obs))  # pyright: ignore[reportPrivateUsage]
    for value, column, limit in (
        (got.se, "se", 1e-8),
        (parts.player, "v_player", 1e-8),
        (parts.game, "v_game", 1e-8),
        (parts.seat, "v_seat", 1e-8),
        (rho[0], "rho_player", 1e-6),
        (rho[1], "rho_game", 1e-6),
        (got.df, "df", 1e-6),
    ):
        assert value == pytest.approx(float(want[column]), rel=limit, abs=1e-12), column


def test_the_two_way_cases_reach_the_corners() -> None:
    rows = list(TWO_WAY.values())
    assert {row["outcome"] for row in rows} == set(REASONS)
    assert {row["replaced"] for row in rows} == {"TRUE", "FALSE", ""}
    below = [row["case"] for row in rows if "below zero" in row["case"]]
    assert all(any(part in case for case in below) for part in ("the player part", "the game part"))
    rhos = [(float(r["rho_player"]), float(r["rho_game"])) for r in rows if r["rho_player"]]
    assert any(a == 0.95 for a, _ in rhos)
    assert any(b == 0.95 for _, b in rhos)
    assert any(min(a, b) > 0 and a + b == pytest.approx(0.95) for a, b in rhos)


FAMILIES: Final = {row["family"]: row for row in read("r_families.csv")}
DECISIONS: Final = {row["family"]: row for row in read("r_decisions.csv")}


def given_bootstrap(row: dict[str, str], which: str) -> Bootstrap:
    """One with the 90% interval R was given; a blank one is unavailable."""
    nan = float("nan")
    ends = (float(row[f"{which}_low"] or nan), float(row[f"{which}_high"] or nan))
    known = bool(row[f"{which}_low"])
    return Bootstrap("one", 0.0, known, None if known else "none", 1, 1, nan, nan, ends, ends)


@pytest.mark.parametrize("name", FAMILIES)
def test_r_reaches_the_same_verdicts(name: str) -> None:
    row, want = FAMILIES[name], DECISIONS[name]
    tables = two_way_tables()
    results: dict[Hypothesis, twoway.Result] = {}
    for h in FAMILY:
        obs, by = tables[row[f"{h}_case"]], float(row[f"{h}_shift"])
        # Adding by * d to every y moves the ratio by exactly that and changes no residual.
        moved = replace(obs, y=obs.y + by * obs.d, game_y=obs.game_y + by * obs.game_d)
        results[h] = two_way_test(moved, h)
    checks = H2aChecks(
        {str(i): float(x) for i, x in enumerate(row["hand_blind"].split())},
        {str(i): float(x) for i, x in enumerate(row["hand_using"].split())},
        row["size_holds"] == "TRUE",
    )
    decisions = decide(results, None, checks)
    for h in FAMILY:
        got, result = decisions[h], results[h]
        assert got.verdict == want[f"{h}_verdict"], h
        assert result.p == pytest.approx(float(want[f"{h}_p"]), rel=1e-6, abs=0)
        assert got.holm == pytest.approx(float(want[f"{h}_holm"]), rel=1e-6, abs=0)
        ends = {
            "lower": result.lower,
            "low95": result.interval95[0],
            "high95": result.interval95[1],
            "low90": result.interval90[0],
            "high90": result.interval90[1],
        }
        width = result.interval90[1] - result.interval90[0]
        for column, value in ends.items():
            theirs = want[f"{h}_{column}"]
            assert math.isnan(value) == (theirs == "")
            if theirs:
                assert value == pytest.approx(float(theirs), rel=0, abs=1e-6 * width), column
    margin = cohort_margin(float(row["se150"]))
    assert margin == pytest.approx(float(want["margin"]), rel=1e-12)
    here = cohort(results["H1a"], given_bootstrap(row, "cohort"), margin)
    assert str(here.shown).upper() == want["cohort_equivalent"]
    known = in_population(given_bootstrap(row, "known"))
    assert str(known.shown).upper() == want["known_equivalent"]


def test_the_families_reach_every_verdict() -> None:
    found = {(h, row[f"{h}_verdict"]) for row in DECISIONS.values() for h in FAMILY}
    for h in FAMILY:
        assert {(h, "supported"), (h, "not supported"), (h, "not testable")} <= found
    assert ("H2a", "not interpretable") in found
    for column in ("cohort_equivalent", "known_equivalent"):
        assert {row[column] for row in DECISIONS.values()} == {"TRUE", "FALSE"}
