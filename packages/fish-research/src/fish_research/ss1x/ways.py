"""Choosing between ways of getting the main tests' standard error (SS1 Shared Tables Plan, 4 and
5 as amended on 30 December 2026; D183). The rule is written here before any way but the
registered one has been run.

**Batches**, each on its own root. All judge the same 24 designs (``DESIGNS``): 29 and 45
players, three participation shapes, four values of rho; each under the 21 cases of influence
(``CASES``: none, and five kinds at four coefficients), 150 games, no true effect.

- ``tables-limit``: 4,000 groups, the registered way alone. The error limit is derived from it.
- ``tables-try``: 1,000 groups, every way. To find faults. It decides nothing.
- ``tables-selection`` and ``tables-validation``: 8,000 groups, judged.
- ``tables-pairs``: 8,000 groups, the way that was chosen, under no influence and lasting pairs at
  1, 1.5, 2 and 3 (``PAIR_CASES``). It sets how much of that kind the test may meet (D187).

**One corpus, 21 cases.** Influence only adds to scores, so a group is simulated once without it and
the 21 cases are made from it (``influenced``), each the same as ``ss1.corpus.generate`` gives with
those settings. What the added habits do to the validation split's estimates, and so to RQ1's
shares, is carried through.

**False equivalence without a margin.** H1a's gain is declared negligible if its 90% interval
lies inside (-m, m). Adding m·d to every score moves the estimate by m and leaves its standard error
as it was, so with a true effect of m the interval lies below m only if the untouched one lies below
0: the test's 5% error in the lower tail. With -m it is the upper tail. Lying inside the other end,
and the bootstrap's interval as well, can only make it rarer. So the two tails' error rates are the
largest that false equivalence can be, whatever the margin, and they are what is judged.

**Coverage.** With a true effect of 0 the 95% interval covers it when the two-sided p is above 0.05.

**Power.** Adding t·d to every score gives an effect of exactly t with the same standard error, so
power needs no corpora of its own.
"""

import itertools
import json
import os
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Final

import numpy as np
from scipy import stats

from fish_research.codeprint import fingerprint
from fish_research.confirmatory.family import ALPHA, FAMILY, SIDES
from fish_research.confirmatory.procedure import from_ss1, two_way_test
from fish_research.confirmatory.shared import Layout, Tables, Way
from fish_research.ss1.corpus import VALIDATION, Corpus, generate, streams
from fish_research.ss1.model import cohort_scales, draw_pairs, draw_teams, others, scales
from fish_research.ss1.settings import INFLUENCE, SEATS, Influence, Settings, TestSetName
from fish_research.ss1x.grid import root
from fish_research.ss1x.limit import Limit, _holm_any, _ranks, _seed, calibrate
from fish_research.ss1x.tables import COEFFICIENTS, KINDS, RHOS, SHAPES, Case

JUDGED_PLAYERS: Final = (29, 45)
DESIGNS: Final[tuple[tuple[int, float, float], ...]] = tuple(
    itertools.product(JUDGED_PLAYERS, SHAPES, RHOS)
)
CASES: Final[tuple[tuple[Influence, float], ...]] = (
    ("table", 0.0),
    *itertools.product(KINDS, COEFFICIENTS),
)
PAIR_CASES: Final[tuple[tuple[Influence, float], ...]] = (
    ("table", 0.0),
    *itertools.product(("pairs",), (1.0, 1.5, 2.0, 3.0)),
)
CHUNK: Final = 100
BATCHES: Final[dict[str, int]] = {
    "tables-limit": 4_000,
    "tables-try": 1_000,
    "tables-selection": 8_000,
    "tables-validation": 8_000,
    "tables-pairs": 8_000,
}
"""Each batch's groups per design."""
JUDGED_UP_TO: Final = 0.5
"""A way is put forward only if it passes up to this coefficient."""
COVERAGE: Final = 0.93
POWER_AT: Final = {"H1a": 2.49, "H2a": 2.49, "H2c": 2.80}
"""True effects for power, in the registered way's average standard errors (docs/mde.md)."""
TIED: Final = 0.01


def cases_of(batch: str) -> tuple[tuple[Influence, float], ...]:
    return PAIR_CASES if batch == "tables-pairs" else CASES


def base_settings_of(design: tuple[int, float, float]) -> Settings:
    players, shape, rho = design
    return Case(players, shape, rho, "table", 0.0).settings


# ---------------------------------------------------------------- one corpus, every influence


