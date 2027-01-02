"""Does the whole procedure keep its errors? (D191; docs/shared-tables.md §7, the second of its two
batches.) Written before any evening of the study was counted, and run once.

Each simulated study goes the whole way. The evening's share is measured in its training games, for
all three scores. If one of them is not shown to be at most half the tolerated share, nothing is
confirmed. Otherwise D190's tests and Holm's correction are run on its held-out group. There is no
true effect in those hypotheses that are null.

**What an evening does.** In the held-out group its share of a score's variance is 0, 0.5, 1, 1.5,
2 or 3 times the tolerated share, for all scores; or tolerable, at 1, for some and 3 for others
(``PATTERNS``). In the training group it is as large, or half as large, which is the most that
D191 assumes. On evenings that both groups play on the effect is one for both, or one for each.

**The mark.** Each hypothesis's false positives, the chance of falsely confirming any of the three
whichever are null, and false equivalence (H1a's lower tail, as in ``agreement``) are at most the
limit in every design and case.

**Designs.** The eight corners of D189's 24: 29 or 45 people in the held-out group, the flattest or
steepest participation, the weakest or strongest habits. 8,000 studies in each.

**Reported and not judged**: a held-out share three and four times the training group's; the chance
of a false confirmation or a false equivalence together; and, from the first ``FULL`` studies of
each design, how often the condition is met, and the power with it and without it.

**How it is worked out.** The tests take a twentieth of the time that measuring takes. So they come
first, and a study is measured only if something would be wrongly claimed in it. That changes no
error rate: a study without a wrong claim has none whether or not the condition is met.
"""

import hashlib
import itertools
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np

from fish_research.confirmatory.evenings import small_enough
from fish_research.confirmatory.family import ALPHA, FAMILY
from fish_research.confirmatory.procedure import from_ss1, two_way_test
from fish_research.confirmatory.shared import Layout
from fish_research.ss1.corpus import generate
from fish_research.ss1x.agreement import checks, p_values, supported, tails
from fish_research.ss1x.grid import root
from fish_research.ss1x.measuring import MEASURES, training
from fish_research.ss1x.nights import Calendar, Size, Turnout, moved, play
from fish_research.ss1x.tolerated import (
    CELLS,
    ODDS_PEOPLE,
    ZERO,
    Progress,
    save,
    stamp,
    tested,
)
from fish_research.ss1x.ways import DESIGNS, POWER_AT, base_settings_of

BATCH: Final = "evenings-whole"
MODULE: Final = "fish_research.ss1x.whole"
GROUPS: Final = 8_000
CHUNK: Final = 50
FULL: Final = 100
"""Studies of each design that are measured in every case, for the power."""
CORNERS: Final = tuple(
    design for design in DESIGNS
    if design[1] in (min(d[1] for d in DESIGNS), max(d[1] for d in DESIGNS))
    and design[2] in (min(d[2] for d in DESIGNS), max(d[2] for d in DESIGNS))
)  # fmt: skip

type Pattern = tuple[float, float, float]
"""The evening's share in the held-out group, in tolerated shares, of the gain, of leakage and of
H2c's difference. Leakage has the difference's effect, and the positions' on top if its share is
larger."""

ALIKE: Final[tuple[Pattern, ...]] = tuple((m, m, m) for m in (0.0, 0.5, 1.0, 1.5, 2.0, 3.0))
MIXED: Final[tuple[Pattern, ...]] = ((3.0, 1.0, 1.0), (1.0, 3.0, 3.0), (1.0, 3.0, 1.0))
PATTERNS: Final = (*ALIKE, *MIXED)


@dataclass(frozen=True, slots=True)
class Case:
    """``times``: how many times the training group's share the held-out group's is."""

    pattern: Pattern
    times: float
    one_effect: bool

    @property
    def name(self) -> str:
        gain, leakage, difference = self.pattern
        effect = "one effect" if self.one_effect else "two effects"
        return (
            f"gain {gain:g}, leakage {leakage:g}, difference {difference:g}; "
            f"{self.times:g} times the training group's; {effect}"
        )


JUDGED: Final = (
    Case(PATTERNS[0], 1.0, True),
    *(
        Case(pattern, times, one)
        for pattern, times, one in itertools.product(PATTERNS[1:], (1.0, 2.0), (True, False))
    ),
)
BEYOND: Final = tuple(
    Case(pattern, times, True) for pattern in ALIKE[3:] for times in (3.0, 4.0)
)  # fmt: skip
CASES: Final = (*JUDGED, *BEYOND)


@dataclass(frozen=True, slots=True)
class Rule:
    """What the runs before this one settled."""

    calendar: Calendar
    tolerated: tuple[float, float, float]
    """The tolerated share of each score, in ``MEASURES``' order."""
    level: float
    """The interval's level."""

    def __post_init__(self) -> None:
        if not all(0 < share < 1 / 3 for share in self.tolerated):
            raise ValueError("the tolerated shares are not ones that three times can be tried of")


