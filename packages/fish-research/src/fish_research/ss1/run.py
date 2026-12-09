"""SS1's runner: the grid, the corpora, and what is reported (SS1 Simulation Plan, items 4-7).

``run_setting`` builds ``corpora`` corpora of one setting, computes every interval in every
cell, and keeps one row per corpus, so two settings with the same root seed can be compared
corpus by corpus. ``summarize`` turns the rows into coverage with its Monte Carlo error,
widths, how often V came out negative, distinct players, the paired comparisons the plan
asks for, the checks of item 6, and the decision rule (decided 8 December).

A **cell** is a test set, a question and a method. For RQ1 the two-way interval is run with both
kinds of share, ``estimated`` and ``fallback``; the corpus's own validation split says which applies
(r_val's 95% interval excluding zero, or not), and the ``chosen`` cell takes that one corpus by
corpus. RQ1's pigeonhole bootstrap always uses the fallback shares (decided 9 December), so its
``estimated`` cell is not run. Each cell draws its resamples from its own stream,
``SeedSequence(root, spawn_key=(k, RESAMPLING, cell))``, so a cell's draws don't depend on which
other cells were run.
"""

import hashlib
import json
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from fish_research.ss1 import evidence
from fish_research.ss1.corpus import TEST_SETS, generate
from fish_research.ss1.intervals import (
    Data,
    Interval,
    Question,
    data,
    game_bootstrap,
    pigeonhole,
    two_way,
)
from fish_research.ss1.model import Bools, Floats
from fish_research.ss1.settings import RESAMPLING, Settings, TestSetName
from fish_research.ss1.truth import population_truths

QUESTIONS: Final[tuple[Question, ...]] = ("rq1", "rq2")
VARIANTS: Final[dict[Question, tuple[str, ...]]] = {
    "rq1": (
        "game_bootstrap",
        "two_way:estimated",
        "two_way:fallback",
        "pigeonhole:estimated",
        "pigeonhole:fallback",
    ),
    "rq2": ("game_bootstrap", "two_way", "pigeonhole"),
}
CELLS: Final[tuple[tuple[TestSetName, Question, str], ...]] = tuple(
    (name, question, variant)
    for name in TEST_SETS
    for question in QUESTIONS
    for variant in VARIANTS[question]
)
"""Every cell, in a fixed order: its index is its resampling stream."""
PIGEONHOLE_CELLS: Final[tuple[int, ...]] = tuple(
    index for index, cell in enumerate(CELLS) if cell[2].startswith("pigeonhole")
)
NOT_RUN: Final[tuple[int, ...]] = tuple(
    index for index, cell in enumerate(CELLS) if cell[2] == "pigeonhole:estimated"
)
"""Cells left empty: RQ1's pigeonhole bootstrap uses the fallback shares only. Settings where
players differ in their mix of events still run it, to measure what the fallback shares cost
in width there."""
PIGEONHOLE_VERSION: Final = "fallback-ratio"
"""How the pigeonhole bootstrap is run: the reweighted ratio, with the fallback shares for RQ1,
and the small-denominator check recorded (decided 9 December). Rows saved with any other
version have only their pigeonhole cells run again, since each cell has its own resampling
stream and no other cell changes."""

PILOT_SE: Final[dict[Question, float]] = {"rq1": 0.0140 / 2.802, "rq2": 0.0062 / 2.802}
"""A 150-game test set's standard error from the pilot (docs/mde.md §3: MDE / 2.802)."""
RULE_COVERAGE: Final = 0.93
RULE_RHO: Final = 0.05
EXPECTED_SHAPES: Final = (0.5, 1.0, 1.5)
"""Participation shapes the grid expects; a fourth, more extreme one is run beside them."""
EXTREME_SHAPE: Final = 2.5
STRESS_KIND_FACTOR: Final = (0.6, 6.5, 6.5)
"""The stress calibration's kind factors: calls and choices carry about half the expected gain,
where in the default (1.2, -0.5, 0.3) asks carry about all of it. They keep the default's total
expected gain and observation sizes within 5%, so the game-level remainder stays positive and
the validation split's r_val stays about as precise: the change is in the kinds alone, not in
how often the fallback shares apply. (1.0, 11, 11) has the same asks share, but it makes each
observation 1.6 times noisier, turns every game's remainder from +3,300 card-decisions to
-15,000, and sends about half the corpora to the fallback shares."""
STRESS_MIX: Final = 1.0
"""The stress calibration's lean toward or away from asks: players differ in their mix of
events, so a share that misjudges a kind's gain errs by a lasting amount for each player."""
SHIFT_PAIRS: Final[dict[str, tuple[str, str, str]]] = {
    "plausible": (
        "shift-proportional/rho0.0",
        "shift-by-kind/rho0.0",
        "kind factors (1.2, -0.5, 0.3): calls negative, as a successful call takes cards out of "
        "the hidden set; every player has the same mix of events",
    ),
    "stress": (
        "stress/shift-proportional/rho0.0",
        "stress/shift-by-kind/rho0.0",
        f"kind factors {STRESS_KIND_FACTOR}: calls and choices carry about half the expected "
        f"gain, at the plausible calibration's total gain and observation sizes; players lean "
        f"toward or away from asks (mix {STRESS_MIX})",
    ),
}
"""Item 6's shift comparison, by calibration: the proportional run, the by-kind run, and what
the calibration is."""
EVIDENCE_SETTINGS: Final = (
    "central/p1.0/rho0.1",
    "central/p1.0/rho0.2",
    "central/p1.5/rho0.2",
    "central/p2.5/rho0.2",
    "informative/k0.6/rho0.1",
    "carry/rho0.1",
    "stress/mix/rho0.0",
)
"""Settings whose corpus-by-corpus evidence the report shows; the JSON has every setting."""
CENTRED_SETTINGS: Final = (
    "central/p1.0/rho0.0",
    "shift-proportional/rho0.0",
    "shift-by-kind/rho0.0",
    "stress/shift-proportional/rho0.0",
    "stress/shift-by-kind/rho0.0",
)
"""Settings with no lasting traits on which the scores-centred check runs (item 6)."""
NEAR_PROPORTIONAL: Final = 0.01
"""Cohort truths closer than this, relative, mean the by-kind shift is nearly proportional:
the comparison cannot tell the shares apart, and the report says so."""