def influenced(corpus: Corpus, base: int, k: int, kind: Influence, coefficient: float) -> Corpus:
    """``corpus``, made without influence as corpus ``k`` of root ``base``, with it."""
    s = corpus.settings
    if s.influence:
        raise ValueError("the corpus already has influence")
    if not coefficient:
        return corpus
    rng = streams(base, k)[INFLUENCE]
    p, tables, counts = corpus.players, corpus.tables, corpus.counts
    one = two = None
    if kind == "pairs":
        scale = scales(s)
        own = cohort_scales(s) or scale
        one = draw_pairs(len(p.u), np.where(p.cohort, own.trait_rq1, scale.trait_rq1), rng)
        two = draw_pairs(len(p.u), np.where(p.cohort, own.trait_rq2, scale.trait_rq2), rng)
    teams = draw_teams(len(tables), rng)
    heard = coefficient * others(kind, p.u, tables, teams, one).ravel()
    heard2 = coefficient * others(kind, p.u2, tables, teams, two).ravel()
    # What it adds to each category of each observation, as in ``generate``.
    size = counts * np.abs(s.gain_weights())[None, :] * s.trait_mask[None, :]
    added = heard[:, None] * size
    gain = corpus.obs_gain + added.sum(axis=1)
    # The validation split's estimates, from its scores with the addition.
    in_validation = corpus.game_split == VALIDATION
    rows = np.repeat(in_validation, SEATS)
    exposure = corpus.exposure + added[rows].sum(axis=0) / counts[rows].sum(axis=0)
    total = gain.reshape(-1, SEATS)[in_validation].sum(axis=1) + corpus.game_gain[in_validation]
    cards = corpus.game_cards[in_validation]
    r_val = float(total.sum() / cards.sum())
    scores = (total - r_val * cards) / cards.sum()
    n = len(cards)
    return replace(
        corpus,
        settings=s.with_(influence=coefficient, influence_kind=kind),
        obs_gain=gain,
        obs_leak=corpus.obs_leak + heard2 * (counts @ s.trait_mask),
        exposure=exposure,
        r_val=r_val,
        r_val_se=float(np.sqrt(n / (n - 1) * (scores**2).sum())),
    )


@dataclass(frozen=True, slots=True)
class Group:
    """One simulated group under every case and way: arrays (cases, ways, 3 hypotheses)."""

    p: np.ndarray
    estimate: np.ndarray
    se: np.ndarray
    df: np.ndarray
    fallback: np.ndarray


def replicate(
    design: tuple[int, float, float],
    base: int,
    k: int,
    ways: tuple[Way, ...],
    cases: tuple[tuple[Influence, float], ...] | None = None,
) -> Group:
    """Group ``k`` of ``design`` from root ``base``, under each of ``cases`` (``CASES``)."""
    cases = CASES if cases is None else cases
    zero: dict[TestSetName, tuple[float, float]] = {"cohort": (0.0, 0.0), "thousand": (0.0, 0.0)}
    plain = generate(base_settings_of(design), base, k, zero)
    out = np.full((5, len(cases), len(ways), len(FAMILY)), np.nan)
    actions: Layout | None = None
    for c, (kind, coefficient) in enumerate(cases):
        corpus = influenced(plain, base, k, kind, coefficient)
        test, fallback = corpus.test_set("cohort"), corpus.uses_fallback
        roster = test.obs_player.reshape(-1, SEATS)
        for m, (h, question) in enumerate(zip(FAMILY, ("rq1", "rq2", "h2c"), strict=True)):
            registered = two_way_test(from_ss1(test, question, fallback=fallback), h)
            if ways == ("registered",):
                found = {"registered": registered}
            else:
                if question == "rq1":
                    share = test.obs_share_fallback if fallback else test.obs_share
                    t = Tables(
                        np.column_stack([test.obs_gain.reshape(-1, SEATS), test.game_gain]),
                        np.column_stack([share.reshape(-1, SEATS), test.game_share(fallback)]),
                        roster,
                    )
                    layout = Layout(t)
                else:
                    b2 = test.obs_b2 if question == "h2c" else None
                    y = test.obs_leak if b2 is None else test.obs_leak - b2
                    t = Tables(y.reshape(-1, SEATS), test.obs_actions.reshape(-1, SEATS), roster)
                    actions = layout = actions or Layout(t, many=True)
                found = layout.tests(t, h, registered, ways)
            for w, way in enumerate(ways):
                r = found[way]
                df = np.nan if r.df is None else r.df
                out[:, c, w, m] = (r.p, r.estimate, r.se, df, r.fallback)
    return Group(*out)


# ---------------------------------------------------------------- running