def size_of(share: float, odds: float) -> float:
    """The size that has this share, the other way round from ``tolerated.share_of``."""
    return share / (1 - share) / odds


def sizes(pattern: Pattern, times: float, rule: Rule, at_one: np.ndarray) -> Size:
    """What gives ``pattern`` over ``times`` where the odds at size 1 are ``at_one``. The
    difference's part is on leakage's scale, so that the two go together where they are alike."""
    gain, leakage, difference = pattern
    of_gain, of_leakage = float(at_one[0]), float(at_one[1])
    own = size_of(difference * rule.tolerated[1] / times, of_leakage)
    whole = size_of(leakage * rule.tolerated[1] / times, of_leakage)
    return Size(size_of(gain * rule.tolerated[0] / times, of_gain), own, max(0.0, whole - own))


# ---------------------------------------------------------------- one study


@dataclass(frozen=True, slots=True)
class Study:
    values: np.ndarray
    """(cases, 3, 5), as ``agreement`` keeps them."""
    met: np.ndarray
    """Each case's condition: 1 met, 0 not, -1 not worked out because nothing was claimed."""
    registered: np.ndarray


def claims(values: np.ndarray) -> np.ndarray:
    """Whether anything could be wrongly claimed, by case: a test that rejects by itself, before
    Holm's correction, or H1a's lower tail."""
    _, lower = tails(values)
    return (p_values(values) <= ALPHA).any(axis=-1) | (lower[..., 0] <= ALPHA)


def replicate(design: tuple[int, float, float], base: int, k: int, rule: Rule,
              at_one: np.ndarray, *, full: bool = False) -> Study:  # fmt: skip
    """Study ``k``. ``at_one`` is the odds of the design's cell. If ``full``, every case is
    measured."""
    people = design[0]
    settings = base_settings_of(design).with_(
        players=ODDS_PEOPLE + people,
        cohort_share=people / (ODDS_PEOPLE + people),
        cohort_games=sum(rule.calendar.cohort),
        other_games=sum(rule.calendar.others),
        thousand_games=1,
    )
    played = play(settings, base, k, rule.calendar, Turnout())
    plain = generate(settings, base, k, ZERO, played.tables)
    test, fallback = plain.test_set("cohort"), plain.uses_fallback
    registered = np.array([
        two_way_test(from_ss1(test, question, fallback=fallback), h).se
        for h, question in zip(FAMILY, ("rq1", "rq2", "h2c"), strict=True)
    ])  # fmt: skip
    values = np.empty((len(CASES), len(FAMILY), 5))
    met = np.full(len(CASES), -1, dtype=np.int8)
    actions: Layout | None = None
    known: dict[tuple[str, tuple[float, ...]], bool] = {}
    for c, case in enumerate(CASES):
        ours = sizes(case.pattern, 1.0, rule, at_one)
        theirs = sizes(case.pattern, case.times, rule, at_one)
        corpus = moved(plain, played, base, k, ours, theirs, one_effect=case.one_effect)
        values[c], actions = tested(corpus, actions)
        if not (full or claims(values[c].astype(np.float32))):  # as it is kept
            continue
        scores, evening = training(corpus, played.evening)
        by = ((theirs.gain,), (theirs.leak, theirs.position), (theirs.leak,))
        met[c] = 1
        for m, name in enumerate(MEASURES):
            key = name, by[m]  # the training games are the same whenever these are
            if key not in known:
                known[key] = small_enough(
                    scores[name], evening, rule.tolerated[m] / 2, rule.level
                )  # fmt: skip
            if not known[key]:
                met[c] = 0
                break
    return Study(values, met, registered)


# ---------------------------------------------------------------- running


def part_path(out: Path, design: int, start: int) -> Path:
    return out / BATCH / f"{design:02d}-{start:05d}.npz"


def made_by(rule: Rule, at_one: np.ndarray) -> str:
    """The code, the evenings, the rule and the odds a part was made with."""
    told = repr(rule).encode() + np.ascontiguousarray(at_one, dtype=np.float64).tobytes()
    return f"{stamp(rule.calendar, MODULE)} {hashlib.sha256(told).hexdigest()[:12]}"


def run_chunk(design: int, start: int, count: int, rule: Rule, at_one: np.ndarray, out: Path,
              mark: str) -> Path:  # fmt: skip
    if mark != made_by(rule, at_one):
        raise RuntimeError("the code changed while the run was starting. Start it again")
    which = CORNERS[design]
    cell = CELLS.index(which[1:])
    studies = [
        replicate(which, root(BATCH), k, rule, at_one[cell], full=k < FULL)
        for k in range(start, start + count)
    ]
    path = part_path(out, design, start)
    save(
        path,
        code=np.array(mark),
        values=np.stack([s.values for s in studies]).astype(np.float32),
        met=np.stack([s.met for s in studies]),
        registered=np.stack([s.registered for s in studies]),
    )
    return path


