"""Judging a batch and summarising it (docs/ss1x.md §3 to §6), from the stored arrays.

For the selection and validation batches the summary carries the reference rule's outcome. For
every batch it gives, per variant, the settings that fail each criterion, and per cell of the
grid the worst value of each criterion over the cell's judged settings. Corpora are paired
across settings, so settings of one cell share their draws (H2c's null draws are identical):
a cell's worst value is the number to read, not a count of failing settings.
"""

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from fish_research.confirmatory.family import FAMILY
from fish_research.ss1x.criteria import (
    COVERAGE,
    Failure,
    Outcome,
    allowance,
    choose,
    confirm,
    failed,
    measures,
)
from fish_research.ss1x.grid import POOLED, Batch, Setting
from fish_research.ss1x.run import D142, load_arrays, variants

type Cell = tuple[float, float]

REPORTED_ONLY: dict[str, frozenset[Cell]] = {
    "validation-2": frozenset((1.5, rho) for rho in (0.0, 0.02, 0.05, 0.1, 0.2)),
}
"""Cells a batch measures and reports but does not judge (D149: validation batch 2 names the
shape-1.5 cells in advance as known to be marginal for option 1)."""

CRITERIA: tuple[str, ...] = (
    *(f"Type I error of {h}" for h in FAMILY),
    "family-wise error",
    *(f"coverage of {h}" for h in FAMILY),
    "false equivalence",
)


@dataclass(frozen=True, slots=True)
class Summary:
    variants: tuple[str, ...]
    failures: dict[str, list[Failure]]
    """By variant."""
    outcome: Outcome | None
    """The rule's outcome: D142's reference rule for selection and validation batch 1, D148's
    for the pooled batches; None for the exploratory batch."""
    limit: float | None
    noted: dict[str, list[Failure]]
    """By variant: criteria over the limit in the batch's reported-only cells (D149)."""
    """D148's derived error-rate limit (pooled batches), or None for D142's allowance."""
    worst: dict[str, dict[str, dict[Cell, float]]]
    """Variant -> criterion -> cell -> worst value over the cell's judged settings (largest
    error rate, smallest coverage)."""
    replications: int
    """The fewest replications found in any setting."""
    power: dict[str, dict[str, dict[str, float]]]
    """All-alternative settings: name -> variant -> hypothesis (or 'all') -> share supported."""
    stress: dict[str, dict[str, dict[str, float]]]
    """Stress settings: name -> variant -> measure -> value."""


def summarise(
    settings: list[Setting], out: Path, batch: Batch, limit: float | None = None
) -> Summary:
    """``limit`` is required for the pooled batches (D148) and refused for the others."""
    if (batch in POOLED) != (limit is not None):
        wanted = "the derived limit" if batch in POOLED else "D142's allowance"
        raise ValueError(f"the {batch} batch is judged against {wanted}")
    names = tuple(v.name for v in variants(batch))
    failures: dict[str, list[Failure]] = {v: [] for v in names}
    noted: dict[str, list[Failure]] = {v: [] for v in names}
    worst: dict[str, dict[str, dict[Cell, float]]] = {v: defaultdict(dict) for v in names}  # type: ignore[misc]
    power: dict[str, dict[str, dict[str, float]]] = {}
    stress: dict[str, dict[str, dict[str, float]]] = {}
    fewest = None
    for index, setting in enumerate(settings):
        data = load_arrays(out, batch, index)
        n = data["p"].shape[0]
        fewest = n if fewest is None else min(fewest, n)
        if n == 0:
            continue
        for j, name in enumerate(names):
            values = measures(setting, data, j)
            found = failed(setting, values, n, limit)
            if setting.cell in REPORTED_ONLY.get(batch, frozenset()):
                noted[name] += found
            else:
                failures[name] += found
            for criterion, value in values.items():
                cells = worst[name][criterion]
                previous = cells.get(setting.cell)
                low = criterion.startswith("coverage")
                if previous is None or (value < previous if low else value > previous):
                    cells[setting.cell] = value
            supported = data["supported"][:, j, :] > 0
            if setting.kind == "all-alternative":
                shares = {h: float(supported[:, m].mean()) for m, h in enumerate(FAMILY)}
                shares["all"] = float(supported.all(axis=1).mean())
                power.setdefault(setting.name, {})[name] = shares
            if setting.kind == "stress":
                covered = data["covered"][:, j, :] > 0
                found = {f"coverage of {h}": float(covered[:, m].mean())
                         for m, h in enumerate(FAMILY)}  # fmt: skip
                nulls = [FAMILY.index(h) for h in setting.true_nulls]
                if nulls:
                    found["family-wise error"] = float(supported[:, nulls].any(axis=1).mean())
                stress.setdefault(setting.name, {})[name] = found
    outcome: Outcome | None = None
    if batch in POOLED:
        outcome = confirm(failures)
    elif names == tuple(v.name for v in D142):
        outcome = choose(failures)
    return Summary(names, failures, outcome, limit, noted, {v: dict(c) for v, c in worst.items()},
                   fewest or 0, power, stress)  # fmt: skip


