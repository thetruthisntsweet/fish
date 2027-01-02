"""Is the interval for the evening's share right? (D191; docs/shared-tables.md §7, the first of its
two batches.) Written before any evening of the study was counted, and run once.

``confirmatory.evenings`` is run on the training games of simulated groups with a known evening
effect. The condition lets a result through if the interval's upper end is small, so what matters
is how often that end falls below the true share. 2.5% is meant.

**The settings, 48.** Habits and participation shapes as in D189's designs, 12 cells. The
evenings as the others' games really were on them, or the same games spread evenly over as many
evenings. People come to evenings with no regard to how much they play, or those who play much come
more. Each with evening effects of 0, 0.05, 0.25 and 1 times the variance of a game's own, and 200
groups. 225 people, as many as had played outside the held-out group by 1 January 2027.

**The truth** is the setting's own share (``tolerated.share_of``).

**The rule.** For each of the three scores the upper end is below the truth in at most 3.5% of
groups, pooled over the settings. If not at 95%, the level becomes the first of 97.5%, 99% and
99.5% for which it is. If none is, the condition counts as not met. **Settings without an effect
are left out of the rate**: nothing is below a share of 0, so they could only flatter it. The worst
single setting is reported beside the pooled rate.
"""

import hashlib
import itertools
import os
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Final

import numpy as np

from fish_research.confirmatory.evenings import Profile, drop
from fish_research.ss1.corpus import generate
from fish_research.ss1x.grid import root
from fish_research.ss1x.measuring import MEASURES, training
from fish_research.ss1x.nights import Calendar, Size, Turnout, moved, play
from fish_research.ss1x.tolerated import (
    CELLS,
    ODDS_PEOPLE,
    ZERO,
    Progress,
    save,
    share_of,
    stamp,
)
from fish_research.ss1x.ways import base_settings_of

BATCH: Final = "evenings-interval"
MODULE: Final = "fish_research.ss1x.evening_interval"
SIZES: Final = (0.0, 0.05, 0.25, 1.0)
TURNOUTS: Final = (Turnout(), Turnout(uneven=1.0))
SPREADS: Final = ("as played", "even")
SETTINGS: Final = tuple(
    itertools.product(range(len(CELLS)), range(len(SPREADS)), range(len(TURNOUTS)))
)
GROUPS: Final = 200
CHUNK: Final = 10
LEVELS: Final = (0.95, 0.975, 0.99, 0.995)
TOO_LOW: Final = 0.035
COHORT: Final = 6
"""Games of the held-out group, which are not used here."""


def name_of(setting: tuple[int, int, int]) -> str:
    cell, spread, turnout = setting
    shape, rho = CELLS[cell]
    coming = "those who play much come more" if TURNOUTS[turnout].uneven else "all come alike"
    return f"shape {shape:g}, habits {rho:g}, evenings {SPREADS[spread]}, {coming}"


def evenly(games: Sequence[int]) -> tuple[int, ...]:
    """As many games on as many evenings, as evenly as can be."""
    each, left = divmod(sum(games), len(games))
    return tuple(each + (n < left) for n in range(len(games)))


def replicate(
    setting: tuple[int, int, int], base: int, k: int, others: tuple[int, ...], at_one: np.ndarray
) -> np.ndarray:
    """One group, (sizes, measures): how far the best fit of all leads the best with the true share
    or more, ``Profile.lead``, which is above ``drop(level)`` just when that level's upper end is
    too low. Without an effect, the upper end of the 95% interval instead. ``at_one`` is the
    cell's odds at size 1."""
    cell, spread, turnout = setting
    shape, rho = CELLS[cell]
    games = others if spread == 0 else evenly(others)
    calendar = Calendar((COHORT,), games, 0)
    plain = base_settings_of((29, shape, rho))
    settings = plain.with_(
        players=round(ODDS_PEOPLE / (1 - plain.cohort_share)),
        cohort_games=COHORT,
        other_games=sum(games),
        thousand_games=1,
    )
    played = play(settings, base, k, calendar, TURNOUTS[turnout])
    corpus = generate(settings, base, k, ZERO, played.tables)
    out = np.empty((len(SIZES), len(MEASURES)))
    for i, size in enumerate(SIZES):
        both = Size(size, size)
        scores, evening = training(moved(corpus, played, base, k, both, both), played.evening)
        truth = share_of(size, at_one)
        for m, name in enumerate(MEASURES):
            profile = Profile(scores[name], evening)
            out[i, m] = profile.lead(float(truth[m])) if size else profile.upper()
    return out


# ---------------------------------------------------------------- running