def cell_name(cell: tuple[TestSetName, Question, str]) -> str:
    return "/".join(cell)


# ---------------------------------------------------------------- the grid


def grid() -> dict[str, Settings]:
    """The central grid and the stress settings (items 2 and 5), by name. ``carry/`` is half
    the previous seat's trait; ``carry-0.1/`` and ``carry-0.2/`` are milder, so coverage can be
    read as carry grows. ``stress/`` settings use the stress calibration (``STRESS_KIND_FACTOR``,
    ``STRESS_MIX``); the others, the plausible one."""
    settings: dict[str, Settings] = {}
    for shape in (*EXPECTED_SHAPES, EXTREME_SHAPE):
        for rho in (0.0, 0.02, 0.05, 0.1, 0.2):
            settings[f"central/p{shape}/rho{rho}"] = Settings(participation=shape, rho=rho)
    for kappa in (0.3, 0.6):
        for rho in (0.05, 0.1):
            settings[f"informative/k{kappa}/rho{rho}"] = Settings(
                rho=rho, informative=kappa, action_tilt=0.25
            )
    for label, kinds in (("asks", ("ask",)), ("calls", ("call", "choice"))):
        for rho in (0.05, 0.1):
            settings[f"trait-{label}/rho{rho}"] = Settings(rho=rho, trait_kinds=kinds)
    for rho in (0.05, 0.1):
        settings[f"carry/rho{rho}"] = Settings(rho=rho, carry=0.5)
    for carry in (0.1, 0.2):
        settings[f"carry-{carry}/rho0.1"] = Settings(rho=0.1, carry=carry)
    settings["mix/rho0.0"] = Settings(mix=0.5)
    settings["shift-proportional/rho0.0"] = Settings(cohort_shift=1 / 3)
    settings["shift-by-kind/rho0.0"] = Settings(cohort_shift=1 / 3, shift_by_kind=True)
    stress = Settings(kind_factor=STRESS_KIND_FACTOR, mix=STRESS_MIX)
    settings["stress/mix/rho0.0"] = stress
    settings["stress/shift-proportional/rho0.0"] = stress.with_(cohort_shift=1 / 3)
    settings["stress/shift-by-kind/rho0.0"] = stress.with_(cohort_shift=1 / 3, shift_by_kind=True)
    settings["fresh/rho0.2"] = Settings(rho=0.2, fresh_players=True)
    return settings


# ---------------------------------------------------------------- one corpus


@dataclass(frozen=True, slots=True)
class Rows:
    """One row per corpus, one column per cell (``CELLS``)."""

    covered: Bools
    width: Floats
    se: Floats
    negative: Bools
    """Two-way cells only: V came out negative and the fallback applied."""
    estimate: Floats
    truth: Floats
    uses_fallback: Bools
    """Per corpus: r_val's interval included zero, so the fallback shares apply."""
    players: Floats
    """Per corpus and test set: distinct players."""
    cancelled: Floats
    """Pigeonhole cells only: the share of resamples whose denominator is cancelled."""

    @property
    def corpora(self) -> int:
        return len(self.uses_fallback)


def _interval(variant: str, d: Data, resamples: int, rng: np.random.Generator) -> Interval:
    method = variant.split(":")[0]
    if method == "game_bootstrap":
        return game_bootstrap(d, resamples, rng)
    if method == "two_way":
        return two_way(d)
    return pigeonhole(d, resamples, rng)


def run_corpus(
    settings: Settings,
    root: int,
    k: int,
    population: dict[TestSetName, tuple[float, float]],
    resamples: int,
    test_sets: tuple[TestSetName, ...] = TEST_SETS,
    cells: tuple[int, ...] | None = None,
) -> dict[str, NDArray[Any]]:
    """Every cell of corpus ``k``, as one row of each column. Cells of test sets not in
    ``test_sets``, or not in ``cells`` if given, are left as NaN (and not covered)."""
    corpus = generate(settings, root, k, population)
    n = len(CELLS)
    out = {
        "covered": np.zeros(n, dtype=np.bool_),
        "width": np.full(n, np.nan),
        "se": np.full(n, np.nan),
        "negative": np.zeros(n, dtype=np.bool_),
        "estimate": np.full(n, np.nan),
        "truth": np.full(n, np.nan),
        "uses_fallback": np.array([corpus.uses_fallback]),
        "players": np.full(len(TEST_SETS), np.nan),
        "cancelled": np.full(n, np.nan),
    }
    for t, name in enumerate(TEST_SETS):
        if name not in test_sets:
            continue
        test = corpus.test_set(name)
        out["players"][t] = test.players
        truths = {"rq1": test.truth_rq1, "rq2": test.truth_rq2}
        for index, (cell_set, question, variant) in enumerate(CELLS):
            skip = index in NOT_RUN and not settings.mix
            if cell_set != name or skip or (cells is not None and index not in cells):
                continue
            d = data(test, question, fallback=variant.endswith(":fallback"))
            rng = np.random.default_rng(
                np.random.SeedSequence(root, spawn_key=(k, RESAMPLING, index))
            )
            interval = _interval(variant, d, resamples, rng)
            out["covered"][index] = interval.covers(truths[question])
            out["width"][index] = interval.width
            out["se"][index] = interval.se
            out["negative"][index] = interval.fallback
            out["estimate"][index] = interval.estimate
            out["truth"][index] = truths[question]
            if interval.cancelled is not None:
                out["cancelled"][index] = interval.cancelled
    return out


