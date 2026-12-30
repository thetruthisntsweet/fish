"""Players who affect the scores of the others at their table (SS1 Shared Tables Plan; D182).

The confirmatory tests cluster by the player who acted and by the game. If a player's habits also
show in the scores of the people they sit with, two games that share that player are alike in the
scores of the others too, and no cluster holds both. This module measures what that does to the
registered tests, on simulated corpora with no true effect.

**The grid, 756 settings.** Players in the held-out cohort 20, 29 and 45; participation shapes
0.5, 1.0 and 1.5; rho 0.02, 0.05, 0.1 and 0.2; and 21 cases of influence: none, and each of the
five kinds (``ss1.settings.Influence``) at coefficients 0.1, 0.25, 0.5 and 1. Always 150 games,
and all three hypotheses true nulls. rho 0 is left out: with no habits there is nothing to pass
on.

**What is kept** for each replication and hypothesis: whether the unadjusted p is at most 0.05,
whether Holm supports it, whether the 95% interval covers the truth, the estimate, its standard
error, the degrees of freedom and whether the negative-variance fallback was used. So the standard
error a test gives can be set beside the spread the estimate really has.

**Seeds.** ``grid.root`` of the batch's name. Corpus k is the same draw in every setting with the
same number of players, up to what the setting changes.
"""

import itertools
import os
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Final, get_args

import numpy as np

from fish_research.confirmatory.family import ALPHA, FAMILY, Hypothesis, decide
from fish_research.confirmatory.observations import Observations
from fish_research.confirmatory.procedure import from_ss1, two_way_test
from fish_research.confirmatory.twoway import Result
from fish_research.ss1.corpus import generate
from fish_research.ss1.settings import Influence, Settings
from fish_research.ss1x.grid import NULL, base_settings, root, settings_for

PLAYERS: Final = (20, 29, 45)
"""Players in the cohort. The SS1 extension used 45; on 28 December 2026 the real one had 29."""
SHAPES: Final = (0.5, 1.0, 1.5)
RHOS: Final = (0.02, 0.05, 0.1, 0.2)
KINDS: Final[tuple[Influence, ...]] = get_args(Influence.__value__)
COEFFICIENTS: Final = (0.1, 0.25, 0.5, 1.0)
REPLICATIONS: Final = 2_000
CHUNK: Final = 200
BATCH: Final = "tables-explore"
COLUMNS: Final = ("rejected", "supported", "covered", "estimate", "se", "df", "fallback")


@dataclass(frozen=True, slots=True)
class Case:
    """One setting: who plays, how strong habits are, and what they do to others."""

    players: int
    shape: float
    rho: float
    kind: Influence
    coefficient: float

    @property
    def name(self) -> str:
        what = f"{self.kind} {self.coefficient:g}" if self.coefficient else "none"
        return f"{self.players} players, shape {self.shape}, rho {self.rho}: {what}"

    @property
    def settings(self) -> Settings:
        base = base_settings((self.shape, self.rho))
        return settings_for(base, NULL).with_(
            cohort_share=self.players / base.players,
            influence=self.coefficient,
            influence_kind=self.kind,
        )


def cases() -> list[Case]:
    """Every setting, in a fixed order."""
    influences: list[tuple[Influence, float]] = [("table", 0.0)]
    influences += list(itertools.product(KINDS, COEFFICIENTS))
    return [
        Case(players, shape, rho, kind, coefficient)
        for players, shape, rho in itertools.product(PLAYERS, SHAPES, RHOS)
        for kind, coefficient in influences
    ]


def truths(settings: Settings) -> dict[Hypothesis, float]:
    """The cohort's true effects. Exact, since no trait goes with activity here: habits average 0
    over new players, one's own and everyone else's."""
    if settings.informative or settings.b2_leak is None:
        raise ValueError("these truths are for traits independent of activity, with H2c")
    leak = settings.cohort_leak_rate()
    return {"H1a": settings.cohort_mu(), "H2a": leak, "H2c": leak - settings.b2_leak}


