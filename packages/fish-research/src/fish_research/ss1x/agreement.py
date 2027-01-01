"""The batch for confirming only if both repairs agree (SS1 Shared Tables Plan, "The proposal
revised"; D189). Written down and approved before it was built.

24 designs (``ways.DESIGNS``), 8,000 groups in each on fresh seeds, no true effect, and 38 cases of
influence (``CASES``): none; the whole table, teammates, opponents and opposite signs at seven
sizes; lasting pairs at three; others' habits only, a player's own counting for nothing; and two
mixtures. One more case is reported and not judged: an effect shared by all games of one evening.

**Passing.** In every design and case:

- each test's false positives and H1a's error in its lower tail are at most the limit, and so is
  the chance of any false claim, when all three hypotheses are null and when only some are. The
  others then have the effects the study was planned for, or effects too large to miss;
- the 95% intervals cover the truth in at least 93% of groups.

H1a's lower tail bounds false equivalence, as in ``ways``. An added effect moves an estimate and not
its standard error, so the partial nulls and the power need no groups of their own.

Raw estimates and both repairs are kept for every group and case, so nothing about the p-values is
decided when the groups are made.
"""

import itertools
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Final

import numpy as np
from scipy import stats

from fish_research.codeprint import fingerprint
from fish_research.confirmatory.agreed import REPAIRS, effective_people
from fish_research.confirmatory.family import ALPHA, FAMILY, SIDES
from fish_research.confirmatory.procedure import from_ss1, two_way_test
from fish_research.confirmatory.shared import Layout, Tables
from fish_research.ss1.corpus import COHORT, VALIDATION, Corpus, generate, streams
from fish_research.ss1.model import cohort_scales, draw_pairs, draw_teams, others, scales
from fish_research.ss1.settings import INFLUENCE, SEATS, Influence, TestSetName
from fish_research.ss1x.grid import root
from fish_research.ss1x.ways import COVERAGE, DESIGNS, POWER_AT, base_settings_of

BATCH: Final = "tables-agreed"
GROUPS: Final = 8_000
CHUNK: Final = 50
EVENING: Final = 10
"""Games in one evening, in the stress setting."""
WHO: Final[tuple[Influence, ...]] = ("table", "teammates", "opponents", "opposite")
SIZES: Final = (0.1, 0.25, 0.5, 1, 2, 4, 10)


@dataclass(frozen=True, slots=True)
class Case:
    """Who influences whom and how much, and whether a player's own habit counts."""

    influence: tuple[tuple[Influence, float], ...] = ()
    own: bool = True
    evening: bool = False

    @property
    def name(self) -> str:
        parts = [f"{kind} {size:g}" for kind, size in self.influence]
        parts += [] if self.own else ["no habit of one's own"]
        parts += ["a shared evening"] if self.evening else []
        return " + ".join(parts) or "none"


JUDGED: Final[tuple[Case, ...]] = (
    Case(),
    *(Case(((kind, size),)) for kind, size in itertools.product(WHO, SIZES)),
    *(Case((("pairs", size),)) for size in (1, 3, 10)),
    *(Case(((kind, 10),), own=False) for kind in WHO),
    Case((("pairs", 3), ("table", 1))),
    Case((("pairs", 3), ("teammates", 2))),
)
CASES: Final = (*JUDGED, Case(evening=True))