def _run_many(
    args: tuple[
        Settings,
        int,
        list[int],
        dict[TestSetName, tuple[float, float]],
        int,
        tuple[TestSetName, ...],
        tuple[int, ...] | None,
    ],
) -> list[dict[str, NDArray[Any]]]:
    settings, root, ks, population, resamples, test_sets, cells = args
    return [run_corpus(settings, root, k, population, resamples, test_sets, cells) for k in ks]


def run_setting(
    settings: Settings,
    root: int,
    corpora: int,
    resamples: int,
    workers: int = 1,
    test_sets: tuple[TestSetName, ...] = TEST_SETS,
    cells: tuple[int, ...] | None = None,
) -> Rows:
    """Corpora 0 to ``corpora`` - 1 of ``settings``, every cell or only ``cells``. The rows are
    the same for any number of ``workers``."""
    population = population_truths(settings, root)
    batches = [list(range(i, corpora, max(workers, 1) * 4)) for i in range(max(workers, 1) * 4)]
    jobs = [(settings, root, ks, population, resamples, test_sets, cells) for ks in batches if ks]
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(_run_many, jobs))
    else:
        results = [_run_many(job) for job in jobs]
    rows: dict[int, dict[str, NDArray[Any]]] = {}
    for ks, batch in zip((job[2] for job in jobs), results, strict=True):
        rows.update(zip(ks, batch, strict=True))
    ordered = [rows[k] for k in range(corpora)]

    def stack(key: str) -> NDArray[Any]:
        return np.stack([row[key] for row in ordered])

    return Rows(
        covered=stack("covered").astype(np.bool_),
        width=stack("width"),
        se=stack("se"),
        negative=stack("negative").astype(np.bool_),
        estimate=stack("estimate"),
        truth=stack("truth"),
        uses_fallback=stack("uses_fallback")[:, 0].astype(np.bool_),
        players=stack("players"),
        cancelled=stack("cancelled"),
    )


def merge(old: Rows, new: Rows, cells: tuple[int, ...]) -> Rows:
    """``old`` with ``cells`` taken from ``new``: the same corpora, run again for those cells
    only. Each corpus's own draws do not depend on the cells run, so the rest must match."""
    if old.corpora != new.corpora or not np.array_equal(old.uses_fallback, new.uses_fallback):
        raise ValueError("the rows are not of the same corpora")
    if not np.array_equal(old.players, new.players, equal_nan=True):
        raise ValueError("the rows are not of the same corpora")
    columns = list(cells)

    def take(a: NDArray[Any], b: NDArray[Any]) -> NDArray[Any]:
        out = a.copy()
        out[:, columns] = b[:, columns]
        return out

    return Rows(
        covered=take(old.covered, new.covered),
        width=take(old.width, new.width),
        se=take(old.se, new.se),
        negative=take(old.negative, new.negative),
        estimate=take(old.estimate, new.estimate),
        truth=take(old.truth, new.truth),
        uses_fallback=old.uses_fallback,
        players=old.players,
        cancelled=take(old.cancelled, new.cancelled),
    )


# ---------------------------------------------------------------- summaries


def column(cell: tuple[TestSetName, Question, str]) -> int:
    return CELLS.index(cell)


def chosen(
    rows: Rows, name: TestSetName, method: str
) -> tuple[Bools, Floats, Floats, Floats, Floats]:
    """RQ1's ``method`` with the shares each corpus's validation split chose: covered, width,
    se, estimate and truth, corpus by corpus."""
    estimated = column((name, "rq1", f"{method}:estimated"))
    fallback = column((name, "rq1", f"{method}:fallback"))
    pick = rows.uses_fallback

    def take(values: NDArray[Any]) -> NDArray[Any]:
        return np.where(pick, values[:, fallback], values[:, estimated])

    return (
        take(rows.covered),
        take(rows.width),
        take(rows.se),
        take(rows.estimate),
        take(rows.truth),
    )


