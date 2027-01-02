"""How strong an evening's effect the main tests stand (D191; docs/shared-tables.md §7, "Do
evenings matter?"). Written before any evening of the study was counted.

D190's tests are run on groups without a true effect that play on the held-out group's own
evenings, with its games on each (``ss1x.nights``), in the 24 designs of D189 and 8,000 groups in
each. An evening's effect has 0, 0.1, 0.25, 0.5 or 1 times the variance of a game's own, for
RQ1's gain and for leakage alike, and comes with four kinds of influence between players
(``INFLUENCES``). Where there are lasting pairs, partners also tend to come together.

**The marks are D189's**: every check of ``agreement.checks`` at most the limit, and coverage at
least 93%, in every design and with each influence.

**The tolerated size** is the largest for which it and every smaller size tried pass. Three sizes
evenly spaced between the last pass and the first failure are then tried, once, on seeds of their
own, by the same rule (``finer``).

**As a share of a score's variance**, which is what the training games are measured for, a size s
is s·o / (1 + s·o). The odds o are those at size 1: what ``confirmatory.evenings`` finds in groups
with a great many evenings (``odds``). They depend on how strong habits are, which is not known.
The tolerated share is the smallest over the designs' habits and shapes, so that a true share
below it means a size below the tolerated one in all of them.

Parts are stamped with the code and with the calendar, so those of different evenings cannot be
added up.
"""

import hashlib
import json
import os
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np

from fish_research.codeprint import fingerprint
from fish_research.confirmatory.agreed import REPAIRS
from fish_research.confirmatory.evenings import Profile
from fish_research.confirmatory.family import FAMILY
from fish_research.confirmatory.procedure import from_ss1, two_way_test
from fish_research.confirmatory.shared import Layout, Tables
from fish_research.ss1.corpus import Corpus, generate
from fish_research.ss1.settings import SEATS, TestSetName
from fish_research.ss1x.agreement import Case, checks, coverages, under
from fish_research.ss1x.grid import root
from fish_research.ss1x.measuring import MEASURES, training
from fish_research.ss1x.nights import Calendar, Size, Turnout, moved, play
from fish_research.ss1x.ways import COVERAGE, DESIGNS, POWER_AT, base_settings_of

BATCH: Final = "evenings-tolerated"
FINER: Final = "evenings-tolerated-finer"
ODDS: Final = "evenings-odds"
SIZES: Final = (0.0, 0.1, 0.25, 0.5, 1.0)
BETWEEN: Final = 3
GROUPS: Final = 8_000
CHUNK: Final = 50
TOGETHER: Final = 0.8
"""How alike partners' evenings are where there are lasting pairs."""
INFLUENCES: Final[tuple[Case, ...]] = (
    Case(),
    Case((("table", 1.0),)),
    Case((("pairs", 3.0),)),
    Case((("pairs", 3.0), ("teammates", 2.0))),
)
ZERO: Final[dict[TestSetName, tuple[float, float]]] = {
    "cohort": (0.0, 0.0),
    "thousand": (0.0, 0.0),
}
CELLS: Final = tuple(dict.fromkeys((shape, rho) for _, shape, rho in DESIGNS))
"""Participation shapes and habits, which the odds are worked out for."""
ODDS_GROUPS: Final = 40
ODDS_CALENDAR: Final = Calendar((20,), (5,) * 250, 0)
ODDS_PEOPLE: Final = 225

type Progress = Callable[[int, int], None]


# ---------------------------------------------------------------- the calendar