def _cell(cell: Cell) -> str:
    return f"{cell[0]:g} / {cell[1]:g}"


def markdown(summary: Summary) -> str:
    lines: list[str] = []
    if summary.outcome is not None:
        lines += [f"Outcome of the rule: **{summary.outcome}**.", ""]
    for v, found in summary.noted.items():
        if found:
            cells = sorted({f.setting.split(":")[0] for f in found})
            lines += [f"{v}: {len(found)} criteria over the limit in the reported-only cells "
                      f"(D149), not judged: {', '.join(cells)}.", ""]  # fmt: skip
    if summary.limit is not None:
        limit = summary.limit
    else:
        limit = allowance(summary.replications) if summary.replications else float("nan")
    lines += [
        f"Replications per setting: {summary.replications}. Error-rate limit {limit:.4f}; "
        f"coverage limit {COVERAGE:.2f}. A star marks a cell whose worst setting fails.",
        "",
        "| Variant | settings failing | cells failing |",
        "|---|---|---|",
    ]
    for v in summary.variants:
        cells = {
            c for criterion, by_cell in summary.worst[v].items() for c, x in by_cell.items()
            if (x < COVERAGE if criterion.startswith("coverage") else x > limit)
        }  # fmt: skip
        settings = len({f.setting for f in summary.failures[v]})
        lines.append(f"| {v} | {settings} | {len(cells)} |")
    for criterion in CRITERIA:
        by_variant = {v: summary.worst[v].get(criterion, {}) for v in summary.variants}
        cells = sorted({c for by_cell in by_variant.values() for c in by_cell})
        if not cells:
            continue
        low = criterion.startswith("coverage")
        lines += ["", f"**{criterion}** (worst over each cell's settings)", "",
                  "| shape / rho | " + " | ".join(summary.variants) + " |",
                  "|---" * (len(summary.variants) + 1) + "|"]  # fmt: skip
        for c in cells:
            row = []
            for v in summary.variants:
                x = by_variant[v].get(c)
                bad = x is not None and (x < COVERAGE if low else x > limit)
                row.append("" if x is None else f"{x:.4f}{' *' if bad else ''}")
            lines.append(f"| {_cell(c)} | " + " | ".join(row) + " |")
    if summary.power:
        lines += [
            "",
            "**Power** (all-alternative settings: share supported)",
            "",
            "| Setting | variant | H1a | H2a | H2c | all three |",
            "|---|---|---|---|---|---|",
        ]
        for name, by_variant in summary.power.items():
            for v, s in by_variant.items():
                cells_ = " | ".join(f"{s[h]:.3f}" for h in (*FAMILY, "all"))
                lines.append(f"| {name} | {v} | {cells_} |")
    if summary.stress:
        lines += ["", "**Stress settings** (reported, not judged)", "",
                  "| Setting | variant | measure | value |", "|---|---|---|---|"]  # fmt: skip
        for name, by_variant in summary.stress.items():
            for v, found in by_variant.items():
                lines += [f"| {name} | {v} | {m} | {x:.4f} |" for m, x in found.items()]
    return "\n".join(lines) + "\n"


def worst_as_json(summary: Summary) -> dict[str, dict[str, dict[str, float]]]:
    """``summary.worst`` with cells as "shape/rho" strings, for saving."""
    return {
        v: {c: {f"{k[0]:g}/{k[1]:g}": float(np.round(x, 6)) for k, x in cells.items()}
            for c, cells in by_c.items()}
        for v, by_c in summary.worst.items()
    }  # fmt: skip