def chunk_path(out: Path, batch: str, design: int, start: int) -> Path:
    return out / batch / f"{design:02d}" / f"{start:05d}.npz"


class MixedCodeError(RuntimeError):
    """Parts on disk that this version of the code did not make."""


def code() -> str:
    """The fingerprint of this module and all it uses."""
    return fingerprint("fish_research.ss1x.ways")


def _save(path: Path, **arrays: np.ndarray) -> None:
    """Whole or not at all."""
    temporary = path.with_suffix(".tmp.npz")
    np.savez(temporary, allow_pickle=False, **arrays)
    temporary.rename(path)


def parts(out: Path, batch: str) -> list[Path]:
    """Every part of ``batch`` on disk."""
    found = sorted((out / batch).glob("[0-9]*/[0-9]*.npz"))
    return [path for path in found if not path.name.endswith(".tmp.npz")]


def stamp(path: Path) -> str | None:
    """The fingerprint of the code that made a part; None if it was made before parts had one."""
    with np.load(path) as data:
        return str(data["code"]) if "code" in data.files else None


def strangers(out: Path, batch: str) -> list[Path]:
    """The parts of ``batch`` that do not have this code's stamp."""
    return [path for path in parts(out, batch) if stamp(path) != code()]


def refuse_strangers(out: Path, batch: str) -> None:
    found = strangers(out, batch)
    if found:
        raise MixedCodeError(
            f"{len(found)} of {len(parts(out, batch))} parts of {batch} were made by another "
            f"version of the code, or before parts were stamped. Run it with --check first"
        )


def recheck(path: Path, batch: str) -> bool:
    """Make a part's first group again with this code. If every p, estimate, standard error and
    degree of freedom is the same, the part gets this code's stamp. If not, it is left as it is.

    One group speaks for its part because a part is made in one go by one process. It has every
    case, way and test."""
    with np.load(path) as data:
        saved = {name: data[name] for name in data.files}
    design, start = int(path.parent.name), int(path.stem)
    ways: tuple[Way, ...] = tuple(saved["ways"].tolist())
    group = replicate(DESIGNS[design], root(batch), start, ways, cases_of(batch))
    base = np.stack([group.estimate[0], group.se[0], group.df[0]], axis=-1)
    for now, then in ((group.p, saved["p"][0]), (base, saved["base"][0])):
        if not np.allclose(now, then, rtol=1e-8, atol=1e-12, equal_nan=True):
            return False
    _save(path, **{**saved, "code": np.array(code())})
    return True


def recheck_all(batch: str, out: Path, workers: int | None = None, progress=None) -> list[Path]:
    """``recheck`` every part without this code's stamp; returns those that differ."""
    todo = strangers(out, batch)
    differ = []
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count()) as pool:
        for done, (path, same) in enumerate(
            zip(todo, pool.map(recheck, todo, itertools.repeat(batch)), strict=True), start=1
        ):
            if not same:
                differ.append(path)
            if progress is not None:
                progress(done, len(todo))
    return differ


def run_chunk(batch: str, design: int, start: int, count: int, ways: tuple[Way, ...],
              out: Path, made_by: str | None = None) -> Path:  # fmt: skip
    """Groups ``start`` to ``start + count`` of the ``design``-th design, saved whole or not at
    all. p is kept for every group; estimates, standard errors and degrees of freedom for the
    groups without influence, and their sums for the rest. ``made_by`` is the fingerprint that the
    run began with: a worker that finds other code stops."""
    if made_by is not None and made_by != code():
        raise MixedCodeError("the code changed while the run was starting. Start it again")
    groups = [
        replicate(DESIGNS[design], root(batch), start + i, ways, cases_of(batch))
        for i in range(count)
    ]
    estimate = np.stack([g.estimate for g in groups])
    se, df = np.stack([g.se for g in groups]), np.stack([g.df for g in groups])
    path = chunk_path(out, batch, design, start)
    path.parent.mkdir(parents=True, exist_ok=True)
    _save(
        path,
        code=np.array(code()),
        ways=np.array(ways),
        p=np.stack([g.p for g in groups]),
        base=np.stack([estimate[:, 0], se[:, 0], df[:, 0]], axis=-1),
        sums=np.stack([
            np.full(estimate.shape[1:], float(count)), estimate.sum(axis=0),
            (estimate**2).sum(axis=0), (se**2).sum(axis=0), df.sum(axis=0),
            np.stack([g.fallback for g in groups]).sum(axis=0),
        ]),
    )  # fmt: skip
    return path


