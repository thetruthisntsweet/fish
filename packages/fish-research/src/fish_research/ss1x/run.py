"""Running the SS1 extension's grid (docs/ss1x.md §1): replications in chunks, in parallel,
resumable, each chunk stored as one ``.npz`` file.

Replication k of a setting in a batch is corpus k of that setting from the batch's root, so
corpora are paired across settings (as in SS1). In it:

- the cohort's H1a (RQ1's gain), H2a (RQ2's leakage) and H2c (the per-action differences)
  are tested two-way under each reference, normal and t, and Holm decides support; RQ1 uses
  the fallback shares when the corpus's validation split calls for them (SS1, item 2);
- in an equivalence setting, the game-level bootstrap of H1a (B = 10,000, its seed derived from
  the batch root, the setting and k) runs, the margin δ̂ is projected from the corpus's
  training split (``fish_research.ss2``, D147, with fallback shares so every size is positive)
  and RQ1's cohort equivalence is judged under each reference.

A chunk file holds, for its replications: ``p``, ``supported``, ``covered`` and ``testable``,
shape (replications, 2 references, 3 hypotheses), and ``declared`` (-1 where not judged) of
shape (replications, 2) and ``margin`` (NaN where not judged).
"""

import os
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np

from fish_research.confirmatory.bootstrap import game_bootstrap
from fish_research.confirmatory.equivalence import cohort, cohort_margin
from fish_research.confirmatory.family import FAMILY, Hypothesis, decide
from fish_research.confirmatory.observations import Observations
from fish_research.confirmatory.procedure import from_ss1
from fish_research.confirmatory.twoway import REFERENCES, Result, one_sided, two_sided
from fish_research.ss1.corpus import TRAIN, Corpus, generate
from fish_research.ss1.settings import DECISIONS, SEATS
from fish_research.ss1.truth import population_truths
from fish_research.ss1x.criteria import Replication
from fish_research.ss1x.grid import Batch, Setting, root
from fish_research.ss2 import components, games_per_player, project_se

CHUNK: Final = 200
"""Replications per chunk file."""


def training_rq1(corpus: Corpus) -> Observations:
    """The training split's RQ1 observations, with card-decision (fallback) shares."""
    games = np.flatnonzero(corpus.game_split == TRAIN)
    rows = (games[:, None] * SEATS + np.arange(SEATS)[None, :]).ravel()
    decisions = corpus.counts[rows] @ DECISIONS
    share = decisions * corpus.game_cards[games].sum() / decisions.sum()
    per_game = share.reshape(len(games), SEATS).sum(axis=1)
    level = [
        (int(g), float(corpus.game_gain[g]), float(corpus.game_cards[g] - per_game[i]))
        for i, g in enumerate(games)
    ]
    return Observations.of(
        corpus.obs_gain[rows].tolist(),
        share.tolist(),
        np.repeat(games, SEATS).tolist(),
        corpus.tables[games].ravel().tolist(),
        level,
    )


@dataclass(frozen=True, slots=True)
class Outcome:
    """One replication under both references."""

    by_reference: dict[str, Replication]


def _seed(batch: Batch, index: int, k: int) -> int:
    state = np.random.SeedSequence(root(batch), spawn_key=(index, k)).generate_state(1)
    return int(state[0])


def replicate(setting: Setting, index: int, batch: Batch, k: int, population=None) -> Outcome:
    """Replication ``k`` of ``setting`` (the grid's ``index``-th) in ``batch``."""
    corpus = generate(setting.settings, root(batch), k, population)
    test = corpus.test_set("cohort")
    obs: dict[Hypothesis, Observations] = {
        "H1a": from_ss1(test, "rq1", fallback=corpus.uses_fallback),
        "H2a": from_ss1(test, "rq2"),
        "H2c": from_ss1(test, "h2c"),
    }
    truth: dict[Hypothesis, float] = {
        "H1a": test.truth_rq1,
        "H2a": test.truth_rq2,
        "H2c": float(test.truth_h2c if test.truth_h2c is not None else np.nan),
    }
    bootstrap = margin = None
    if setting.bootstrap:
        bootstrap = game_bootstrap(obs["H1a"], "one", seed=_seed(batch, index, k))
        try:
            se = project_se(components(training_rq1(corpus)), games_per_player(obs["H1a"]),
                            obs["H1a"].games)  # fmt: skip
            margin = cohort_margin(se)
        except ValueError:
            margin = None
    by_reference: dict[str, Replication] = {}
    for reference in REFERENCES:
        results: dict[Hypothesis, Result] = {
            "H1a": one_sided(obs["H1a"], reference),
            "H2a": one_sided(obs["H2a"], reference),
            "H2c": two_sided(obs["H2c"], reference),
        }
        decisions = decide(results)
        declared = None
        if bootstrap is not None:
            declared = margin is not None and cohort(results["H1a"], bootstrap, margin).shown
        by_reference[reference] = Replication(
            testable={h: results[h].testable for h in FAMILY},
            p={h: results[h].p for h in FAMILY},
            supported={h: decisions[h].verdict == "supported" for h in FAMILY},
            covered={
                h: results[h].testable
                and results[h].interval95[0] <= truth[h] <= results[h].interval95[1]
                for h in FAMILY
            },
            declared=declared,
            margin=margin,
        )
    return Outcome(by_reference)