def read_calendar(path: Path) -> Calendar:
    """The counts that ``python -m fish_server.evenings --counts`` wrote."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if set(data) != {"cohort", "others", "shared"}:
        raise ValueError(f"{path} is not a file of evening counts")
    return Calendar(tuple(data["cohort"]), tuple(data["others"]), data["shared"])


def stamp(calendar: Calendar, module: str = "fish_research.ss1x.tolerated") -> str:
    """What a part has to have been made by: this code, and this calendar."""
    counted = hashlib.sha256(repr(calendar).encode()).hexdigest()[:12]
    return f"{fingerprint(module)} {counted}"


# ---------------------------------------------------------------- one group


def tested(corpus: Corpus, actions: Layout | None) -> tuple[np.ndarray, Layout]:
    """Each hypothesis's estimate and both repairs' standard errors and degrees of freedom,
    (3, 5), as ``agreement`` keeps them. ``actions`` is the layout of RQ2's scores, which a group
    has once for all its cases."""
    test, fallback = corpus.test_set("cohort"), corpus.uses_fallback
    if test.obs_b2 is None:
        raise ValueError("these settings have no B2")
    roster = test.obs_player.reshape(-1, SEATS)
    share = test.obs_share_fallback if fallback else test.obs_share
    gain = Tables(
        np.column_stack([test.obs_gain.reshape(-1, SEATS), test.game_gain]),
        np.column_stack([share.reshape(-1, SEATS), test.game_share(fallback)]),
        roster,
    )
    asked = [
        Tables(y.reshape(-1, SEATS), test.obs_actions.reshape(-1, SEATS), roster)
        for y in (test.obs_leak, test.obs_leak - test.obs_b2)
    ]
    actions = actions or Layout(asked[0], many=True)
    out = np.full((len(FAMILY), 5), np.nan)
    for m, (t, layout) in enumerate(
        zip((gain, *asked), (Layout(gain), actions, actions), strict=True)
    ):
        out[m, 0] = t.y.sum() / t.d.sum()
        for r, repair in enumerate(layout.repairs(t, REPAIRS).values()):
            if repair is not None:
                out[m, 1 + 2 * r : 3 + 2 * r] = repair.se, repair.df
    return out, actions


@dataclass(frozen=True, slots=True)
class Group:
    values: np.ndarray
    """(influences, sizes, 3, 5)."""
    registered: np.ndarray
    """The registered tests' standard errors without influence or evenings that matter."""


def replicate(
    design: tuple[int, float, float], base: int, k: int, calendar: Calendar, sizes: Sequence[float]
) -> Group:
    settings = base_settings_of(design).with_(
        cohort_games=sum(calendar.cohort), other_games=sum(calendar.others), thousand_games=1
    )
    out = np.empty((len(INFLUENCES), len(sizes), len(FAMILY), 5))
    registered = None
    made: dict[float, tuple[Corpus, object]] = {}
    layouts: dict[float, Layout] = {}
    for i, case in enumerate(INFLUENCES):
        together = TOGETHER if any(kind == "pairs" for kind, _ in case.influence) else 0.0
        if together not in made:
            played = play(settings, base, k, calendar, Turnout(together=together))
            made[together] = generate(settings, base, k, ZERO, played.tables), played
        plain, played = made[together]
        if registered is None:
            test, fallback = plain.test_set("cohort"), plain.uses_fallback
            registered = np.array([
                two_way_test(from_ss1(test, question, fallback=fallback), h).se
                for h, question in zip(FAMILY, ("rq1", "rq2", "h2c"), strict=True)
            ])  # fmt: skip
        influenced = under(plain, base, k, case)
        for j, size in enumerate(sizes):
            both = Size(size, size)
            corpus = moved(influenced, played, base, k, both, both)  # type: ignore[arg-type]
            out[i, j], layouts[together] = tested(corpus, layouts.get(together))
    assert registered is not None
    return Group(out, registered)


# ---------------------------------------------------------------- running


def part_path(out: Path, batch: str, design: int, start: int) -> Path:
    return out / batch / f"{design:02d}-{start:05d}.npz"