def tasks(batch: str, out: Path) -> Iterator[tuple[int, int, int]]:
    """Every missing chunk, a round of all designs at a time."""
    for start in range(0, BATCHES[batch], CHUNK):
        for design in range(len(DESIGNS)):
            if not chunk_path(out, batch, design, start).exists():
                yield design, start, min(CHUNK, BATCHES[batch] - start)


def run(batch: str, ways: tuple[Way, ...], out: Path, workers: int | None = None,
        progress=None) -> int:  # fmt: skip
    """Run every missing chunk in parallel; returns how many ran. Safe to stop and run again, and
    refuses to go on from parts that other code made."""
    refuse_strangers(out, batch)
    todo = list(tasks(batch, out))
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count()) as pool:
        futures = [pool.submit(run_chunk, batch, d, s, c, ways, out, code()) for d, s, c in todo]
        for done, future in enumerate(as_completed(futures), start=1):
            future.result()
            if progress is not None:
                progress(done, len(futures))
    return len(todo)


@dataclass(frozen=True, slots=True)
class Loaded:
    """One design's groups in a batch."""

    ways: tuple[str, ...]
    p: np.ndarray
    """(groups, cases, ways, 3)."""
    base: np.ndarray
    """Without influence: (groups, ways, 3, [estimate, se, df])."""
    sums: np.ndarray
    """([groups, estimate, estimate², se², df, fallbacks], cases, ways, 3)."""


def load(out: Path, batch: str, design: int) -> Loaded:
    found = []
    for path in sorted((out / batch / f"{design:02d}").glob("[0-9]*.npz")):
        if path.name.endswith(".tmp.npz"):
            continue
        with np.load(path) as data:
            found.append({name: data[name] for name in data.files})
    if any(str(f.get("code")) != code() for f in found):
        raise MixedCodeError(f"{batch}, design {design}: parts that other code made")
    if not found:
        raise FileNotFoundError(f"{batch} has no groups of design {design} in {out}")
    ways = {tuple(f["ways"].tolist()) for f in found}
    if len(ways) != 1:
        raise ValueError(f"{batch}, design {design}: chunks with different ways")
    return Loaded(ways.pop(), np.concatenate([f["p"] for f in found]),
                  np.concatenate([f["base"] for f in found]),
                  np.sum([f["sums"] for f in found], axis=0))  # fmt: skip


# ---------------------------------------------------------------- the limit (rule, point 2)