@dataclass(frozen=True, slots=True)
class Coverage:
    """A cell's coverage over the corpora, with its Monte Carlo standard error."""

    coverage: float
    mc_se: float
    width: float
    """Mean width."""
    se2: float
    """Mean squared standard error."""
    corpora: int
    bias: float = float("nan")
    """Mean of estimate minus truth."""
    bias_mc_se: float = float("nan")
    """The bias's Monte Carlo standard error: sd(estimate - truth) / sqrt(corpora)."""
    rmse: float = float("nan")
    """Root mean square of estimate minus truth."""

    @staticmethod
    def of(
        covered: Iterable[bool] | np.ndarray,
        width: Floats,
        se: Floats,
        estimate: Floats | None = None,
        truth: Floats | None = None,
    ) -> Coverage:
        hits = np.asarray(covered, dtype=np.float64)
        n = len(hits)
        nan = float("nan")
        p = float(hits.mean()) if n else nan
        bias = bias_mc_se = rmse = nan
        if estimate is not None and truth is not None and n:
            error = np.asarray(estimate, dtype=np.float64) - np.asarray(truth, dtype=np.float64)
            bias = float(error.mean())
            bias_mc_se = float(error.std(ddof=1) / np.sqrt(n)) if n > 1 else nan
            rmse = float(np.sqrt(np.mean(np.square(error))))
        return Coverage(
            coverage=p,
            mc_se=float(np.sqrt(p * (1 - p) / n)) if n else nan,
            width=float(np.mean(width)) if n else nan,
            se2=float(np.mean(np.square(se))) if n else nan,
            corpora=n,
            bias=bias,
            bias_mc_se=bias_mc_se,
            rmse=rmse,
        )


def cell_coverage(rows: Rows) -> dict[str, Coverage]:
    """Every cell's coverage, the chosen-share RQ1 cells included (``.../two_way:chosen``)."""
    out: dict[str, Coverage] = {}
    for index, cell in enumerate(CELLS):
        if np.isnan(rows.width[:, index]).all():
            continue
        out[cell_name(cell)] = Coverage.of(
            rows.covered[:, index],
            rows.width[:, index],
            rows.se[:, index],
            rows.estimate[:, index],
            rows.truth[:, index],
        )
    for name in TEST_SETS:
        if f"{name}/rq1/game_bootstrap" not in out:
            continue
        out[f"{name}/rq1/two_way:chosen"] = Coverage.of(*chosen(rows, name, "two_way"))
    return out


def cancelled_denominators(rows: Rows) -> dict[str, tuple[float, float]]:
    """For each pigeonhole cell: the mean share of resamples whose denominator is cancelled, and
    the largest in any corpus. A check that should read zero for the cells used (decided 9
    December)."""
    out: dict[str, tuple[float, float]] = {}
    for index, cell in enumerate(CELLS):
        values = rows.cancelled[:, index]
        if not cell[2].startswith("pigeonhole") or np.isnan(values).all():
            continue
        out[cell_name(cell)] = (float(np.nanmean(values)), float(np.nanmax(values)))
    return out


def _cancelled(check: tuple[float, float] | list[float]) -> str:
    mean, largest = check
    return f"{100 * mean:.3f}% (max {100 * largest:.2f}%)"


def negative_share(rows: Rows) -> dict[str, tuple[float, float, float]]:
    """For each two-way cell: how often V came out negative, and coverage with and without
    the fallback (item 3: reported separately)."""
    out: dict[str, tuple[float, float, float]] = {}
    for index, cell in enumerate(CELLS):
        if not cell[2].startswith("two_way") or np.isnan(rows.width[:, index]).all():
            continue
        negative = rows.negative[:, index]
        covered = rows.covered[:, index]
        with_fallback = float(covered[negative].mean()) if negative.any() else float("nan")
        without = float(covered[~negative].mean()) if (~negative).any() else float("nan")
        out[cell_name(cell)] = (float(negative.mean()), with_fallback, without)
    return out


@dataclass(frozen=True, slots=True)
class Paired:
    """Coverage in setting A minus setting B, on paired corpora (item 6): b corpora covered
    only in A, c only in B, standard error sqrt(b + c) / R (McNemar)."""

    difference: float
    se: float
    only_a: int
    only_b: int
    coverage_a: float = float("nan")
    coverage_b: float = float("nan")

    @staticmethod
    def of(a: Bools, b: Bools) -> Paired:
        a, b = np.asarray(a, dtype=bool), np.asarray(b, dtype=bool)
        if len(a) != len(b):
            raise ValueError("paired runs need the same corpora")
        only_a = int((a & ~b).sum())
        only_b = int((b & ~a).sum())
        n = len(a)
        return Paired(
            (only_a - only_b) / n,
            float(np.sqrt(only_a + only_b)) / n,
            only_a,
            only_b,
            float(a.mean()),
            float(b.mean()),
        )

    @property
    def lower_by_more_than_twice(self) -> bool:
        """A's coverage is lower than B's by more than twice the standard error."""
        return self.difference < -2 * self.se


