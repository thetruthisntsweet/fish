"""Does the measurement of influence work? (SS1 Shared Tables Plan, subtask 6b.)

``confirmatory.influence`` is run on the training games of SS1's simulator, which does not follow
its model exactly: scores are sums over events of nine kinds, habits go with the events' size and
not with the denominator, and denominators are estimated. Two things are asked:

- **Is it safe?** With a true coefficient at the end of its range, how often is the interval's upper
  end below it, so that the step is passed wrongly? 2.5% is meant.
- **How often is the step passed** when there is no influence, and when the whole table's is 0.25?

Everything is kept as ``influence.lead``, so both can be read off for any level of the interval.

**Fixed before any of it was run on a batch:** the 95% interval is kept if, for each kind and
measure, pooled over the settings, the upper end is below the truth in at most 3.5% of groups. If
not, the level becomes the first of 97.5%, 99% and 99.5% for which that holds. If none does, the
measurement is not used and nothing can be confirmed until a better one is agreed.
"""

import itertools
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
from pathlib import Path
from typing import Final

import numpy as np
from scipy import stats

from fish_research.codeprint import fingerprint
from fish_research.confirmatory.influence import lead
from fish_research.confirmatory.observations import Ints
from fish_research.confirmatory.shared import Tables
from fish_research.ss1.corpus import IN_POPULATION, TRAIN, Corpus, generate, streams
from fish_research.ss1.model import cohort_scales, draw_pairs, draw_teams, scales
from fish_research.ss1.settings import INFLUENCE, SEATS, Influence, Settings, TestSetName
from fish_research.ss1x.grid import root
from fish_research.ss1x.tables import Case
from fish_research.ss1x.ways import influenced

PROVEN: Final[dict[Influence, float]] = {
    "table": 0.5,
    "teammates": 0.5,
    "opponents": 0.5,
    "opposite": 0.5,
    "pairs": 3.0,
}
"""The ranges of D185 and D188, which the measurement was to be held against. D190 ended them."""
BATCH: Final = "influence-measured"
PEOPLE: Final = 225
"""People outside the held-out group who had played by 1 January 2027."""
GAMES: Final = (350, 650)
"""Training games: what the corpus may end with, low and high."""
SETTINGS: Final = tuple(itertools.product((1.0, 1.5), (0.02, 0.05, 0.1, 0.2), GAMES))
"""Participation shape, habits' share of a score's variance, training games."""
LINEAR: Final[tuple[Influence, ...]] = ("table", "teammates", "opponents", "opposite")
MEASURES: Final = ("gain", "leakage", "difference")
"""RQ1's score, and two that stand for RQ2's: H2a's and H2c's."""
NOTHING: Final[tuple[Influence, float]] = ("table", 0.0)
QUARTER: Final[tuple[Influence, float]] = ("table", 0.25)

type Fit = tuple[Influence, float, Influence]
"""The kind and size that are true, and the kind that is fitted."""

PARTS: Final[dict[str, tuple[Fit, ...]]] = {
    "four": (
        *((*NOTHING, kind) for kind in LINEAR),
        *((*QUARTER, kind) for kind in LINEAR),
        *((kind, PROVEN[kind], kind) for kind in LINEAR),
    ),
    "pairs": ((*NOTHING, "pairs"), ("pairs", PROVEN["pairs"], "pairs")),
}
"""Lasting pairs take some fifty times as long, so they have a part of their own, without the whole
table's influence."""
GROUPS: Final = {"four": 200, "pairs": 40}
"""Groups of each setting. Group k is the same in both parts."""
CHUNK: Final = {"four": 20, "pairs": 4}
LEVELS: Final = (0.95, 0.975, 0.99, 0.995)
TOO_LOW: Final = 0.035


def settings_of(setting: tuple[float, float, int]) -> Settings:
    """``PEOPLE`` outside the held-out group, and ``games`` of them in training. The held-out
    group's own games are not used."""
    shape, rho, games = setting
    base = Case(29, shape, rho, "table", 0.0).settings
    return base.with_(
        players=round(PEOPLE / (1 - base.cohort_share)),
        other_games=games + 200,
        split=(games / (games + 200), 100 / (games + 200), 100 / (games + 200)),
        cohort_games=20,
        thousand_games=6,
    )