def valid_test(p: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """The five checks of one case under an exactly valid test, from the registered way's p,
    (groups, 3): each p replaced by its rank, as D148 does. Columns: the three tests, H1a's lower
    tail, and any of the three supported after Holm."""
    u = np.column_stack([_ranks(p[:, m], rng) for m in range(p.shape[1])])
    lower = (1.0 - u[:, 0] + 1.0 / len(u)) <= ALPHA
    any_ = _holm_any(u, [0, 1, 2])
    return np.column_stack([u <= ALPHA, lower, any_])


def derive_limit(out: Path) -> Limit:
    """The error limit for 8,000 groups, from ``tables-limit``."""
    rng = np.random.default_rng(_seed() + 2)
    columns = []
    for design in range(len(DESIGNS)):
        p = load(out, "tables-limit", design).p[:, :, 0, :]
        if len(p) != BATCHES["tables-limit"]:
            raise ValueError(f"design {design} has {len(p)} groups, not all of them")
        columns += [valid_test(p[:, c], rng) for c in range(len(CASES))]
    return calibrate(np.column_stack(columns), "tables-limit, the registered way",
                     replications=BATCHES["tables-selection"], seed=_seed() + 3)  # fmt: skip


# ---------------------------------------------------------------- judging (rule, points 1 and 3-6)


def errors(p: np.ndarray) -> dict[str, float]:
    """One case's five error rates, from p of shape (groups, 3)."""
    rates = {f"error {h}": float((p[:, m] <= ALPHA).mean()) for m, h in enumerate(FAMILY)}
    rates["lower tail H1a"] = float((1.0 - p[:, 0] <= ALPHA).mean())
    rates["family-wise error"] = float(_holm_any(p, [0, 1, 2]).mean())
    return rates


def coverages(p: np.ndarray) -> dict[str, float]:
    found = {}
    for m, h in enumerate(FAMILY):
        two = p[:, m] if SIDES[h] == "two" else 2 * np.minimum(p[:, m], 1.0 - p[:, m])
        found[f"coverage {h}"] = float((two > ALPHA).mean())
    return found


@dataclass(frozen=True, slots=True)
class Judged:
    """One way in one batch."""

    way: str
    passes_up_to: float | None
    """The largest coefficient up to which it passes; None if it fails without influence."""
    worst_error: dict[str, float]
    """By coefficient."""
    lowest_coverage: dict[str, float]
    power: float
    """Size-adjusted, the average over tests and designs (rule, point 4)."""
    all_three: float
    """The chance of supporting all three together, the average over designs."""
    fallbacks: float
    """The largest share of groups in which the registered way stood in."""


def shifted_p(base: np.ndarray, theta: np.ndarray) -> np.ndarray:
    """p for true effects ``theta`` (one per hypothesis), from groups without any effect:
    ``base`` has (groups, 3, [estimate, se, df])."""
    z = (base[..., 0] + theta) / base[..., 1]
    p = stats.t.sf(z, base[..., 2])
    two = np.array([SIDES[h] == "two" for h in FAMILY])
    return np.where(two, 2 * stats.t.sf(np.abs(z), base[..., 2]), p)


def judge(
    found: list[Loaded], limit: float, cases: tuple[tuple[Influence, float], ...] | None = None
) -> list[Judged]:
    """Every way in a batch, from its designs in order and its ``cases`` (``CASES``)."""
    cases = CASES if cases is None else cases
    ways = found[0].ways
    if "registered" not in ways:
        raise ValueError("a batch needs the registered way: power is set by it")
    levels = sorted({c for _, c in cases})
    out = []
    for w, way in enumerate(ways):
        worst = dict.fromkeys(levels, 0.0)
        lowest = dict.fromkeys(levels, 1.0)
        power, together, fallbacks = [], [], 0.0
        for data in found:
            for c, (_, coefficient) in enumerate(cases):
                p = data.p[:, c, w, :]
                worst[coefficient] = max(worst[coefficient], *errors(p).values())
                lowest[coefficient] = min(lowest[coefficient], *coverages(p).values())
            fallbacks = max(fallbacks, float((data.sums[5, :, w] / data.sums[0, :, w]).max()))
            registered = data.base[:, ways.index("registered"), :, 1].mean(axis=0)
            theta = registered * np.array([POWER_AT[h] for h in FAMILY])
            moved = shifted_p(data.base[:, w], theta)
            cut = np.quantile(data.p[:, 0, w, :], ALPHA, axis=0, method="inverted_cdf")
            power.append((moved <= cut).mean(axis=0).mean())
            order = np.sort(moved, axis=1)
            together.append(((order * np.array([3, 2, 1])) <= ALPHA).all(axis=1).mean())
        passed: float | None = None
        for level in levels:
            if worst[level] > limit or lowest[level] < COVERAGE:
                break
            passed = level
        out.append(Judged(
            way, passed, {f"{c:g}": worst[c] for c in levels},
            {f"{c:g}": lowest[c] for c in levels}, float(np.mean(power)),
            float(np.mean(together)), fallbacks,
        ))  # fmt: skip
    return out


def choose(judged: list[Judged]) -> str:
    """The way put forward on the selection batch (rule, points 3 and 4)."""

    def enough(j: Judged) -> bool:
        return j.passes_up_to is not None and j.passes_up_to >= JUDGED_UP_TO

    by_way = {j.way: j for j in judged}
    if enough(by_way["registered"]):
        return "registered"
    others_ = [j for j in judged if j.way != "registered" and enough(j)]
    if not others_:
        return "registered"
    best = max(j.power for j in others_)
    tied = [j for j in others_ if j.power >= best - TIED]
    return min(
        tied, key=lambda j: max(e for c, e in j.worst_error.items() if float(c) <= JUDGED_UP_TO)
    ).way


def proven_range(selection: Judged, validation: Judged) -> float | None:
    """The largest coefficient up to which a way passes in both batches (rule, point 6)."""
    if selection.passes_up_to is None or validation.passes_up_to is None:
        return None
    return min(selection.passes_up_to, validation.passes_up_to)


def used(chosen: str, validation: list[Judged]) -> str:
    """The way used after the validation batch (rule, point 5)."""
    found = next(j for j in validation if j.way == chosen)
    if found.passes_up_to is not None and found.passes_up_to >= JUDGED_UP_TO:
        return chosen
    return "registered"


def as_json(judged: list[Judged], limit: float, groups: int, chosen: str | None) -> str:
    found: dict[str, object] = {"limit": limit, "groups": groups, "code": code()}
    if chosen is not None:
        found["put forward"] = chosen
    return json.dumps({**found, "ways": [asdict(j) for j in judged]}, indent=1) + "\n"