def shift_decision(proportional: Rows, by_kind: Rows) -> dict[str, object]:
    """Item 6's cascade for the held-out cohort: are the estimated exposures safe when the
    shift differs by kind? If not, are the fallback shares? If neither, report both intervals.
    Also what is needed to read it: the cohort's RQ1 truth in each run and their relative gap
    (a by-kind shift nearly proportional to the other cannot tell the shares apart), and how
    often each run's validation split chose the fallback shares (a change there moves coverage
    for a reason other than the shift).
    """

    def paired(shares: str) -> Paired:
        index = column(("cohort", "rq1", f"two_way:{shares}"))
        return Paired.of(by_kind.covered[:, index], proportional.covered[:, index])

    estimated, fallback = paired("estimated"), paired("fallback")
    pigeonhole_index = column(("cohort", "rq1", "pigeonhole:fallback"))
    pigeonhole = Paired.of(
        by_kind.covered[:, pigeonhole_index], proportional.covered[:, pigeonhole_index]
    )
    if not estimated.lower_by_more_than_twice:
        use = "estimated"
    elif not fallback.lower_by_more_than_twice:
        use = "fallback"
    else:
        use = "both: the game bootstrap's interval beside the wider two-way interval"
    truth = column(("cohort", "rq1", "game_bootstrap"))
    truth_proportional = float(np.mean(proportional.truth[:, truth]))
    truth_by_kind = float(np.mean(by_kind.truth[:, truth]))
    difference = abs(truth_by_kind - truth_proportional)
    if truth_proportional:
        gap = difference / abs(truth_proportional)
    else:
        gap = 0.0 if difference == 0 else float("inf")
    return {
        "estimated": estimated,
        "fallback": fallback,
        "pigeonhole": pigeonhole,
        "use": use,
        "truth_proportional": truth_proportional,
        "truth_by_kind": truth_by_kind,
        "truth_gap": gap,
        "near_proportional": gap < NEAR_PROPORTIONAL,
        "fallback_shares_proportional": float(proportional.uses_fallback.mean()),
        "fallback_shares_by_kind": float(by_kind.uses_fallback.mean()),
    }


def decision(coverage: dict[str, dict[str, Coverage]]) -> dict[str, dict[str, object]]:
    """The decision rule (8 December): if the game bootstrap's coverage is below 93% at any
    rho >= 0.05 for a test set, for RQ1 or RQ2, report the two-way interval beside the planned
    one for that test set and question. Applied over the expected participation shapes; the
    extreme shape is shown beside it."""
    out: dict[str, dict[str, object]] = {}
    for name in TEST_SETS:
        for question in QUESTIONS:
            cell = f"{name}/{question}/game_bootstrap"
            worst: dict[str, tuple[float, str]] = {}
            for setting, cells in coverage.items():
                if not setting.startswith("central/") or cell not in cells:
                    continue
                shape = float(setting.split("/")[1][1:])
                rho = float(setting.split("/")[2][3:])
                if rho < RULE_RHO:
                    continue
                group = "expected" if shape in EXPECTED_SHAPES else "extreme"
                value = cells[cell].coverage
                if group not in worst or value < worst[group][0]:
                    worst[group] = (value, setting)
            if "expected" not in worst:
                continue
            out[f"{name}/{question}"] = {
                "worst": worst["expected"],
                "worst_extreme": worst.get("extreme"),
                "report_two_way": worst["expected"][0] < RULE_COVERAGE,
            }
    return out


def checks(results: dict[str, Rows]) -> dict[str, object]:
    """Item 6's checks of the simulation itself, as numbers to read."""
    out: dict[str, object] = {}
    base = results.get("central/p1.0/rho0.0")
    if base is not None:
        cov = cell_coverage(base)
        out["rho0_game_bootstrap"] = {
            key: cov[key].coverage for key in cov if key.endswith("/game_bootstrap")
        }
        out["rho0_variance_ratio"] = {
            f"{name}/{q}": cov[f"{name}/{q}/two_way" + (":estimated" if q == "rq1" else "")].se2
            / cov[f"{name}/{q}/game_bootstrap"].se2
            for name in TEST_SETS
            for q in QUESTIONS
            if f"{name}/{q}/game_bootstrap" in cov
        }
        out["pilot_se_ratio"] = {
            q: float(np.sqrt(cov[f"cohort/{q}/game_bootstrap"].se2)) / PILOT_SE[q]
            for q in QUESTIONS
            if f"cohort/{q}/game_bootstrap" in cov
        }
    fresh = results.get("fresh/rho0.2")
    if fresh is not None:
        cov = cell_coverage(fresh)
        out["fresh_game_bootstrap"] = {
            key: cov[key].coverage for key in cov if key.endswith("/game_bootstrap")
        }
    strong = results.get("central/p1.0/rho0.1")
    if strong is not None:
        cov = cell_coverage(strong)
        if "cohort/rq1/game_bootstrap" in cov and "in_population/rq1/game_bootstrap" in cov:
            out["cohort_worse_than_in_population"] = {
                q: (
                    cov[f"cohort/{q}/game_bootstrap"].coverage,
                    cov[f"in_population/{q}/game_bootstrap"].coverage,
                )
                for q in QUESTIONS
            }
    used = [index for index in PIGEONHOLE_CELLS if index not in NOT_RUN]
    largest = [
        float(np.nanmax(rows.cancelled[:, used]))
        for rows in results.values()
        if not np.isnan(rows.cancelled[:, used]).all()
    ]
    if largest:
        out["pigeonhole_cancelled_max"] = max(largest)
    for setting, key in (
        ("mix/rho0.0", "mix_width_estimated_over_fallback"),
        ("stress/mix/rho0.0", "stress_mix_width_estimated_over_fallback"),
    ):
        mix = results.get(setting)
        if mix is None:
            continue
        cov = cell_coverage(mix)
        if "cohort/rq1/two_way:estimated" in cov:
            out[key] = {
                name: cov[f"{name}/rq1/two_way:estimated"].width
                / cov[f"{name}/rq1/two_way:fallback"].width
                for name in TEST_SETS
                if f"{name}/rq1/two_way:estimated" in cov
            }
        if "cohort/rq1/pigeonhole:estimated" in cov:
            out[key.replace("mix_width", "mix_pigeonhole_width")] = {
                name: cov[f"{name}/rq1/pigeonhole:estimated"].width
                / cov[f"{name}/rq1/pigeonhole:fallback"].width
                for name in TEST_SETS
                if f"{name}/rq1/pigeonhole:estimated" in cov
            }
    return out


