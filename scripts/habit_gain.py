"""Does a habit of one's own look like use of the hand? Six players with lasting favourites play
whole games (Choice Gain Review Plan, subtask 2; ``fish_research.habits``).

    caffeinate -dims uv run python scripts/habit_gain.py --out ~/FishHabits

For each kind of table it plays ``TRAIN + TEST`` games, fits on the first and compares on the last:
the choice gain, and for players who ignore their hand the most that any model that sees it could
gain. On the last games it also works out the part that no hand-blind model could remove. Writes
OUT/habit-gain.json, with 95% intervals over games, the one-sided ends that D160's checks use, and
each figure by how many asks the player had made before. Stop it and run it again to go on.
``--time`` times it on a few games and stops. Bot games only.
"""

import argparse
import json
import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import fields
from itertools import batched
from pathlib import Path

import numpy as np

from fish_research import asking, habits
from fish_research.codeprint import fingerprint

FIRST_SEED = 2_800_000
TRAIN, TEST = 120, 100
EVERY, DEALS = 10, 200
"""One ask in how many the unavoidable part is worked out at, and from how many deals."""
TOGETHER = 3
"""Kinds of table whose games are on disk at once: some 700 MB each."""
RESAMPLES = 10_000
STAGES = (0, 3, 8, 15, 30)
"""The fewest earlier asks of the player in each stage of a game."""
MODELS: tuple[tuple[str, asking.Model, bool], ...] = (
    ("narrow", "narrow", False),
    ("wide", "wide", False),
    ("wide, with a record of the player's asks", "wide", True),
)
type Job = tuple[int, int]
"""A kind of table, and which of ``MODELS``, or -1 for the unavoidable part."""
type Size = tuple[int, int]
"""Games fitted on and compared on."""


def code() -> str:
    return fingerprint("fish_research.habits")


def first_seed(crowd: int) -> int:
    return FIRST_SEED + 1_000 * crowd


def save(folder: Path, crowd: int, number: int) -> None:
    """Play one game and keep it as a file for each array."""
    game = habits.play(habits.CROWDS[crowd], first_seed(crowd) + number)
    made = folder / f"{number}.tmp.npz"
    arrays = {f"at.{f.name}": getattr(game.at, f.name) for f in fields(asking.Positions)}
    arrays |= {f"record.{f.name}": getattr(game.record, f.name) for f in fields(habits.Record)}
    np.savez(made, made=game.made, **arrays)
    made.rename(folder / f"{number}.npz")


def read(folder: Path, number: int) -> habits.Played:
    with np.load(folder / f"{number}.npz") as kept:
        return habits.Played(
            asking.Positions(**{f.name: kept[f"at.{f.name}"] for f in fields(asking.Positions)}),
            kept["made"],
            habits.Record(**{f.name: kept[f"record.{f.name}"] for f in fields(habits.Record)}),
        )


def summary(values: np.ndarray, game: np.ndarray, number: np.ndarray) -> dict[str, object]:
    """The mean over asks, its 95% interval and the two one-sided 95% ends, over games, and the
    mean in each stage."""
    count = int(game.max()) + 1
    totals, sizes = np.bincount(game, values, count), np.bincount(game, minlength=count)
    picks = np.random.default_rng(0).integers(count, size=(RESAMPLES, count))
    drawn = totals[picks].sum(axis=1) / sizes[picks].sum(axis=1)
    low, lower, upper, high = (float(x) for x in np.quantile(drawn, [0.025, 0.05, 0.95, 0.975]))
    stage = np.searchsorted(STAGES, number, side="right") - 1
    by_stage = [
        float(values[stage == k].mean()) if (stage == k).any() else None for k in range(len(STAGES))
    ]
    return {"mean": float(values.mean()), "interval": [low, high], "lower": lower, "upper": upper,
            "by earlier asks": by_stage}  # fmt: skip


def part(out: Path, job: Job) -> Path:
    return out / f"habit-gain-{code()}" / f"{job[0]:02d}-{job[1]}.json"


def write(path: Path, found: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(found))
    temporary.rename(path)


def played(folder: Path, first: int, last: int) -> habits.Played:
    return habits.Played.of([read(folder, n) for n in range(first, last)])


def run(out: Path, folder: Path, job: Job, size: Size) -> None:
    crowd, model = habits.CROWDS[job[0]], MODELS[job[1]]
    train, test = size
    fitted, compared = played(folder, 0, train), played(folder, train, train + test)
    found = habits.compare(crowd, fitted, compared, model[1], record=model[2])
    game, number = compared.at.game, compared.record.number
    write(part(out, job), {
        "model": model[0],
        "asks fitted on": len(fitted.made),
        "asks compared on": len(compared.made),
        "gain": summary(found.gain, game, number),
        "most": None if found.most is None else summary(found.most, game, number),
    })  # fmt: skip