def chunk_path(out: Path, batch: Batch, index: int, start: int) -> Path:
    return out / batch / f"{index:03d}" / f"{start:05d}.npz"


def run_chunk(
    setting: Setting, index: int, batch: Batch, start: int, count: int, out: Path
) -> Path:
    """Run replications ``start`` to ``start + count`` and write their chunk file."""
    path = chunk_path(out, batch, index, start)
    population = population_truths(setting.settings, root(batch))
    shape = (count, len(REFERENCES), len(FAMILY))
    p, supported, covered, testable = (np.zeros(shape) for _ in range(4))
    declared = np.full((count, len(REFERENCES)), -1, dtype=np.int8)
    margin = np.full(count, np.nan)
    for i in range(count):
        outcome = replicate(setting, index, batch, start + i, population)
        for j, reference in enumerate(REFERENCES):
            r = outcome.by_reference[reference]
            for m, h in enumerate(FAMILY):
                p[i, j, m] = r.p[h]
                supported[i, j, m] = r.supported[h]
                covered[i, j, m] = r.covered[h]
                testable[i, j, m] = r.testable[h]
            if r.declared is not None:
                declared[i, j] = int(r.declared)
            if r.margin is not None:
                margin[i] = r.margin
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp.npz")
    np.savez_compressed(temporary, p=p, supported=supported, covered=covered, testable=testable,
                        declared=declared, margin=margin)  # fmt: skip
    temporary.rename(path)
    return path


def tasks(
    settings: list[Setting], batch: Batch, replications: dict[str, int], out: Path
) -> Iterator[tuple[int, int, int]]:
    """(index, start, count) for every chunk not yet on disk. ``replications`` by kind."""
    for index, setting in enumerate(settings):
        total = replications[setting.kind]
        for start in range(0, total, CHUNK):
            if not chunk_path(out, batch, index, start).exists():
                yield index, start, min(CHUNK, total - start)


def run(
    settings: list[Setting],
    batch: Batch,
    replications: dict[str, int],
    out: Path,
    workers: int | None = None,
    progress=None,
) -> int:
    """Run every missing chunk in parallel; returns how many ran. Safe to stop and rerun."""
    todo = list(tasks(settings, batch, replications, out))
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count()) as pool:
        futures = [pool.submit(run_chunk, settings[i], i, batch, s, c, out) for i, s, c in todo]
        for done, future in enumerate(as_completed(futures), start=1):
            future.result()
            if progress is not None:
                progress(done, len(futures))
    return len(todo)


def load(out: Path, batch: Batch, index: int) -> dict[str, list[Replication]]:
    """Every stored replication of the ``index``-th setting, by reference."""
    records: dict[str, list[Replication]] = {r: [] for r in REFERENCES}
    for path in sorted((out / batch / f"{index:03d}").glob("[0-9]*.npz")):
        data = np.load(path)
        for i in range(data["p"].shape[0]):
            for j, reference in enumerate(REFERENCES):
                d = int(data["declared"][i, j])
                margin = float(data["margin"][i])
                records[reference].append(
                    Replication(
                        testable={h: bool(data["testable"][i, j, m]) for m, h in enumerate(FAMILY)},
                        p={h: float(data["p"][i, j, m]) for m, h in enumerate(FAMILY)},
                        supported={
                            h: bool(data["supported"][i, j, m]) for m, h in enumerate(FAMILY)
                        },
                        covered={h: bool(data["covered"][i, j, m]) for m, h in enumerate(FAMILY)},
                        declared=None if d < 0 else bool(d),
                        margin=None if np.isnan(margin) else margin,
                    )
                )
    return records


def chunks_on_disk(out: Path, batch: Batch) -> Iterable[Path]:
    return (out / batch).glob("*/[0-9]*.npz")