def setting_evidence(rows: Rows) -> dict[str, Any]:
    """The corpus-by-corpus evidence of ``evidence`` for one setting's rows."""
    out: dict[str, Any] = {"fallback_split": {}, "where_lost": {}, "cancellation": {}}
    for name in TEST_SETS:
        if np.isnan(rows.width[:, column((name, "rq1", "game_bootstrap"))]).all():
            continue
        covered, _, se, estimate, truth = chosen(rows, name, "two_way")
        estimated = rows.covered[:, column((name, "rq1", "two_way:estimated"))]
        out["fallback_split"][f"{name}/rq1/two_way:chosen"] = evidence.fallback_split(
            covered, estimated, rows.uses_fallback
        )
        out["where_lost"][f"{name}/rq1/two_way:chosen"] = evidence.where_lost(
            covered, se, estimate - truth
        )
        crossed: tuple[tuple[Question, str], ...] = (
            ("rq1", "pigeonhole:fallback"),
            ("rq2", "two_way"),
            ("rq2", "pigeonhole"),
        )
        for question, variant in crossed:
            index = column((name, question, variant))
            out["where_lost"][f"{name}/{question}/{variant}"] = evidence.where_lost(
                rows.covered[:, index],
                rows.se[:, index],
                rows.estimate[:, index] - rows.truth[:, index],
            )
    for index in PIGEONHOLE_CELLS:
        values = rows.cancelled[:, index]
        if index in NOT_RUN or np.isnan(values).all():
            continue
        out["cancellation"][cell_name(CELLS[index])] = evidence.cancellation(
            rows.covered[:, index], values
        )
    gb = column(("cohort", "rq1", "game_bootstrap"))
    if not np.isnan(rows.width[:, gb]).all():
        _, _, se_two_way, _, _ = chosen(rows, "cohort", "two_way")
        out["equivalence"] = evidence.equivalence(
            rows.estimate[:, gb],
            rows.truth[:, gb],
            rows.se[:, gb],
            se_two_way,
            rows.se[:, column(("cohort", "rq1", "pigeonhole:fallback"))],
        )
    return out


def mean_players(rows: Rows) -> dict[TestSetName, float]:
    return {
        name: float(np.nanmean(rows.players[:, t]))
        for t, name in enumerate(TEST_SETS)
        if not np.isnan(rows.players[:, t]).all()
    }


# ---------------------------------------------------------------- the report


def summarize(results: dict[str, Rows]) -> dict[str, Any]:
    """Everything the write-up needs (item 7), as plain data for JSON."""
    coverage = {name: cell_coverage(rows) for name, rows in results.items()}
    summary: dict[str, Any] = {
        "settings": {
            name: {
                "corpora": rows.corpora,
                "coverage": {cell: asdict(value) for cell, value in coverage[name].items()},
                "negative_v": negative_share(rows),
                "cancelled": cancelled_denominators(rows),
                "players": mean_players(rows),
                "fallback_shares": float(rows.uses_fallback.mean()),
                "evidence": setting_evidence(rows),
            }
            for name, rows in results.items()
        },
        "decision": decision(coverage),
        "checks": checks(results),
    }
    shifts: dict[str, Any] = {}
    for calibration, (proportional_name, by_kind_name, about) in SHIFT_PAIRS.items():
        proportional = results.get(proportional_name)
        by_kind = results.get(by_kind_name)
        if proportional is None or by_kind is None:
            continue
        shift = shift_decision(proportional, by_kind)
        setting = grid().get(proportional_name)
        shifts[calibration] = {
            "about": about,
            "asks_share": setting.asks_share() if setting is not None else float("nan"),
            "settings": [proportional_name, by_kind_name],
            **{
                key: asdict(value) if isinstance(value, Paired) else value
                for key, value in shift.items()
            },
        }
    if shifts:
        summary["shift"] = shifts
    return summary


def _pct(value: float) -> str:
    return "n/a" if value != value else f"{100 * value:.1f}%"  # NaN check


def _over_limit(setting: dict[str, Any], cell: str) -> str:
    found = setting.get("evidence", {}).get("cancellation", {}).get(cell)
    if not found or not found["corpora_over_limit"]:
        return ""
    return (
        f"; {found['corpora_over_limit']} corpora over 2.5%, covered "
        f"{_pct(found['coverage_over_limit'])}"
    )