def read_part(path: Path, mark: str) -> dict[str, np.ndarray]:
    with np.load(path) as data:
        if str(data["code"]) != mark:
            raise RuntimeError(
                f"{path} was made by other code or under another rule: move its folder away"
            )
        return {name: data[name] for name in ("values", "met", "registered")}


def run(out: Path, rule: Rule, at_one: np.ndarray, workers: int | None = None,
        progress: Progress | None = None) -> int:  # fmt: skip
    """Run every missing part, a round of all designs at a time. Safe to stop and run again."""
    mark = made_by(rule, at_one)
    todo = []
    for start in range(0, GROUPS, CHUNK):
        for design in range(len(CORNERS)):
            path = part_path(out, design, start)
            if path.exists():
                read_part(path, mark)
            else:
                todo.append((design, start, min(CHUNK, GROUPS - start)))
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count()) as pool:
        futures = [pool.submit(run_chunk, d, a, n, rule, at_one, out, mark) for d, a, n in todo]
        for done, future in enumerate(as_completed(futures), start=1):
            future.result()
            if progress is not None:
                progress(done, len(todo))
    return len(todo)


def load(out: Path, rule: Rule, at_one: np.ndarray, design: int) -> dict[str, np.ndarray]:
    mark = made_by(rule, at_one)
    parts = [read_part(part_path(out, design, start), mark) for start in range(0, GROUPS, CHUNK)]
    return {name: np.concatenate([p[name] for p in parts]) for name in parts[0]}


# ---------------------------------------------------------------- judging


def through(values: np.ndarray, met: np.ndarray) -> np.ndarray:
    """``values``, (studies, 3, 5), with no standard error where the condition is not met. Then no
    test rejects and no interval is bounded, which is p = 1 for all three and no equivalence."""
    if (claims(values) & (met < 0)).any():
        raise ValueError("a study with a claim was not measured")
    out = values.astype(np.float64)
    out[met != 1, :, 1:] = np.nan
    return out


def either(values: np.ndarray, planned: np.ndarray) -> float:
    """The chance of falsely confirming H2a or H2c, or of a false equivalence, when those two are
    null and RQ1's gain is at the margin's edge. The edge is taken to be far enough from 0 that
    only the nearer end of the interval counts, which can only make this larger."""
    p = p_values(values)
    p[:, 0] = p_values(values, planned)[:, 0]
    _, lower = tails(values)
    return float((supported(p)[:, 1:].any(axis=1) | (lower[:, 0] <= ALPHA)).mean())


def judge(data: dict[str, np.ndarray], c: int) -> tuple[dict[str, float], float]:
    """One design's error rates in case ``c``, and the chance of either mistake."""
    planned = np.nanmean(data["registered"], axis=0) * [POWER_AT[h] for h in FAMILY]
    values = through(data["values"][:, c], data["met"][:, c])
    return checks(values, planned), either(values, planned)


def power(data: dict[str, np.ndarray], c: int) -> dict[str, float]:
    """From the studies that were measured in every case: how often the condition is met, and how
    often at least one hypothesis is confirmed at the planned effects, with and without it."""
    planned = np.nanmean(data["registered"], axis=0) * [POWER_AT[h] for h in FAMILY]
    values, met = data["values"][:FULL, c].astype(np.float64), data["met"][:FULL, c]
    if (met < 0).any():
        raise ValueError("these studies were to be measured in every case")
    found = supported(p_values(values, planned)).any(axis=1)
    return {
        "condition met": float(met.mean()),
        "any confirmed without the condition": float(found.mean()),
        "any confirmed": float((found & (met == 1)).mean()),
    }


def report(out: Path, rule: Rule, at_one: np.ndarray, limit: float) -> dict[str, object]:
    errors = np.zeros((len(CORNERS), len(CASES)))
    both = np.zeros_like(errors)
    worst: dict[str, float] = {}
    powers: list[list[dict[str, float]]] = []
    for d in range(len(CORNERS)):
        data = load(out, rule, at_one, d)
        for c in range(len(CASES)):
            rates, both[d, c] = judge(data, c)
            errors[d, c] = max(rates.values())
            if c < len(JUDGED):
                for name, rate in rates.items():
                    worst[name] = max(worst.get(name, 0.0), rate)
        powers.append([power(data, c) for c in range(len(CASES))])
    judged = errors[:, : len(JUDGED)]
    return {
        "made by": made_by(rule, at_one),
        "studies in each design": GROUPS,
        "tolerated share": dict(zip(MEASURES, rule.tolerated, strict=True)),
        "level": rule.level,
        "limit": limit,
        "passes": bool(judged.max() <= limit),
        "worst error": float(judged.max()),
        "worst of each check": worst,
        "cases": {
            case.name: {
                "judged": c < len(JUDGED),
                "worst error": float(errors[:, c].max()),
                "in design": CORNERS[int(errors[:, c].argmax())],
                "either mistake (not judged)": float(both[:, c].max()),
                **{
                    name: round(float(np.mean([p[c][name] for p in powers])), 4)
                    for name in powers[0][c]
                },
            }
            for c, case in enumerate(CASES)
        },
    }
