"""Is the interval for the evening's share right? (docs/shared-tables.md, 7; D191;
``fish_research.ss1x.evening_interval``, which has the settings and the rule).

    caffeinate -dims uv run python scripts/evenings_interval.py \\
        --counts docs/evening-counts.json --out ~/FishSS1x

Run it after scripts/evenings_tolerated.py, whose shares it uses, or it works them out first. Writes
OUT/evenings-interval.json. Stop it and run it again to go on. ``--time`` times a few groups and
stops; it needs no counts, and prints no result. Simulated scores only.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
from evenings_tolerated import MADE_UP, counter

from fish_research.ss1x import evening_interval as ei
from fish_research.ss1x import tolerated as to


def timed(workers: int) -> None:
    began = time.perf_counter()
    some = ei.SETTINGS[::12]
    for k, setting in enumerate(some):
        ei.replicate(setting, 1, k, MADE_UP.others, np.array([0.14, 0.19, 0.19]))
    each = (time.perf_counter() - began) / len(some)
    hours = each * len(ei.SETTINGS) * ei.GROUPS / workers / 3600
    print(f"{each:.1f} s a group: about {hours:.1f} hours or more on {workers} cores")


def main() -> int:
    parser = argparse.ArgumentParser(description="Test the interval for the evening's share.")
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
    at_one, _ = to.saved_odds(out, args.workers, counter("shares"))
    ei.run(out, calendar, at_one, args.workers, counter("interval"))
    found = ei.report(ei.load(out, calendar, at_one), calendar, at_one)
    path = out / "evenings-interval.json"
    path.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    print(f"level kept: {found['level']}")
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
