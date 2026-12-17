"""Judging a batch and summarising it (docs/ss1x.md §3 to §5)."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from fish_research.confirmatory.family import FAMILY
from fish_research.confirmatory.twoway import REFERENCES
from fish_research.ss1x.criteria import Failure, Outcome, choose, judge
from fish_research.ss1x.grid import Batch, Setting
from fish_research.ss1x.run import load


@dataclass(frozen=True, slots=True)
class Summary:
    failures: dict[str, list[Failure]]
    """By reference."""
    outcome: Outcome
    power: dict[str, dict[str, dict[str, float]]]
    """All-alternative settings: name -> reference -> hypothesis (or 'all') -> share supported."""
    stress: dict[str, dict[str, dict[str, float]]]
    """Stress settings: name -> reference -> measure -> value."""
    replications: dict[str, int]
    """Replications found, by setting name."""


def summarise(settings: list[Setting], out: Path, batch: Batch) -> Summary:
    failures: dict[str, list[Failure]] = {r: [] for r in REFERENCES}
    power: dict[str, dict[str, dict[str, float]]] = {}
    stress: dict[str, dict[str, dict[str, float]]] = {}
    found: dict[str, int] = {}
    for index, setting in enumerate(settings):
        records = load(out, batch, index)
        found[setting.name] = len(records["normal"])
        for reference in REFERENCES:
            failures[reference] += judge(setting, records[reference])
            rs = records[reference]
            if not rs:
                continue
            if setting.kind == "all-alternative":
                shares = {h: float(np.mean([r.supported[h] for r in rs])) for h in FAMILY}
                shares["all"] = float(np.mean([all(r.supported.values()) for r in rs]))
                power.setdefault(setting.name, {})[reference] = shares
            if setting.kind == "stress":
                nulls = setting.true_nulls
                measures = {
                    f"coverage {h}": float(np.mean([r.covered[h] for r in rs])) for h in FAMILY
                }
                if nulls:
                    measures["family-wise error"] = float(
                        np.mean([any(r.supported[h] for h in nulls) for r in rs])
                    )
                stress.setdefault(setting.name, {})[reference] = measures
    return Summary(failures, choose(failures), power, stress, found)


def markdown(summary: Summary) -> str:
    lines = [f"Outcome of the reference rule: **{summary.outcome}**.", ""]
    for reference in REFERENCES:
        f = summary.failures[reference]
        lines.append(f"- {reference}: {len(f)} criteria failed")
        lines += [
            f"  - {x.setting}: {x.criterion} {x.value:.4f} (limit {x.limit:.4f})" for x in f[:40]
        ]
    if summary.power:
        lines += [
            "",
            "| All-alternative | reference | H1a | H2a | H2c | all three |",
            "|---|---|---|---|---|---|",
        ]
        for name, by_ref in summary.power.items():
            for ref, s in by_ref.items():
                cells = " | ".join(f"{s[h]:.3f}" for h in (*FAMILY, "all"))
                lines.append(f"| {name} | {ref} | {cells} |")
    if summary.stress:
        lines += ["", "| Stress | reference | measure | value |", "|---|---|---|---|"]
        for name, by_ref in summary.stress.items():
            for ref, measures in by_ref.items():
                lines += [f"| {name} | {ref} | {m} | {v:.4f} |" for m, v in measures.items()]
    return "\n".join(lines) + "\n"