def training(corpus: Corpus, teams: Ints) -> tuple[dict[str, Tables], Ints]:
    """The training games' scores on each measure, by table, and their teams."""
    chosen = corpus.game_split == TRAIN
    test = replace(
        corpus, game_split=np.where(chosen, IN_POPULATION, -1)
    ).test_set("in_population")  # fmt: skip
    roster = test.obs_player.reshape(-1, SEATS)
    actions = test.obs_actions.reshape(-1, SEATS).astype(np.float64)
    fallback = corpus.uses_fallback
    share = test.obs_share_fallback if fallback else test.obs_share
    if test.obs_b2 is None:
        raise ValueError("these settings have no B2")

    def asked(y: np.ndarray) -> Tables:
        return Tables(y.reshape(-1, SEATS), actions, roster)

    gain = Tables(
        np.column_stack([test.obs_gain.reshape(-1, SEATS), test.game_gain]),
        np.column_stack([share.reshape(-1, SEATS), test.game_share(fallback)]),
        roster,
    )
    found = {"gain": gain, "leakage": asked(test.obs_leak),
             "difference": asked(test.obs_leak - test.obs_b2)}  # fmt: skip
    return found, teams[chosen]


def teams_of(corpus: Corpus, base: int, k: int, kind: Influence) -> Ints:
    """The teams that ``ways.influenced`` draws for ``kind``, drawn again in the same order."""
    rng = streams(base, k)[INFLUENCE]
    if kind == "pairs":
        p, scale = corpus.players, scales(corpus.settings)
        own = cohort_scales(corpus.settings) or scale
        draw_pairs(len(p.u), np.where(p.cohort, own.trait_rq1, scale.trait_rq1), rng)
        draw_pairs(len(p.u), np.where(p.cohort, own.trait_rq2, scale.trait_rq2), rng)
    return draw_teams(len(corpus.tables), rng)


def replicate(
    setting: tuple[float, float, int], base: int, k: int, fits: tuple[Fit, ...]
) -> np.ndarray:
    """Group ``k``'s leads at the end of the fitted kind's range, (fits, measures)."""
    zero: dict[TestSetName, tuple[float, float]] = {"cohort": (0.0, 0.0), "thousand": (0.0, 0.0)}
    plain = generate(settings_of(setting), base, k, zero)
    out = np.empty((len(fits), len(MEASURES)))
    made: dict[tuple[Influence, float], tuple[dict[str, Tables], Ints]] = {}
    for i, (kind, size, fitted) in enumerate(fits):
        if (kind, size) not in made:
            corpus = influenced(plain, base, k, kind, size)
            made[kind, size] = training(corpus, teams_of(corpus, base, k, kind))
        scores, teams = made[kind, size]
        for m, name in enumerate(MEASURES):
            out[i, m] = lead(scores[name], teams, fitted, PROVEN[fitted])
    return out


# ---------------------------------------------------------------- running


def code() -> str:
    return fingerprint("fish_research.ss1x.measuring")


def part_path(out: Path, part: str, setting: int, start: int) -> Path:
    return out / BATCH / part / f"{setting:02d}-{start:04d}.npz"


def run_chunk(part: str, setting: int, start: int, count: int, out: Path, made_by: str) -> Path:
    if made_by != code():
        raise RuntimeError("the code changed while the run was starting. Start it again")
    leads = np.stack([replicate(SETTINGS[setting], root(BATCH), start + i, PARTS[part])
                      for i in range(count)])  # fmt: skip
    path = part_path(out, part, setting, start)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp.npz")
    np.savez(temporary, code=np.array(code()), leads=leads)
    temporary.rename(path)
    return path


def read(path: Path) -> np.ndarray:
    with np.load(path) as data:
        if str(data["code"]) != code():
            raise RuntimeError(f"{path.name} was made by other code: move the folder away")
        return data["leads"]