def under(corpus: Corpus, base: int, k: int, case: Case) -> Corpus:
    """``corpus``, made without influence as corpus ``k`` of root ``base``, under ``case``. For one
    kind of influence it is ``ways.influenced``'s corpus."""
    s = corpus.settings
    if s.influence:
        raise ValueError("the corpus already has influence")
    p, tables, counts = corpus.players, corpus.tables, corpus.counts
    rng = streams(base, k)[INFLUENCE]
    one = two = None
    if any(kind == "pairs" for kind, _ in case.influence):
        scale = scales(s)
        own = cohort_scales(s) or scale
        one = draw_pairs(len(p.u), np.where(p.cohort, own.trait_rq1, scale.trait_rq1), rng)
        two = draw_pairs(len(p.u), np.where(p.cohort, own.trait_rq2, scale.trait_rq2), rng)
    teams = draw_teams(len(tables), rng)
    heard, heard2 = np.zeros(tables.size), np.zeros(tables.size)
    for kind, size in case.influence:
        heard += size * others(kind, p.u, tables, teams, one).ravel()
        heard2 += size * others(kind, p.u2, tables, teams, two).ravel()
    if not case.own:
        heard -= p.u[tables.ravel()]
        heard2 -= p.u2[tables.ravel()]
    weighed = counts * np.abs(s.gain_weights())[None, :]
    added = heard[:, None] * weighed * s.trait_mask[None, :]
    leaked = heard2 * (counts @ s.trait_mask)
    if case.evening:  # of the held-out group's games alone: the others' are not tested
        ours = np.flatnonzero(corpus.game_split == COHORT)
        shared = np.random.default_rng([base, k, EVENING]).standard_normal((2, len(ours)))
        evening = np.zeros((2, len(tables)))
        evening[:, ours] = shared[:, np.arange(len(ours)) // EVENING]
        each = np.repeat(evening, SEATS, axis=1)
        added = added + scales(s).game_rq1 * each[0][:, None] * weighed
        leaked = leaked + scales(s).game_rq2 * each[1] * counts.sum(axis=1)
    gain = corpus.obs_gain + added.sum(axis=1)
    # The validation split's estimates, from its scores with the addition (``ways.influenced``).
    chosen = corpus.game_split == VALIDATION
    rows = np.repeat(chosen, SEATS)
    exposure = corpus.exposure + added[rows].sum(axis=0) / counts[rows].sum(axis=0)
    total = gain.reshape(-1, SEATS)[chosen].sum(axis=1) + corpus.game_gain[chosen]
    cards = corpus.game_cards[chosen]
    r_val = float(total.sum() / cards.sum())
    scores = (total - r_val * cards) / cards.sum()
    n = len(cards)
    return replace(
        corpus,
        obs_gain=gain,
        obs_leak=corpus.obs_leak + leaked,
        exposure=exposure,
        r_val=r_val,
        r_val_se=float(np.sqrt(n / (n - 1) * (scores**2).sum())),
    )


@dataclass(frozen=True, slots=True)
class Group:
    values: np.ndarray
    """(cases, 3 hypotheses, [estimate, leave-out's se and df, the model's se and df]); NaN for a
    repair without a usable variance."""
    registered: np.ndarray
    """The registered test's standard errors without influence, which the planned effects are
    multiples of."""
    people: tuple[float, float]
    """How many have scores, and their effective number."""


def replicate(design: tuple[int, float, float], base: int, k: int,
              cases: tuple[Case, ...] = CASES) -> Group:  # fmt: skip
    """Group ``k`` of ``design`` from root ``base``."""
    zero: dict[TestSetName, tuple[float, float]] = {"cohort": (0.0, 0.0), "thousand": (0.0, 0.0)}
    plain = generate(base_settings_of(design), base, k, zero)
    out = np.full((len(cases), len(FAMILY), 5), np.nan)
    actions: Layout | None = None
    for c, case in enumerate(cases):
        corpus = under(plain, base, k, case)
        test, fallback = corpus.test_set("cohort"), corpus.uses_fallback
        roster = test.obs_player.reshape(-1, SEATS)
        share = test.obs_share_fallback if fallback else test.obs_share
        gain = Tables(
            np.column_stack([test.obs_gain.reshape(-1, SEATS), test.game_gain]),
            np.column_stack([share.reshape(-1, SEATS), test.game_share(fallback)]),
            roster,
        )
        if test.obs_b2 is None:
            raise ValueError("these settings have no B2")
        for m, y in enumerate((None, test.obs_leak, test.obs_leak - test.obs_b2)):
            if y is None:
                t, layout = gain, Layout(gain)
            else:
                t = Tables(y.reshape(-1, SEATS), test.obs_actions.reshape(-1, SEATS), roster)
                actions = layout = actions or Layout(t, many=True)
            out[c, m, 0] = t.y.sum() / t.d.sum()
            for r, repair in enumerate(layout.repairs(t, REPAIRS).values()):
                if repair is not None:
                    out[c, m, 1 + 2 * r : 3 + 2 * r] = repair.se, repair.df
    test, fallback = plain.test_set("cohort"), plain.uses_fallback
    registered = [
        two_way_test(from_ss1(test, question, fallback=fallback), h).se
        for h, question in zip(FAMILY, ("rq1", "rq2", "h2c"), strict=True)
    ]
    games = np.bincount(test.obs_player)
    return Group(out, np.array(registered), (float(len(games)), effective_people(games)))


# ---------------------------------------------------------------- p-values of many groups at once

TWO: Final = np.array([SIDES[h] == "two" for h in FAMILY])


def tails(values: np.ndarray, effect: np.ndarray | float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """``agreed.Agreed``'s upper and lower p for an array of (..., 3, 5), with ``effect`` added to
    each hypothesis's estimate."""
    estimate = values[..., 0] + effect
    found = []
    for tail in (stats.t.sf, stats.t.cdf):
        p = np.stack(
            [tail(estimate / values[..., at], values[..., at + 1]) for at in (1, 3)], axis=-1
        )
        p = np.where(np.isfinite(values[..., [1, 3]]), p, -1.0).max(axis=-1)
        found.append(np.where(p < 0, 1.0, p))  # no repair at all
    return found[0], found[1]


def p_values(values: np.ndarray, effect: np.ndarray | float = 0.0) -> np.ndarray:
    upper, lower = tails(values, effect)
    return np.where(TWO, np.minimum(1.0, 2 * np.minimum(upper, lower)), upper)


def supported(p: np.ndarray) -> np.ndarray:
    """Which of three hypotheses Holm's correction supports, (groups, 3)."""
    order = np.argsort(p, axis=1, kind="stable")
    steps = np.take_along_axis(p, order, axis=1) * np.array([3, 2, 1]) <= ALPHA
    kept = np.cumprod(steps, axis=1).astype(bool)
    found = np.zeros_like(kept)
    np.put_along_axis(found, order, kept, axis=1)
    return found


NULLS: Final = tuple(
    null for n in (3, 2, 1) for null in itertools.combinations(range(len(FAMILY)), n)
)
"""Which hypotheses are null: all three, each two, each one."""


def checks(values: np.ndarray, planned: np.ndarray) -> dict[str, float]:
    """One design's error rates in one case, from (groups, 3, 5). ``planned`` are the effects the
    study was planned for."""
    p = p_values(values)
    _, lower = tails(values)
    found = {f"error {h}": float((p[:, m] <= ALPHA).mean()) for m, h in enumerate(FAMILY)}
    found["lower tail H1a"] = float((lower[:, 0] <= ALPHA).mean())
    with_planned = p_values(values, planned)
    for null in NULLS:
        name = "+".join(FAMILY[m] for m in null)
        for label, other in (("planned", with_planned), ("large", np.zeros_like(p))):
            if len(null) == len(FAMILY) and label == "large":
                continue
            mixed = other.copy()
            mixed[:, null] = p[:, null]
            claimed = supported(mixed)[:, null].any(axis=1)
            rest = "" if len(null) == len(FAMILY) else f", others {label}"
            found[f"any false claim, null {name}{rest}"] = float(claimed.mean())
    return found


def coverages(values: np.ndarray) -> dict[str, float]:
    upper, lower = tails(values)
    inside = 2 * np.minimum(upper, lower) > ALPHA
    return {f"coverage {h}": float(inside[:, m].mean()) for m, h in enumerate(FAMILY)}


# ---------------------------------------------------------------- running


def code() -> str:
    return fingerprint("fish_research.ss1x.agreement")


def part_path(out: Path, design: int, start: int) -> Path:
    return out / BATCH / f"{design:02d}-{start:05d}.npz"


def run_chunk(design: int, start: int, count: int, out: Path, made_by: str) -> Path:
    """``count`` groups, saved whole or not at all, with the fingerprint of the code."""
    if made_by != code():
        raise RuntimeError("the code changed while the run was starting. Start it again")
    groups = [replicate(DESIGNS[design], root(BATCH), start + i) for i in range(count)]
    path = part_path(out, design, start)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp.npz")
    np.savez(
        temporary,
        code=np.array(code()),
        values=np.stack([g.values for g in groups]).astype(np.float32),
        registered=np.stack([g.registered for g in groups]),
        people=np.array([g.people for g in groups]),
    )
    temporary.rename(path)
    return path


def run(out: Path, workers: int | None = None, progress=None) -> int:
    """Run every missing part, a round of all designs at a time. Safe to stop and run again."""
    todo: list[tuple[int, int, int]] = []
    for start in range(0, GROUPS, CHUNK):
        for design in range(len(DESIGNS)):
            path = part_path(out, design, start)
            if not path.exists():
                todo.append((design, start, min(CHUNK, GROUPS - start)))
                continue
            with np.load(path) as data:
                if str(data["code"]) != code():
                    raise RuntimeError(f"{path.name} was made by other code: move the folder away")
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count()) as pool:
        futures = [pool.submit(run_chunk, d, s, n, out, code()) for d, s, n in todo]
        for done, future in enumerate(as_completed(futures), start=1):
            future.result()
            if progress is not None:
                progress(done, len(todo))
    return len(todo)


def load(out: Path, design: int) -> dict[str, np.ndarray]:
    found: list[dict[str, np.ndarray]] = []
    for start in range(0, GROUPS, CHUNK):
        with np.load(part_path(out, design, start)) as data:
            if str(data["code"]) != code():
                raise RuntimeError("these parts were made by other code")
            found.append({name: data[name] for name in ("values", "registered", "people")})
    return {name: np.concatenate([f[name] for f in found]) for name in found[0]}


# ---------------------------------------------------------------- judging


def found_at(values: np.ndarray, se: np.ndarray) -> list[float]:
    """For each hypothesis alone, the effect that is supported in 80% of groups, in the registered
    standard errors ``se``."""
    ends = []
    for m in range(len(FAMILY)):
        low, high = 0.0, 200.0
        for _ in range(30):
            middle = (low + high) / 2
            p = p_values(values, middle * se)[:, m]
            low, high = (middle, high) if (p <= ALPHA).mean() < 0.8 else (low, middle)
        ends.append(high)
    return ends


def report(out: Path, limit: float) -> dict[str, object]:
    """Whether the batch passes, and everything the specification says is reported."""
    worst: dict[str, dict[str, object]] = {}
    errors = np.zeros((len(DESIGNS), len(CASES)))
    covers = np.ones_like(errors)
    of_checks: dict[str, float] = {}
    missing = np.zeros((len(CASES), 3))
    chances, needed, people = [], [], []
    for d in range(len(DESIGNS)):
        data = load(out, d)
        values, se = data["values"].astype(np.float64), data["registered"].mean(axis=0)
        planned = se * np.array([POWER_AT[h] for h in FAMILY])
        for c in range(len(CASES)):
            rates = checks(values[:, c], planned)
            errors[d, c] = max(rates.values())
            covers[d, c] = min(coverages(values[:, c]).values())
            if c < len(JUDGED):
                for name, rate in rates.items():
                    of_checks[name] = max(of_checks.get(name, 0.0), rate)
            none = ~np.isfinite(values[:, c][..., [1, 3]])
            rates_missing = [*none.mean(axis=(0, 1)), none.all(axis=2).mean()]
            missing[c] = np.maximum(missing[c], rates_missing)
        claimed = supported(p_values(values[:, 0], planned))
        chances.append([*claimed.mean(axis=0), claimed.any(axis=1).mean(),
                        claimed.all(axis=1).mean()])  # fmt: skip
        needed.append(found_at(values[:, 0], se))
        people.append(np.median(data["people"], axis=0))
    for c, case in enumerate(CASES):
        worst[case.name] = {
            "worst error": float(errors[:, c].max()),
            "in design": DESIGNS[int(errors[:, c].argmax())],
            "lowest coverage": float(covers[:, c].min()),
            "most often no variance (leave-out, model, both)": missing[c].tolist(),
        }
    judged = slice(0, len(JUDGED))
    return {
        "code": code(),
        "limit": limit,
        "groups": GROUPS,
        "passes": bool(errors[:, judged].max() <= limit and covers[:, judged].min() >= COVERAGE),
        "worst error": float(errors[:, judged].max()),
        "lowest coverage": float(covers[:, judged].min()),
        "worst of each check": of_checks,
        "cases": worst,
        "confirmed without influence (H1a, H2a, H2c, any, all three)": np.mean(chances, 0).tolist(),
        "effect found in 80%, in registered standard errors": np.mean(needed, 0).tolist(),
        "people with scores, effective people": {
            str(design): values.tolist() for design, values in zip(DESIGNS, people, strict=True)
        },
    }