def replicate(settings: Settings, base: int, k: int) -> np.ndarray:
    """Corpus ``k`` from root ``base`` under the registered tests: shape (3, ``COLUMNS``)."""
    truth = truths(settings)
    corpus = generate(
        settings, base, k, {"cohort": (truth["H1a"], truth["H2a"]), "thousand": (0.0, 0.0)}
    )
    test = corpus.test_set("cohort")
    obs: dict[Hypothesis, Observations] = {
        "H1a": from_ss1(test, "rq1", fallback=corpus.uses_fallback),
        "H2a": from_ss1(test, "rq2"),
        "H2c": from_ss1(test, "h2c"),
    }
    results: dict[Hypothesis, Result] = {h: two_way_test(obs[h], h) for h in FAMILY}
    decisions = decide(results)
    out = np.full((len(FAMILY), len(COLUMNS)), np.nan)
    for i, h in enumerate(FAMILY):
        r = results[h]
        low, high = r.interval95
        out[i] = (
            r.testable and r.p <= ALPHA,
            decisions[h].verdict == "supported",
            r.testable and low <= truth[h] <= high,
            r.estimate,
            r.se,
            np.nan if r.df is None else r.df,
            r.fallback,
        )
    return out


# ---------------------------------------------------------------- running


def chunk_path(out: Path, index: int, start: int) -> Path:
    return out / BATCH / f"{index:03d}" / f"{start:05d}.npy"


def run_chunk(case: Case, index: int, start: int, count: int, out: Path) -> Path:
    """Replications ``start`` to ``start + count`` of the ``index``-th case, saved whole or not at
    all."""
    settings, base = case.settings, root(BATCH)
    data = np.stack([replicate(settings, base, start + i) for i in range(count)])
    path = chunk_path(out, index, start)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp.npy")
    np.save(temporary, data)
    temporary.rename(path)
    return path


def tasks(chosen: list[Case], replications: int, out: Path) -> Iterator[tuple[int, int, int]]:
    """Every missing chunk, a full round of settings at a time, so that a run stopped early has
    every setting at the same size."""
    for start in range(0, replications, CHUNK):
        for index in range(len(chosen)):
            if not chunk_path(out, index, start).exists():
                yield index, start, min(CHUNK, replications - start)


def run(
    chosen: list[Case], replications: int, out: Path, workers: int | None = None, progress=None
) -> int:
    """Run every missing chunk in parallel; returns how many ran. Safe to stop and run again."""
    todo = list(tasks(chosen, replications, out))
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count()) as pool:
        futures = [pool.submit(run_chunk, chosen[i], i, s, c, out) for i, s, c in todo]
        for done, future in enumerate(as_completed(futures), start=1):
            future.result()
            if progress is not None:
                progress(done, len(futures))
    return len(todo)


def load(out: Path, index: int) -> np.ndarray:
    """The ``index``-th case's replications, shape (n, 3, ``COLUMNS``)."""
    paths = sorted((out / BATCH / f"{index:03d}").glob("[0-9]*.npy"))
    parts = [np.load(p) for p in paths if not p.name.endswith(".tmp.npy")]
    return np.concatenate(parts) if parts else np.empty((0, len(FAMILY), len(COLUMNS)))


# ---------------------------------------------------------------- summing up


def summary(data: np.ndarray) -> dict[str, float]:
    """One case's figures. ``spread`` is the standard deviation of the estimates over the root mean
    square of the standard errors given: 1 if the tests see all there is, more if they do not."""
    at = {name: i for i, name in enumerate(COLUMNS)}
    found: dict[str, float] = {
        "replications": float(len(data)),
        "family-wise error": float((data[:, :, at["supported"]] > 0).any(axis=1).mean()),
    }
    for m, h in enumerate(FAMILY):
        column = data[:, m, :]
        se = column[:, at["se"]]
        found[f"error {h}"] = float(column[:, at["rejected"]].mean())
        found[f"coverage {h}"] = float(column[:, at["covered"]].mean())
        found[f"spread {h}"] = float(
            np.std(column[:, at["estimate"]], ddof=1) / np.sqrt(np.nanmean(se**2))
        )
        found[f"df {h}"] = float(np.nanmedian(column[:, at["df"]]))
        found[f"fallback {h}"] = float(column[:, at["fallback"]].mean())
    return found


def worst(found: dict[str, float]) -> tuple[float, float]:
    """The largest error rate, family-wise included, and the smallest coverage."""
    errors = [found["family-wise error"], *(found[f"error {h}"] for h in FAMILY)]
    return max(errors), min(found[f"coverage {h}"] for h in FAMILY)
