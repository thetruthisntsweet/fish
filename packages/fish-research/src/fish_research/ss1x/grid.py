"""The SS1 extension's grid (D142, D143; docs/ss1x.md §2), fixed before any run.

**Cells.** Participation shapes 0.5, 1.0 and 1.5 crossed with rho 0, 0.02, 0.05, 0.1 and 0.2:
15 cells.

**Expected settings, 195**: in each cell the complete null (all three hypotheses true nulls)
and the 6 partial nulls (each non-empty proper subset of the three true), the false nulls at
1x and 3x their MDE: 1 + 6 x 2 = 13 a cell.

**All-alternative, 15**: in each cell every hypothesis false at 1x its MDE (power).

**Equivalence, 135**: in each cell RQ1's cohort gain at theta = 0, ±0.5, ±0.9, ±1 and ±1.25 x
delta*,
delta* the cell's population margin, with H2a and H2c true nulls.

**Stress, 8, reported only**: at rho 0.1, shape 1.0 (except the first), the complete null and the
all-alternative configuration, for each of participation shape 2.5, informative
participation (kappa 0.3), carryover (0.2) and a cohort with twice the training split's rho.

**Effects.** H1a's is the cohort's gain per card-decision (``cohort_shift = theta/mu - 1``), H2a's
the cohort's leakage per action (``cohort_leak``), H2c's the cohort's leakage less B2's
(``b2_leak = cohort_leak - theta``). A cell's MDEs are 2.49 (one-sided: H1a, H2a) or 2.80
(two-sided: H2c) times the mean two-way standard error over the calibration batch's
complete-null corpora, and delta* = max(0.0140, 2.80 x the standard deviation of their cohort RQ1
ratio) (``calibrate``, docs/ss1x-calibration.json).

**Seeds.** Each batch's root seed is derived from its name: the first 8 bytes, big-endian, of
SHA-256 of ``fish-ss1x-<batch>``, so none was chosen. The batches of D148 (``POOLED``) pool two
roots, ``<batch>/1`` and ``<batch>/2``: replication k < 4,000 is corpus k from the first and
replication k >= 4,000 is corpus k - 4,000 from the second (``source``).
"""

import hashlib
import itertools
import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

import numpy as np

from fish_research.confirmatory.family import FAMILY, Hypothesis
from fish_research.confirmatory.procedure import from_ss1
from fish_research.confirmatory.twoway import one_sided, two_sided
from fish_research.ss1.corpus import generate
from fish_research.ss1.settings import Settings

type Batch = Literal[
    "calibration",
    "selection",
    "validation",
    "explore",
    "selection-2",
    "validation-2",
    "explore-2",
    "selection-3",
    "validation-3",
]
type Kind = Literal["expected", "all-alternative", "equivalence", "stress"]

SHAPES: Final = (0.5, 1.0, 1.5)
RHOS: Final = (0.0, 0.02, 0.05, 0.1, 0.2)
CELLS: Final = tuple(itertools.product(SHAPES, RHOS))
MULTIPLES: Final = (1.0, 3.0)
THETAS: Final = (0.0, 0.5, -0.5, 0.9, -0.9, 1.0, -1.0, 1.25, -1.25)
"""Equivalence settings' theta, as multiples of delta*."""
MDE_Z: Final[dict[Hypothesis, float]] = {"H1a": 2.49, "H2a": 2.49, "H2c": 2.80}
CALIBRATION_CORPORA: Final = 500
REPLICATIONS: Final = 4_000
FLOOR: Final = 0.0140
STRESS: Final[dict[str, dict[str, float]]] = {
    "shape 2.5": {"participation": 2.5},
    "informative 0.3": {"informative": 0.3},
    "carryover 0.2": {"carry": 0.2},
    "cohort rho x2": {"cohort_rho": 0.2},
}
STRESS_CELL: Final = (1.0, 0.1)


POOLED: Final[dict[str, int]] = {
    "selection-2": 2, "validation-2": 2, "selection-3": 2, "validation-3": 2,
}  # fmt: skip
"""D148's and D150's batches and the number of roots each pools."""
PER_ROOT: Final = REPLICATIONS


def root(batch: str) -> int:
    """The root seed of a batch, or of one part of a pooled batch, derived from its name."""
    digest = hashlib.sha256(f"fish-ss1x-{batch}".encode("ascii")).digest()
    return int.from_bytes(digest[:8], "big")


def source(batch: str, k: int) -> tuple[int, int]:
    """(root, corpus number) of replication ``k`` of ``batch``."""
    if batch not in POOLED:
        return root(batch), k
    part, local = divmod(k, PER_ROOT)
    if not 0 <= part < POOLED[batch]:
        raise ValueError(f"{batch} pools {POOLED[batch]} x {PER_ROOT} replications; k = {k}")
    return root(f"{batch}/{part + 1}"), local


@dataclass(frozen=True, slots=True)
class Calibration:
    """One cell's MDEs and population margin."""

    mde: dict[Hypothesis, float]
    delta: float
    """delta*: max(0.0140, 2.80 x the SD of the cohort's RQ1 ratio)."""