def _evidence_markdown(summary: dict[str, Any]) -> list[str]:
    """The corpus-by-corpus evidence (``evidence``) for ``EVIDENCE_SETTINGS``."""
    settings = summary["settings"]
    shown = [name for name in EVIDENCE_SETTINGS if "evidence" in settings.get(name, {})]
    lines: list[str] = []
    equivalence = [
        (name, settings[name]["evidence"]["equivalence"])
        for name in settings
        if name.startswith("central/") and "equivalence" in settings[name].get("evidence", {})
    ]
    if equivalence:
        lines += [
            "## The cohort's equivalence rule (Research Questions §6)",
            "",
            f"Cohort, RQ1: the share of corpora in which a true gain of zero passes, both 90% "
            f"intervals inside +-{evidence.MARGIN} bits per card. The estimate's error is "
            "shifted to a true gain of zero. The two-way 90% interval is exact from its "
            "standard error; the game bootstrap's and the pigeonhole's are taken as normal "
            "from their standard deviations of resampled ratios.",
            "",
            "| Setting | Game-level interval alone | With the two-way interval | With the "
            "pigeonhole interval |",
            "|---|---|---|---|",
        ]
        lines += [
            f"| {name} | {_pct(e['game_level'])} | {_pct(e['with_two_way'])} | "
            f"{_pct(e['with_pigeonhole'])} |"
            for name, e in equivalence
        ]
        lines.append("")
    if shown:
        lines += [
            "## The fallback shares, corpus by corpus",
            "",
            "The chosen two-way interval's coverage where each corpus's validation split chose "
            "the fallback shares and where it did not, and the estimated shares' coverage in "
            "the same fallback corpora: a difference between the last two is the share "
            "method's; a difference between the first and the third is the corpora's.",
            "",
            "| Setting | Cell | Fallback corpora | Coverage there | Estimated shares there "
            "| Other corpora | Coverage there |",
            "|---|---|---|---|---|---|---|",
        ]
        for name in shown:
            for cell, f in settings[name]["evidence"]["fallback_split"].items():
                lines.append(
                    f"| {name} | {cell} | {f['fallback_corpora']} | "
                    f"{_pct(f['coverage_fallback'])} | {_pct(f['coverage_estimated_there'])} | "
                    f"{f['other_corpora']} | {_pct(f['coverage_other'])} |"
                )
        lines += [
            "",
            "## Where the crossed intervals lose coverage",
            "",
            "Whether an interval is narrow where the error is large: the correlation of its "
            "standard error with the absolute error, and its coverage in the quarter of corpora "
            "with the smallest standard errors against the other three quarters.",
            "",
            "| Setting | Cell | corr(SE, abs error) | Coverage, smallest-SE quarter | Coverage, "
            "rest |",
            "|---|---|---|---|---|",
        ]
        for name in shown:
            for cell, w in settings[name]["evidence"]["where_lost"].items():
                if not cell.startswith("cohort/"):
                    continue
                lines.append(
                    f"| {name} | {cell} | {w['corr_se_abs_error']:+.2f} | "
                    f"{_pct(w['coverage_smallest_se_quarter'])} | {_pct(w['coverage_rest'])} |"
                )
        lines.append("")
    centred = summary.get("centred")
    if centred:
        lines += [
            "## Scores centred (item 6)",
            "",
            "With no lasting traits, a cohort player's summed RQ1 score should not grow with "
            "the number of games they play. Slope of the summed score on games played, through "
            "the origin, as a fraction of a player observation's mean gain, with its standard "
            "error; noisy corpora, shares estimated on each corpus's own validation split. The "
            "fallback shares give every card-decision to the players while the simulated "
            "game-level observation carries some of the gain, so their scores drift down by "
            "construction: an artefact of the simulation, since a real game's opening gain is "
            "about zero.",
            "",
            "| Setting | Corpora | Estimated shares | Fallback shares |",
            "|---|---|---|---|",
        ]
        for name, c in centred["settings"].items():
            e, f = c["estimated"], c["fallback"]
            lines.append(
                f"| {name} | {centred['corpora']} | {e['slope']:+.4f} ({e['se']:.4f}) | "
                f"{f['slope']:+.4f} ({f['se']:.4f}) |"
            )
        lines.append("")
    return lines


