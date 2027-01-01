"""Choose between ways of getting the main tests' standard error (SS1 Shared Tables Plan, subtasks
3 and 4; docs/shared-tables.md). One batch at a time, in this order:

    uv run python scripts/shared_tables_ways.py limit --out ~/FishSS1x --time   (how long)
    caffeinate -dims uv run python scripts/shared_tables_ways.py limit --out ~/FishSS1x
    ... try, selection, validation: the same
    ... pairs: the same, later, for how much of lasting pairs the chosen way may meet (D187)

``limit`` runs the registered way alone and writes OUT/shared-tables-limit.json. The other three run
the other ways too, and refuse to start until that limit is committed as
docs/shared-tables-limit.json. Stop any batch and run it again to go on; ``--report`` only sums up
what is there. Every part carries a fingerprint of the code that made it, and a batch with parts
from other code neither goes on nor is summed up. ``--check`` makes the first group of each such
part again: if nothing differs the part is taken over, and if anything does it is named and left
alone. Simulated data only.
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import cast

import numpy as np

from fish_research.confirmatory.family import ALPHA, FAMILY
from fish_research.confirmatory.shared import WAYS, Way
from fish_research.ss1x.grid import root
from fish_research.ss1x.limit import read_limit, write_limit
from fish_research.ss1x.ways import (
    BATCHES,
    CHUNK,
    DESIGNS,
    POWER_AT,
    MixedCodeError,
    as_json,
    cases_of,
    choose,
    code,
    derive_limit,
    judge,
    load,
    parts,
    recheck_all,
    replicate,
    run,
    shifted_p,
)

REPO = Path(__file__).resolve().parent.parent
LIMIT = "docs/shared-tables-limit.json"


def committed_limit() -> float:
    """The limit, if the file here is the one in the last commit."""
    shown = subprocess.run(["git", "show", f"HEAD:{LIMIT}"], cwd=REPO, capture_output=True)
    path = REPO / LIMIT
    if shown.returncode or not path.exists() or shown.stdout != path.read_bytes():
        raise SystemExit(f"{LIMIT} has to be committed before any other way is run")
    return read_limit(path).limit


def ways_of(batch: str, out: Path) -> tuple[Way, ...]:
    if batch == "limit":
        return ("registered",)
    if batch == "pairs":
        return ("registered", "model")  # D185's way, and what power is set by
    if batch != "validation":
        return WAYS
    path = out / "shared-tables-selection.json"
    if not path.exists():
        raise SystemExit("the validation batch needs the selection batch's result")
    chosen = cast(Way, json.loads(path.read_text(encoding="utf-8"))["put forward"])
    return ("registered",) if chosen == "registered" else ("registered", chosen)


def report(batch: str, out: Path) -> None:
    name = f"tables-{batch}"
    found = [load(out, name, i) for i in range(len(DESIGNS))]
    groups = {len(f.p) for f in found}
    if groups != {BATCHES[name]}:
        raise SystemExit(f"not finished: designs with {sorted(groups)} of {BATCHES[name]} groups")
    path = out / f"shared-tables-{batch}.json"
    if batch == "limit":
        limit = derive_limit(out)
        write_limit(limit, path)
        print(f"limit {limit.limit:.4f} from {limit.checks} checks: {path}")
        return
    limit = committed_limit()
    judged = judge(found, limit, cases_of(name))
    chosen = choose(judged) if batch == "selection" else None
    path.write_text(as_json(judged, limit, BATCHES[name], chosen), encoding="utf-8")
    print(f"limit {limit:.4f}; worst error rate / lowest coverage by coefficient: {path}")
    for j in judged:
        cells = " ".join(f"{e:.3f}/{j.lowest_coverage[c]:.3f}" for c, e in j.worst_error.items())
        upto = "never" if j.passes_up_to is None else f"to {j.passes_up_to:g}"
        print(f"{j.way:<11}{cells}  passes {upto:<8} power {j.power:.3f}")
    if chosen:
        print(f"put forward: {chosen}")


def each_hypothesis(batch: str, out: Path) -> None:
    """What the effects that power is worked out at lead to without influence, by way: how often
    each hypothesis is supported after Holm's correction, any, and all three. The tests are as they
    are, not first set to reject exactly 5% (rule, point 4), so this is what a study would see."""
    found = [load(out, f"tables-{batch}", i) for i in range(len(DESIGNS))]
    print("supported after Holm, no influence: " + " ".join(f"{h:>6}" for h in FAMILY),
          "   any  all three")  # fmt: skip
    for w, way in enumerate(found[0].ways):
        rows = []
        for data in found:
            registered = data.base[:, data.ways.index("registered"), :, 1].mean(axis=0)
            theta = registered * np.array([POWER_AT[h] for h in FAMILY])
            p = shifted_p(data.base[:, w], theta)
            steps = np.sort(p, axis=1) * np.arange(len(FAMILY), 0, -1) <= ALPHA
            passed = np.cumprod(steps, axis=1).sum(axis=1)
            supported = p.argsort(axis=1).argsort(axis=1) < passed[:, None]
            rows.append([*supported.mean(axis=0), (passed > 0).mean(), (passed == 3).mean()])
        print(f"{way:<35}", " ".join(f"{x:6.3f}" for x in np.mean(rows, axis=0)))


def main() -> int:
    parser = argparse.ArgumentParser(description="Ways of getting the standard error.")
    parser.add_argument("batch", choices=[b.removeprefix("tables-") for b in BATCHES])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--time", action="store_true", help="time a few groups and stop")
    parser.add_argument("--report", action="store_true", help="only sum up what is on disk")
    parser.add_argument("--check", action="store_true", help="check parts from other code")
    parser.add_argument("--each", action="store_true", help="what is confirmed, by hypothesis")
    args = parser.parse_args()
    out: Path = args.out.expanduser()
    batch: str = args.batch
    name = f"tables-{batch}"
    print(f"code {code()}")
    if batch != "limit":
        committed_limit()
    ways = ways_of(batch, out)
    if args.time:
        began = time.perf_counter()
        for i in range(0, len(DESIGNS), 2):
            replicate(
                DESIGNS[i], root(name), 1_000_000 + i, ways, cases_of(name)
            )  # used by no batch
        each = 2 * (time.perf_counter() - began) / len(DESIGNS)
        hours = each * len(DESIGNS) * BATCHES[name] / args.workers / 3600
        print(f"{each:.2f} s a group; {len(DESIGNS)} designs x {BATCHES[name]} groups on "
              f"{args.workers} cores: about {hours:.1f} hours or more")  # fmt: skip
        return 0
    # One thread for each worker's matrices: the workers already fill the machine.
    for name_ in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ.setdefault(name_, "1")
    if args.check:
        differ = recheck_all(
            name, out, args.workers, lambda i, n: print(f"\r{i}/{n} parts ", end="", flush=True)
        )
        print(f"\n{len(differ)} of {len(parts(out, name))} parts differ from what this code makes")
        for path in differ:
            print(f"  {path}")
        return 1 if differ else 0
    if args.each:
        each_hypothesis(batch, out)
        return 0
    if not args.report:
        began = time.monotonic()

        def progress(done: int, total: int) -> None:
            elapsed = time.monotonic() - began
            left = elapsed / done * (total - done)
            print(f"\r{done}/{total} chunks of {CHUNK}, {elapsed / 3600:.2f} h, "
                  f"~{left / 3600:.2f} h left ", end="", flush=True)  # fmt: skip

        print(f"\nran {run(name, ways, out, args.workers, progress)} chunks")
    report(batch, out)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except MixedCodeError as error:
        sys.exit(f"\nSTOP: {error}")