def part_path(out: Path, setting: int, start: int) -> Path:
    return out / BATCH / f"{setting:02d}-{start:04d}.npz"


def made_by(calendar: Calendar, at_one: np.ndarray) -> str:
    """The code, the evenings and the truths a part was made with."""
    return f"{stamp(calendar, MODULE)} {hash_of(at_one)}"


def hash_of(values: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(values, dtype=np.float64).tobytes()).hexdigest()[:12]


def run_chunk(setting: int, start: int, count: int, calendar: Calendar, at_one: np.ndarray,
              out: Path, mark: str) -> Path:  # fmt: skip
    if mark != made_by(calendar, at_one):
        raise RuntimeError("the code changed while the run was starting. Start it again")
    which = SETTINGS[setting]
    found = np.stack([
        replicate(which, root(BATCH), start + i, calendar.others, at_one[which[0]])
        for i in range(count)
    ])  # fmt: skip
    path = part_path(out, setting, start)
    save(path, code=np.array(mark), found=found)
    return path


def read_part(path: Path, mark: str) -> np.ndarray:
    with np.load(path) as data:
        if str(data["code"]) != mark:
            raise RuntimeError(
                f"{path} was made by other code or for other evenings: move its folder away"
            )
        return data["found"]


def run(out: Path, calendar: Calendar, at_one: np.ndarray, workers: int | None = None,
        progress: Progress | None = None) -> int:  # fmt: skip
    """Run every missing part. Safe to stop and run again."""
    mark = made_by(calendar, at_one)
    todo = []
    for start in range(0, GROUPS, CHUNK):
        for setting in range(len(SETTINGS)):
            path = part_path(out, setting, start)
            if path.exists():
                read_part(path, mark)
            else:
                todo.append((setting, start, min(CHUNK, GROUPS - start)))
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count()) as pool:
        futures = [pool.submit(run_chunk, s, a, n, calendar, at_one, out, mark) for s, a, n in todo]
        for done, future in enumerate(as_completed(futures), start=1):
            future.result()
            if progress is not None:
                progress(done, len(todo))
    return len(todo)


def load(out: Path, calendar: Calendar, at_one: np.ndarray) -> np.ndarray:
    """(settings, groups, sizes, measures)."""
    mark = made_by(calendar, at_one)
    return np.stack([
        np.concatenate([read_part(part_path(out, s, start), mark)
                        for start in range(0, GROUPS, CHUNK)])
        for s in range(len(SETTINGS))
    ])  # fmt: skip


# ---------------------------------------------------------------- judging

REAL: Final = tuple(i for i, size in enumerate(SIZES) if size > 0)


def too_low(found: np.ndarray, level: float) -> np.ndarray:
    """How often the upper end is below the truth, (settings, sizes with an effect, measures)."""
    return (found[:, :, REAL] > drop(level)).mean(axis=1)


def pooled(found: np.ndarray, level: float) -> np.ndarray:
    """The same over all settings with an effect, by measure."""
    return (found[:, :, REAL] > drop(level)).mean(axis=(0, 1, 2))


def level_kept(found: np.ndarray) -> float | None:
    """The interval's level by the rule above; None if none will do."""
    for level in LEVELS:
        if pooled(found, level).max() <= TOO_LOW:
            return level
    return None


def report(found: np.ndarray, calendar: Calendar, at_one: np.ndarray) -> dict[str, object]:
    levels: dict[str, object] = {}
    for level in LEVELS:
        rates = too_low(found, level)
        setting, size, measure = np.unravel_index(int(rates.argmax()), rates.shape)
        levels[f"{level:g}"] = {
            "upper end too low, pooled": dict(
                zip(MEASURES, pooled(found, level).round(5).tolist(), strict=True)),
            "by size": {
                f"{SIZES[i]:g}": rates[:, n].mean(axis=0).round(5).tolist()
                for n, i in enumerate(REAL)
            },
            "worst single setting": {
                "rate": float(rates.max()),
                "setting": name_of(SETTINGS[int(setting)]),
                "size": SIZES[REAL[int(size)]],
                "measure": MEASURES[int(measure)],
            },
        }  # fmt: skip
    none = found[:, :, SIZES.index(0.0)]
    return {
        "made by": made_by(calendar, at_one),
        "groups": GROUPS,
        "settings": len(SETTINGS),
        "mark": TOO_LOW,
        "level": level_kept(found),
        "levels": levels,
        "upper end without an effect (median, 90% of groups below)": {
            m: [round(float(q), 5) for q in np.quantile(none[:, :, i], [0.5, 0.9])]
            for i, m in enumerate(MEASURES)
        },
    }