def markdown(summary: dict[str, Any]) -> str:
    """The summary as Markdown tables, for docs/ and for Dr. Hany."""
    lines = ["# SS1: coverage of the three interval methods", ""]
    lines += [
        "## The decision rule (8 December)",
        "",
        "Game bootstrap coverage below 93% at any rho >= 0.05, over the expected "
        "participation shapes (0.5, 1.0, 1.5); the extreme shape (2.5) beside it.",
        "",
        "| Test set / question | Worst coverage | Setting | Extreme shape | Two-way beside it? |",
        "|---|---|---|---|---|",
    ]
    for key, row in summary["decision"].items():
        worst, where = row["worst"]
        extreme = row["worst_extreme"]
        lines.append(
            f"| {key} | {_pct(worst)} | {where} | "
            f"{_pct(extreme[0]) if extreme else 'n/a'} | "
            f"{'yes' if row['report_two_way'] else 'no'} |"
        )
    if "shift" in summary:
        lines += [
            "",
            "## A shift by kind of event (item 6)",
            "",
            "Cohort, RQ1, no lasting traits: the cohort's gain a third above the validation "
            "split's, in every kind of event (proportional) or in asks only (by kind). Two-way "
            "coverage by kind minus proportional, on paired corpora; b and c count the corpora "
            "covered only by kind and only proportional.",
        ]
        for calibration, shift in summary["shift"].items():
            proportional_name, by_kind_name = shift["settings"]
            lines += [
                "",
                f"### Calibration: {calibration}",
                "",
                f"{shift['about'][0].upper()}{shift['about'][1:]}. Asks carry "
                f"{_pct(shift['asks_share'])} of the expected gain.",
                "",
                "| Run | Setting | Cohort truth, RQ1 | Fallback shares used |",
                "|---|---|---|---|",
                f"| proportional | {proportional_name} | {shift['truth_proportional']:.5f} | "
                f"{_pct(shift['fallback_shares_proportional'])} |",
                f"| by kind | {by_kind_name} | {shift['truth_by_kind']:.5f} | "
                f"{_pct(shift['fallback_shares_by_kind'])} |",
                "",
                f"The truths differ by {_pct(shift['truth_gap'])}"
                + (
                    ", so a shift confined to asks is nearly proportional here, and the "
                    "comparison below cannot tell the shares apart."
                    if shift["near_proportional"]
                    else "."
                ),
                "",
                "| Shares | Coverage, proportional | Coverage, by kind | Difference | SE | b | c "
                "| Lower by more than 2 SE? |",
                "|---|---|---|---|---|---|---|---|",
            ]
            labels = {
                "estimated": "two-way, estimated shares",
                "fallback": "two-way, fallback shares",
                "pigeonhole": "pigeonhole (fallback shares; not part of the rule)",
            }
            for shares, label in labels.items():
                p = shift.get(shares)
                if p is None:
                    continue
                lower = p["difference"] < -2 * p["se"]
                lines.append(
                    f"| {label} | {_pct(p['coverage_b'])} | {_pct(p['coverage_a'])} | "
                    f"{100 * p['difference']:+.2f} pts | {100 * p['se']:.2f} pts | "
                    f"{p['only_a']} | {p['only_b']} | {'yes' if lower else 'no'} |"
                )
            est, fb = shift["estimated"], shift["fallback"]
            if fb["difference"] < -2 * fb["se"] and not est["difference"] < -2 * est["se"]:
                lines += [
                    "",
                    f"The fallback shares fail the rule: their two-way coverage drops "
                    f"{-100 * fb['difference']:.2f} points against their own proportional run, "
                    f"from {_pct(fb['coverage_b'])} to {_pct(fb['coverage_a'])}. The cascade "
                    "does not reach them, since the estimated shares pass.",
                ]
            use = f"Use: **{shift['use']}**"
            if shift["near_proportional"]:
                use += ", though only because the two runs barely differ here"
            lines += ["", use + "."]
    lines += ["", "## Checks of the simulation (item 6)", "", "```"]
    lines += [f"{key}: {value}" for key, value in summary["checks"].items()]
    lines += ["```", ""]
    lines += _evidence_markdown(summary)
    lines += [
        "## Coverage by setting",
        "",
        "MC SE is the Monte Carlo standard error of the coverage, in points. RMS SE is the root "
        "mean square of each interval's standard error. The pigeonhole bootstrap reweights the "
        "ratio; for RQ1 it uses the fallback shares, card-decision counts, so its denominators "
        "do not cancel (decided 9 December). Cancelled is the share of its resamples whose "
        "denominator keeps less than half the share of its mass, sum(w d) / sum(w |d|), that "
        "the observed one keeps, mean over corpora and the largest in any one: a check that "
        "should read zero wherever the pigeonhole bootstrap is used. Bias is the "
        "mean of estimate minus truth, with its Monte Carlo standard error in brackets, and "
        "RMSE the root mean square of it: they show whether coverage is lost to a shifted "
        "estimate or to an interval that is too narrow.",
        "",
    ]
    for name, setting in summary["settings"].items():
        players = ", ".join(f"{k} {v:.0f}" for k, v in setting["players"].items())
        lines += [
            f"### {name}",
            "",
            f"{setting['corpora']} corpora; fallback shares in "
            f"{_pct(setting['fallback_shares'])}; distinct players: {players}.",
            "",
            "| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        negative = setting["negative_v"]
        small = setting.get("cancelled", {})
        for cell, c in setting["coverage"].items():
            share = negative.get(cell)
            rms = f"{c['se2'] ** 0.5:.5f}"
            check = small.get(cell)
            lines.append(
                f"| {cell} | {_pct(c['coverage'])} | {100 * c['mc_se']:.1f} | "
                f"{c['width']:.5f} | {rms} | {c['bias']:+.5f} ({c['bias_mc_se']:.5f}) | "
                f"{c['rmse']:.5f} | {_pct(share[0]) if share else ''} | "
                f"{_cancelled(check) if check else ''}"
                f"{_over_limit(setting, cell)} |"
            )
        lines.append("")
    return "\n".join(lines)


def settings_hash(settings: Settings) -> str:
    """A short fingerprint of a setting's definition, saved with its rows, so a setting whose
    definition changes under the same name is run again rather than read back."""
    fields = {k: v for k, v in asdict(settings).items() if k != "labels"}
    return hashlib.sha256(repr(sorted(fields.items())).encode()).hexdigest()[:16]


def matches(saved: dict[str, Any], meta: dict[str, Any], keys: tuple[str, ...]) -> bool:
    """Whether saved rows agree with ``meta`` on ``keys``. A saved file from before the settings
    fingerprint existed agrees on it by default."""
    for key in keys:
        if key == "settings" and key not in saved:
            continue
        if saved.get(key) != meta.get(key):
            return False
    return True


def save(rows: Rows, path: str, meta: dict[str, Any]) -> None:
    np.savez_compressed(
        path, **{k: getattr(rows, k) for k in Rows.__slots__}, meta=json.dumps(meta)
    )


def load(path: str) -> tuple[Rows, dict[str, Any]]:
    with np.load(path) as f:
        fields = {k: f[k] for k in Rows.__slots__ if k in f.files}
        if "cancelled" not in fields:  # saved before the check existed
            fields["cancelled"] = np.full(f["width"].shape, np.nan)
        rows = Rows(**fields)
        return rows, json.loads(str(f["meta"]))