def save(path: Path, **arrays: np.ndarray) -> None:
    """Whole or not at all."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp.npz")
    np.savez(temporary, allow_pickle=False, **arrays)
    temporary.rename(path)


def run_chunk(
    batch: str, design: int, start: int, count: int, calendar: Calendar,
    sizes: tuple[float, ...], out: Path, made_by: str,
) -> Path:  # fmt: skip
    if made_by != stamp(calendar):
        raise RuntimeError("the code changed while the run was starting. Start it again")
    groups = [
        replicate(DESIGNS[design], root(batch), start + i, calendar, sizes) for i in range(count)
    ]
    path = part_path(out, batch, design, start)
    save(
        path,
        code=np.array(made_by),
        sizes=np.array(sizes),
        values=np.stack([g.values for g in groups]).astype(np.float32),
        registered=np.stack([g.registered for g in groups]),
    )
    return path


def read_part(path: Path, calendar: Calendar, sizes: tuple[float, ...]) -> dict[str, np.ndarray]:
    with np.load(path) as data:
        if str(data["code"]) != stamp(calendar) or tuple(data["sizes"]) != sizes:
            raise RuntimeError(
                f"{path} was made by other code, for other evenings or for other sizes: "
                "move its folder away"
            )
        return {name: data[name] for name in ("values", "registered")}


def run(batch: str, out: Path, calendar: Calendar, sizes: tuple[float, ...],
        workers: int | None = None, progress: Progress | None = None) -> int:  # fmt: skip
    """Run every missing part, a round of all designs at a time. Safe to stop and run again."""
    todo = []
    for start in range(0, GROUPS, CHUNK):
        for design in range(len(DESIGNS)):
            path = part_path(out, batch, design, start)
            if path.exists():
                read_part(path, calendar, sizes)
            else:
                todo.append((design, start, min(CHUNK, GROUPS - start)))
    made_by = stamp(calendar)
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count()) as pool:
        futures = [
            pool.submit(run_chunk, batch, d, s, n, calendar, sizes, out, made_by)
            for d, s, n in todo
        ]
        for done, future in enumerate(as_completed(futures), start=1):
            future.result()
            if progress is not None:
                progress(done, len(todo))
    return len(todo)


# ---------------------------------------------------------------- judging


@dataclass(frozen=True, slots=True)
class Judged:
    """One size, over all designs and influences."""

    size: float
    error: float
    coverage: float
    by_influence: dict[str, tuple[float, float]]
    """The worst error and the lowest coverage with each influence."""
    passes: bool


def judge(values: np.ndarray, registered: np.ndarray, sizes: Sequence[float],
          limit: float) -> tuple[Judged, ...]:  # fmt: skip
    """``values`` is (designs, groups, influences, sizes, 3, 5)."""
    found = []
    for j, size in enumerate(sizes):
        by: dict[str, tuple[float, float]] = {}
        for i, case in enumerate(INFLUENCES):
            error, cover = 0.0, 1.0
            for d in range(len(values)):
                planned = np.nanmean(registered[d], axis=0) * [POWER_AT[h] for h in FAMILY]
                mine = values[d, :, i, j].astype(np.float64)
                error = max(error, *checks(mine, planned).values())
                cover = min(cover, *coverages(mine).values())
            by[case.name] = error, cover
        error, cover = max(e for e, _ in by.values()), min(c for _, c in by.values())
        found.append(Judged(size, error, cover, by, error <= limit and cover >= COVERAGE))
    return tuple(found)


def load_and_judge(batch: str, out: Path, calendar: Calendar, sizes: tuple[float, ...],
                   limit: float) -> tuple[Judged, ...]:  # fmt: skip
    values, registered = [], []
    for design in range(len(DESIGNS)):
        parts = [
            read_part(part_path(out, batch, design, start), calendar, sizes)
            for start in range(0, GROUPS, CHUNK)
        ]
        values.append(np.concatenate([p["values"] for p in parts]))
        registered.append(np.concatenate([p["registered"] for p in parts]))
    return judge(np.stack(values), np.stack(registered), sizes, limit)


def tolerated(judged: Sequence[Judged]) -> float | None:
    """The largest size for which it and every smaller one tried pass; None if 0 fails."""
    last = None
    for one in sorted(judged, key=lambda j: j.size):
        if not one.passes:
            return last
        last = one.size
    return last


def finer(judged: Sequence[Judged]) -> tuple[float, ...]:
    """The sizes to try next: three between the last pass and the first failure. None if nothing
    failed, or 0 did."""
    last = tolerated(judged)
    failed = [j.size for j in judged if not j.passes]
    if last is None or not failed:
        return ()
    step = (min(failed) - last) / (BETWEEN + 1)
    return tuple(round(last + step * i, 6) for i in range(1, BETWEEN + 1))


# ---------------------------------------------------------------- as a share of the variance


def odds_group(cell: int, k: int) -> np.ndarray:
    """The evening's odds at size 1 in one group with a great many evenings, by measure."""
    shape, rho = CELLS[cell]
    base = base_settings_of((29, shape, rho))
    settings = base.with_(
        players=round(ODDS_PEOPLE / (1 - base.cohort_share)),
        cohort_games=sum(ODDS_CALENDAR.cohort),
        other_games=sum(ODDS_CALENDAR.others),
        thousand_games=1,
        split=(0.8, 0.1, 0.1),
    )
    played = play(settings, root(ODDS), k, ODDS_CALENDAR, Turnout())
    corpus = generate(settings, root(ODDS), k, ZERO, played.tables)
    corpus = moved(corpus, played, root(ODDS), k, Size(1.0, 1.0), Size(1.0, 1.0))
    scores, evening = training(corpus, played.evening)
    shares = np.array([Profile(scores[m], evening).estimate for m in MEASURES])
    return shares / (1 - shares)