def unavoidable(crowd: int, number: int) -> list[habits.Unavoidable]:
    return habits.unavoidable(
        habits.CROWDS[crowd], first_seed(crowd) + number, every=EVERY, deals=DEALS
    )


def one_batch(out: Path, pool: ProcessPoolExecutor, crowds: tuple[int, ...], size: Size) -> None:
    """Everything about a few kinds of table. Their games are deleted once it is done."""
    train, test = size
    todo = {
        job for c in crowds for job in ((c, m) for m in range(-1, len(MODELS)))
        if not part(out, job).exists() and not (job[1] < 0 and habits.CROWDS[c].uses_hand)
    }  # fmt: skip
    folders = {c: out / f"habit-games-{code()}-{train}-{test}" / str(c) for c, m in todo if m >= 0}
    for folder in folders.values():
        folder.mkdir(parents=True, exist_ok=True)
    saves = [
        pool.submit(save, folder, c, n)
        for c, folder in folders.items()
        for n in range(train + test)
        if not (folder / f"{n}.npz").exists()
    ]
    apart = {
        pool.submit(unavoidable, c, n): (c, n - train)
        for c, m in sorted(todo)
        if m < 0
        for n in range(train, train + test)
    }
    for future in as_completed(saves):
        future.result()
    fits = [pool.submit(run, out, folders[c], (c, m), size) for c, m in sorted(todo) if m >= 0]
    found: dict[int, list[tuple[int, habits.Unavoidable]]] = {c: [] for c in crowds}
    for future in as_completed(apart):
        c, game = apart[future]
        found[c] += [(game, one) for one in future.result()]
    for c, every in found.items():
        if every:
            every.sort(key=lambda pair: pair[0])
            game, number = (np.array(x) for x in zip(*((g, u.number) for g, u in every),
                                                     strict=True))  # fmt: skip
            write(part(out, (c, -1)), {
                "asks": len(every),
                "apart": summary(np.array([u.apart for _, u in every]), game, number),
                "from half the deals": float(np.mean([u.half for _, u in every])),
            })  # fmt: skip
    for future in as_completed(fits):
        future.result()
    for folder in folders.values():
        shutil.rmtree(folder)


def line(name: str, found: dict[str, object]) -> str:
    stages = found["by earlier asks"]
    assert isinstance(stages, list)
    each = " ".join("   -   " if x is None else f"{x:+.4f}" for x in stages)
    return (
        f"    {name:<24} {found['mean']:+.4f} ({found['lower']:+.4f} to {found['upper']:+.4f})"
        f"   by earlier asks {each}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure the choice gain of lasting habits.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--time", action="store_true", help="time a few games and stop")
    args = parser.parse_args()
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ.setdefault(name, "1")
    out: Path = args.out.expanduser()
    every = tuple(range(len(habits.CROWDS)))
    began = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        if args.time:
            some, size = (1, 12, 20), (12, 10)
            shutil.rmtree(out / "timing", ignore_errors=True)
            one_batch(out / "timing", pool, some, size)
            each = (time.monotonic() - began) / len(some)
            print(f"about {each * 10 * len(every) / 3600:.1f} hours or more")
            return 0
        for batch in batched(every, TOGETHER, strict=False):
            one_batch(out, pool, batch, (TRAIN, TEST))
            print(f"{batch[-1] + 1}/{len(every)} kinds of table, "
                  f"{(time.monotonic() - began) / 60:.0f} min", flush=True)  # fmt: skip
    tables = []
    for c, crowd in enumerate(habits.CROWDS):
        least = None if crowd.uses_hand else json.loads(part(out, (c, -1)).read_text())
        fits = [json.loads(part(out, (c, m)).read_text()) for m in range(len(MODELS))]
        tables.append({
            "players": crowd.name, "uses the hand": crowd.uses_hand,
            "models": fits, "unavoidable": least,
        })  # fmt: skip
        print(f"\n{crowd.name}")
        for fit in fits:
            print(line(f"{fit['model'][:17]}: gain", fit["gain"]))
            if fit["most"]:
                print(line("  the most", fit["most"]))
        if least:
            print(line("unavoidable", least["apart"]))
    found = {"code": code(), "first seed": FIRST_SEED, "games fitted on": TRAIN,
             "games compared on": TEST, "deals": DEALS, "stages start at": STAGES,
             "tables": tables}  # fmt: skip
    path = out / "habit-gain.json"
    path.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
