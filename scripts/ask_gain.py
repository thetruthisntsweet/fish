"""Does the hand help to predict a whole ask, whatever order it is put together in? Known players,
some who ignore their hand and some who use it, under D160's hand-blind model and a wider one
(Choice Gain Review Plan, subtask 1; ``fish_research.asking``).

    caffeinate -dims uv run python scripts/ask_gain.py --out ~/FishAsks

Plays ``TEST + max(TRAIN)`` games of six B1s, samples each player's asks at their positions, fits
on the first games and compares on the last. Writes OUT/ask-gain.json, with 95% intervals over games
and the one-sided ends that D160's checks use. Stop it and run it again to go on. ``--time`` times
it on a few games and stops. Bot games only.
"""

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import fields
from functools import cache
from pathlib import Path

import numpy as np

from fish_research import asking
from fish_research.codeprint import fingerprint

FIRST_SEED = 2_700_000
TRAIN = (90, 200)
TEST = 150
RESAMPLES = 10_000
type Job = tuple[int, asking.Model, int]


@cache
def positions(folder: Path) -> asking.Positions:
    """Every position, read from disk as it is needed, so that the workers share it."""
    names = [f.name for f in fields(asking.Positions)]
    return asking.Positions(**{n: np.load(folder / f"{n}.npy", mmap_mode="r") for n in names})


def summary(values: np.ndarray, game: np.ndarray) -> dict[str, float | list[float]]:
    """The mean over asks, its 95% interval and the two one-sided 95% ends, over games."""
    number = int(game.max()) + 1
    totals, asks = np.bincount(game, values, number), np.bincount(game, minlength=number)
    picks = np.random.default_rng(20270102).integers(0, number, size=(RESAMPLES, number))
    drawn = totals[picks].sum(axis=1) / asks[picks].sum(axis=1)
    low, lower, upper, high = (float(x) for x in np.quantile(drawn, [0.025, 0.05, 0.95, 0.975]))
    return {"mean": float(values.mean()), "interval": [low, high], "lower": lower, "upper": upper}


def part(out: Path, job: Job) -> Path:
    player, model, train = job
    return out / f"ask-gain-{code()}" / f"{player:02d}-{model}-{train}.json"


def code() -> str:
    return fingerprint("fish_research.asking").split()[0][:12]


def run(out: Path, played: Path, job: Job, test: int) -> Path:
    player, model, train = job
    every = positions(played)
    count = int(every.game[-1]) + 1
    before, after = every.games(0, train), every.games(count - test, count)
    found = asking.compare(before, after, asking.PLAYERS[player], model, seed=player)
    path = part(out, job)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps({
            "player": asking.PLAYERS[player].name,
            "uses the hand": asking.PLAYERS[player].uses_hand,
            "model": model,
            "games fitted on": train,
            "asks fitted on": len(before.game),
            "gain": summary(found.gain, after.game),
            "most": summary(found.most, after.game),
        })
    )  # fmt: skip
    temporary.rename(path)
    return path


def play(folder: Path, count: int, pool: ProcessPoolExecutor) -> None:
    if folder.exists():
        return
    made = asking.Positions.of(
        list(pool.map(asking.positions, range(FIRST_SEED, FIRST_SEED + count)))
    )
    temporary = folder.with_suffix(".tmp")
    temporary.mkdir(parents=True, exist_ok=True)
    for one in fields(made):
        np.save(temporary / f"{one.name}.npy", getattr(made, one.name))
    temporary.rename(folder)


def table(rows: list[dict[str, object]], train: int) -> None:
    print(f"\n{train} games fitted on: choice gain, and the most it could be, bits an ask")
    for name in dict.fromkeys(str(row["player"]) for row in rows):
        mine = {
            r["model"]: r for r in rows if r["player"] == name and r["games fitted on"] == train
        }
        cells = []
        for model in asking.MODELS:
            gain, most = mine[model]["gain"], mine[model]["most"]
            assert isinstance(gain, dict)
            assert isinstance(most, dict)
            ends = f"({gain['lower']:+.4f} to {gain['upper']:+.4f})"
            cells.append(f"{model} {gain['mean']:+.4f} {ends} most {most['mean']:.4f}")
        print(f"  {name[:56]:<56} | " + " | ".join(cells))


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure the choice gain of whole asks.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--time", action="store_true", help="time a few games and stop")
    args = parser.parse_args()
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ.setdefault(name, "1")
    out: Path = args.out.expanduser()
    count, test = max(TRAIN) + TEST, TEST
    if args.time:
        count, test = 12, 4
    played = out / f"ask-positions-{code()}-{count}"
    with ProcessPoolExecutor(args.workers) as pool:
        play(played, count, pool)
        if args.time:
            began = time.perf_counter()
            some = range(0, len(asking.PLAYERS), 12)
            for player in some:
                for model in asking.MODELS:
                    run(out / "timing", played, (player, model, 8), test)
            each = (time.perf_counter() - began) / len(some) * len(asking.PLAYERS)
            hours = each * sum(TRAIN) / 8 / args.workers / 3600
            print(f"about {hours:.1f} hours or more on {args.workers} cores")
            return 0
        # The longest first.
        jobs: list[Job] = [
            (player, model, train)
            for train in reversed(TRAIN)
            for model in reversed(asking.MODELS)
            for player in range(len(asking.PLAYERS))
        ]
        todo = [job for job in jobs if not part(out, job).exists()]
        began = time.monotonic()
        futures = [pool.submit(run, out, played, job, test) for job in todo]
        for done, future in enumerate(as_completed(futures), start=1):
            future.result()
            print(f"\r{done}/{len(todo)}, {(time.monotonic() - began) / 60:.0f} min ",
                  end="\n" if done == len(todo) else "", flush=True)  # fmt: skip
    rows = [json.loads(part(out, job).read_text()) for job in sorted(jobs)]
    found = {"code": fingerprint("fish_research.asking"), "first seed": FIRST_SEED,
             "games compared on": TEST, "rows": rows}  # fmt: skip
    path = out / "ask-gain.json"
    path.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    for train in TRAIN:
        table(rows, train)
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