def odds(workers: int | None = None, progress: Progress | None = None,
         groups: int = ODDS_GROUPS) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """The odds at size 1 in each cell, (cells, measures), and their standard errors."""
    jobs = [(cell, k) for cell in range(len(CELLS)) for k in range(groups)]
    found = np.empty((len(CELLS), groups, len(MEASURES)))
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count()) as pool:
        futures = {pool.submit(odds_group, cell, k): (cell, k) for cell, k in jobs}
        for done, future in enumerate(as_completed(futures), start=1):
            found[futures[future]] = future.result()
            if progress is not None:
                progress(done, len(jobs))
    return found.mean(axis=1), found.std(axis=1, ddof=1) / np.sqrt(groups)


def saved_odds(out: Path, workers: int | None = None, progress: Progress | None = None
               ) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """``odds``, kept in ``out`` so that each run of the evening check uses the same."""
    path, made_by = out / f"{ODDS}.npz", fingerprint("fish_research.ss1x.tolerated")
    if path.exists():
        with np.load(path) as data:
            if str(data["code"]) == made_by:
                return data["odds"], data["error"]
    found, error = odds(workers, progress)
    save(path, code=np.array(made_by), odds=found, error=error)
    return found, error


def share_of(size: float, at_one: np.ndarray) -> np.ndarray:
    return size * at_one / (1 + size * at_one)


def report(calendar: Calendar, limit: float, judged: Sequence[Judged],
           at_one: np.ndarray, error: np.ndarray) -> dict[str, object]:  # fmt: skip
    """Everything the run has to say. ``judged`` holds both rounds."""
    size = tolerated(judged)
    least = None if size is None else share_of(size, at_one).min(axis=0)
    return {
        "made by": stamp(calendar),
        "evenings": {"cohort": calendar.cohort, "others": calendar.others,
                     "shared": calendar.shared},
        "groups": GROUPS,
        "limit": limit,
        "tolerated size": size,
        "tolerated share": None if least is None else dict(
            zip(MEASURES, least.round(5).tolist(), strict=True)),
        "the condition asks for at most": None if least is None else dict(
            zip(MEASURES, (least / 2).round(5).tolist(), strict=True)),
        "sizes": {
            f"{j.size:g}": {
                "passes": j.passes, "worst error": j.error, "lowest coverage": j.coverage,
                "by influence (worst error, lowest coverage)": j.by_influence,
            }
            for j in sorted(judged, key=lambda j: j.size)
        },
        "odds at size 1": {
            f"shape {shape:g}, habits {rho:g}": {
                m: [round(float(at_one[c, i]), 4), round(float(error[c, i]), 4)]
                for i, m in enumerate(MEASURES)
            }
            for c, (shape, rho) in enumerate(CELLS)
        },
    }  # fmt: skip