def run(out: Path, workers: int | None = None, progress=None) -> int:
    """Run every missing chunk, the slowest first; returns how many ran."""
    todo: list[tuple[str, int, int, int]] = []
    for part in ("pairs", "four"):
        for start in range(0, GROUPS[part], CHUNK[part]):
            for setting in range(len(SETTINGS)):
                path = part_path(out, part, setting, start)
                if path.exists():
                    read(path)
                else:
                    todo.append((part, setting, start, min(CHUNK[part], GROUPS[part] - start)))
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count()) as pool:
        futures = [pool.submit(run_chunk, p, s, k, n, out, code()) for p, s, k, n in todo]
        for done, future in enumerate(as_completed(futures), start=1):
            future.result()
            if progress is not None:
                progress(done, len(todo))
    return len(todo)


def load(out: Path, part: str) -> np.ndarray:
    """(settings, groups, fits, measures)."""
    return np.stack([
        np.concatenate([read(part_path(out, part, setting, start))
                        for start in range(0, GROUPS[part], CHUNK[part])])
        for setting in range(len(SETTINGS))
    ])  # fmt: skip


def drop(level: float) -> float:
    return float(stats.chi2.ppf(level, 1)) / 2


def too_low(four: np.ndarray, pairs: np.ndarray, level: float) -> dict[str, list[float]]:
    """By kind, the share of groups whose upper end is below a truth at the end of the range,
    pooled over the settings, for each measure."""
    found: dict[str, list[float]] = {}
    for part, leads in (("four", four), ("pairs", pairs)):
        for i, (kind, size, fitted) in enumerate(PARTS[part]):
            if size == PROVEN[kind] and kind == fitted:
                found[kind] = (leads[:, :, i] > drop(level)).mean(axis=(0, 1)).tolist()
    return found


def level_kept(four: np.ndarray, pairs: np.ndarray) -> float | None:
    """The interval's level by the rule above."""
    for level in LEVELS:
        if max(x for rates in too_low(four, pairs, level).values() for x in rates) <= TOO_LOW:
            return level
    return None


def passed(four: np.ndarray, level: float, truth: tuple[Influence, float]) -> np.ndarray:
    """How often the four kinds are inside their ranges when ``truth`` is what there is, for RQ1,
    and for RQ2 on both of its measures: (settings, groups, 2)."""
    at = [i for i, fit in enumerate(PARTS["four"]) if fit[:2] == truth]
    inside = (four[:, :, at] > drop(level)).all(axis=2)
    return np.stack([inside[:, :, 0], inside[:, :, 1:].all(axis=2)], axis=2)


def passed_by_all(four: np.ndarray, pairs: np.ndarray, level: float) -> np.ndarray:
    """The same for all five kinds without any influence, in the groups that both parts have."""
    at = PARTS["pairs"].index((*NOTHING, "pairs"))
    lasting = pairs[:, :, at] > drop(level)
    inside = np.stack([lasting[:, :, 0], lasting[:, :, 1:].all(axis=2)], axis=2)
    return passed(four, level, NOTHING)[:, : inside.shape[1]] & inside


def report(out: Path) -> dict[str, object]:
    four, pairs = load(out, "four"), load(out, "pairs")
    level = level_kept(four, pairs)
    at = level or LEVELS[-1]
    names = [f"shape {s:g}, habits {r:g}, {g} games" for s, r, g in SETTINGS]
    worst = max(
        float((leads[:, :, i] > drop(at)).mean(axis=1).max())
        for part, leads in (("four", four), ("pairs", pairs))
        for i, (kind, size, fitted) in enumerate(PARTS[part])
        if size == PROVEN[kind] and kind == fitted
    )
    return {
        "code": code(),
        "groups": GROUPS,
        "level": level,
        "upper end too low": {f"{x:g}": too_low(four, pairs, x) for x in LEVELS},
        "worst single setting at that level": worst,
        "passed, RQ1 and RQ2": {
            label: dict(zip(names, rates.mean(axis=1).round(4).tolist(), strict=True))
            for label, rates in (
                ("no influence, five kinds", passed_by_all(four, pairs, at)),
                ("no influence, without pairs", passed(four, at, NOTHING)),
                ("table 0.25, without pairs", passed(four, at, QUARTER)),
            )
        },
    }
