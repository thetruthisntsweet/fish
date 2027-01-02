"""How strong an evening's effect the main tests stand, with the held-out group's own evenings
(docs/shared-tables.md, 7; D191; ``fish_research.ss1x.tolerated``, which has the rule).

    caffeinate -dims uv run python scripts/evenings_tolerated.py \\
        --counts docs/evening-counts.json --out ~/FishSS1x

It runs the sizes, then the finer round if there is one, then turns the size into shares, and writes
OUT/evenings-tolerated.json. Stop it and run it again to go on. ``--time`` times a few groups and
stops; it needs no counts, and prints no result. Simulated scores only.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

from fish_research.ss1x import tolerated as to
from fish_research.ss1x.limit import read_limit
from fish_research.ss1x.nights import Calendar
from fish_research.ss1x.ways import DESIGNS

LIMIT = Path(__file__).resolve().parent.parent / "docs" / "shared-tables-limit.json"
MADE_UP = Calendar((11,) * 13 + (7,), (36,) * 13 + (32,), 10)


def counter(what: str) -> to.Progress:
    began = time.monotonic()

    def progress(done: int, total: int) -> None:
        elapsed = time.monotonic() - began
        print(f"\r{what}: {done}/{total}, {elapsed / 3600:.2f} h, "
              f"~{elapsed / done * (total - done) / 3600:.2f} h left ",
              end="\n" if done == total else "", flush=True)  # fmt: skip

    return progress


def timed(workers: int) -> None:
    began = time.perf_counter()
    for i in range(0, len(DESIGNS), 4):
        to.replicate(DESIGNS[i], 1, i, MADE_UP, to.SIZES)  # a root that no batch uses
    each = (time.perf_counter() - began) * 4 / len(DESIGNS)
    began = time.perf_counter()
    to.odds_group(0, 10**6)
    odds = (time.perf_counter() - began) * len(to.CELLS) * to.ODDS_GROUPS
    first = each * len(DESIGNS) * to.GROUPS
    second = first * to.BETWEEN / len(to.SIZES)
    for name, seconds in (("sizes", first), ("finer round", second), ("shares", odds)):
        print(f"{name}: about {seconds / workers / 3600:.1f} hours or more on {workers} cores")


def main() -> int:
    parser = argparse.ArgumentParser(description="Find the evening effect the main tests stand.")
    parser.add_argument("--counts", type=Path, help="from fish_server.evenings --counts")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--time", action="store_true", help="time a few groups and stop")
    args = parser.parse_args()
    # One thread for each worker's matrices: the workers already fill the machine.
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ.setdefault(name, "1")
    if args.time:
        timed(args.workers)
        return 0
    if args.counts is None or args.out is None:
        parser.error("--counts and --out are needed")
    calendar, out = to.read_calendar(args.counts), args.out.expanduser()
    limit = read_limit(LIMIT).limit
    to.run(to.BATCH, out, calendar, to.SIZES, args.workers, counter("sizes"))
    judged = to.load_and_judge(to.BATCH, out, calendar, to.SIZES, limit)
    sizes = to.finer(judged)
    if sizes:
        print(f"finer round: {', '.join(f'{s:g}' for s in sizes)}")
        to.run(to.FINER, out, calendar, sizes, args.workers, counter("finer round"))
        judged += to.load_and_judge(to.FINER, out, calendar, sizes, limit)
    at_one, error = to.saved_odds(out, args.workers, counter("shares"))
    found = to.report(calendar, limit, judged, at_one, error)
    path = out / "evenings-tolerated.json"
    path.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    for name in ("tolerated size", "tolerated share", "the condition asks for at most"):
        print(f"{name}: {found[name]}")
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