@dataclass(frozen=True, slots=True)
class Setting:
    """One setting of the grid."""

    name: str
    kind: Kind
    cell: tuple[float, float]
    effects: dict[Hypothesis, float]
    """Each hypothesis's true effect in the cohort; 0 is a true null."""
    settings: Settings
    bootstrap: bool
    """Whether the game-level bootstrap runs: only the equivalence settings need it."""
    delta: float
    """The cell's delta*, for judging false equivalence declarations."""

    @property
    def true_nulls(self) -> tuple[Hypothesis, ...]:
        return tuple(h for h in FAMILY if self.effects[h] == 0)


def settings_for(base: Settings, effects: dict[Hypothesis, float]) -> Settings:
    """``base`` with the cohort's effects set: H1a's gain, H2a's leakage, H2c's difference."""
    leak = effects["H2a"]
    return base.with_(
        cohort_shift=effects["H1a"] / base.mu - 1.0,
        cohort_leak=leak,
        b2_leak=leak - effects["H2c"],
    )


def base_settings(cell: tuple[float, float], **extra: float) -> Settings:
    shape, rho = cell
    return Settings(participation=shape, rho=rho).with_(**extra)


NULL: Final[dict[Hypothesis, float]] = dict.fromkeys(FAMILY, 0.0)


def calibrate_cell(cell: tuple[float, float], corpora: int = CALIBRATION_CORPORA) -> Calibration:
    """Measure a cell's MDEs and delta* on complete-null corpora from the calibration root."""
    settings = settings_for(base_settings(cell), NULL)
    se: dict[Hypothesis, list[float]] = {h: [] for h in FAMILY}
    ratios: list[float] = []
    for k in range(corpora):
        cohort = generate(settings, root("calibration"), k).test_set("cohort")
        obs = {"H1a": from_ss1(cohort, "rq1"), "H2a": from_ss1(cohort, "rq2"),
               "H2c": from_ss1(cohort, "h2c")}  # fmt: skip
        se["H1a"].append(one_sided(obs["H1a"]).se)
        se["H2a"].append(one_sided(obs["H2a"]).se)
        se["H2c"].append(two_sided(obs["H2c"]).se)
        ratios.append(obs["H1a"].total / obs["H1a"].denominator)
    mde: dict[Hypothesis, float] = {h: MDE_Z[h] * float(np.nanmean(se[h])) for h in FAMILY}
    delta = max(FLOOR, 2.80 * float(np.std(ratios, ddof=1)))
    return Calibration(mde, delta)


def write_calibration(path: Path, corpora: int = CALIBRATION_CORPORA) -> None:
    """Calibrate every cell and write the result as JSON, refusing to overwrite."""
    data = {
        f"{shape}/{rho}": {"mde": c.mde, "delta": c.delta}
        for shape, rho in CELLS
        for c in [calibrate_cell((shape, rho), corpora)]
    }
    with path.open("x", encoding="utf-8") as file:
        json.dump({"corpora": corpora, "root": str(root("calibration")), "cells": data},
                  file, indent=1)  # fmt: skip
        file.write("\n")


def read_calibration(path: Path) -> dict[tuple[float, float], Calibration]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict[tuple[float, float], Calibration] = {}
    for key, value in data["cells"].items():
        shape, rho = (float(v) for v in key.split("/"))
        mde: dict[Hypothesis, float] = {h: float(value["mde"][h]) for h in FAMILY}
        out[(shape, rho)] = Calibration(mde, float(value["delta"]))
    return out


def _effects(
    mde: dict[Hypothesis, float], false: tuple[Hypothesis, ...], k: float
) -> dict[Hypothesis, float]:
    return {h: (k * mde[h] if h in false else 0.0) for h in FAMILY}


def grid(calibration: dict[tuple[float, float], Calibration]) -> Iterator[Setting]:
    """Every setting, in a fixed order."""
    for cell in CELLS:
        c = calibration[cell]
        base = base_settings(cell)
        tag = f"shape {cell[0]}, rho {cell[1]}"
        yield Setting(f"{tag}: complete null", "expected", cell, NULL,
                      settings_for(base, NULL), False, c.delta)  # fmt: skip
        for size in (1, 2):
            for false in itertools.combinations(FAMILY, size):
                for k in MULTIPLES:
                    effects = _effects(c.mde, false, k)
                    yield Setting(f"{tag}: {'+'.join(false)} false at {k:g}x", "expected", cell,
                                  effects, settings_for(base, effects), False, c.delta)  # fmt: skip
        effects = _effects(c.mde, FAMILY, 1.0)
        yield Setting(f"{tag}: all false at 1x", "all-alternative", cell, effects,
                      settings_for(base, effects), False, c.delta)  # fmt: skip
        for m in THETAS:
            effects: dict[Hypothesis, float] = {**NULL, "H1a": m * c.delta}
            yield Setting(f"{tag}: theta {m:+g} delta", "equivalence", cell, effects,
                          settings_for(base, effects), True, c.delta)  # fmt: skip
    c = calibration[STRESS_CELL]
    for label, extra in STRESS.items():
        cell = (extra.get("participation", STRESS_CELL[0]), STRESS_CELL[1])
        base = base_settings(STRESS_CELL, **extra)
        for effects, what in (
            (NULL, "complete null"),
            (_effects(c.mde, FAMILY, 1.0), "all false at 1x"),
        ):
            yield Setting(f"stress {label}: {what}", "stress", cell, effects,
                          settings_for(base, effects), False, c.delta)  # fmt: skip
