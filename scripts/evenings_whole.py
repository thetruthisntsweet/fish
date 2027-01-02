"""Does the whole procedure keep its errors? (docs/shared-tables.md, 7; D191;
``fish_research.ss1x.whole``, which has the cases and the mark).

    caffeinate -dims uv run python scripts/evenings_whole.py \\
        --counts docs/evening-counts.json --out ~/FishSS1x

Run it after scripts/evenings_tolerated.py and scripts/evenings_interval.py: it reads the tolerated
shares and the interval's level from their results in OUT. Writes OUT/evenings-whole.json. Stop it
and run it again to go on. ``--time`` times a few studies and stops; it needs nothing, and prints no
result. Simulated scores only.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
from evenings_tolerated import LIMIT, MADE_UP, counter

from fish_research.ss1x import evening_interval as ei
from fish_research.ss1x import tolerated as to
from fish_research.ss1x import whole as wh
from fish_research.ss1x.limit import read_limit
from fish_research.ss1x.measuring import MEASURES
from fish_research.ss1x.nights import Calendar


def settled(out: Path, calendar: Calendar, at_one: np.ndarray) -> wh.Rule | str:
    """The rule from the two runs before, or why there is none."""
    first = json.loads((out / "evenings-tolerated.json").read_text(encoding="utf-8"))
    second = json.loads((out / "evenings-interval.json").read_text(encoding="utf-8"))
    if first["made by"] != to.stamp(calendar) or second["made by"] != ei.made_by(calendar, at_one):
        raise SystemExit("those results are of other code or other evenings: run them again")
    if not first["tolerated size"]:
        return "the tests stand no evening effect, so the condition cannot be met"
    if second["level"] is None:
        return "no interval was right often enough, so the condition cannot be met"
    shares = first["tolerated share"]
    gain, leakage, difference = (float(shares[m]) for m in MEASURES)
    return wh.Rule(calendar, (gain, leakage, difference), float(second["level"]))


def timed(workers: int) -> None:
    """With a made-up rule. The studies measured in every case are timed apart."""
    rule = wh.Rule(MADE_UP, (0.035, 0.045, 0.045), 0.975)
    at_one = np.array([0.14, 0.19, 0.19])
    each = {}
    for full, studies in ((False, 8), (True, 2)):
        began = time.perf_counter()
        for k in range(studies):
            wh.replicate(wh.CORNERS[k % len(wh.CORNERS)], 1, k, rule, at_one, full=full)
        each[full] = (time.perf_counter() - began) / studies
    seconds = len(wh.CORNERS) * (each[False] * (wh.GROUPS - wh.FULL) + each[True] * wh.FULL)
    print(f"{each[False]:.1f} s a study, {each[True]:.1f} s if all of it is measured: "
          f"about {seconds / workers / 3600:.1f} hours or more on {workers} cores")  # fmt: skip


def main() -> int:
    parser = argparse.ArgumentParser(description="Test the whole procedure, evening check and all.")
    parser.add_argument("--counts", type=Path, help="from fish_server.evenings --counts")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--time", action="store_true", help="time a few studies and stop")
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
    rule = settled(out, calendar, at_one)
    if isinstance(rule, str):
        print(f"{rule}: there is nothing to run")
        return 0
    wh.run(out, rule, at_one, args.workers, counter("whole procedure"))
    found = wh.report(out, rule, at_one, read_limit(LIMIT).limit)
    path = out / "evenings-whole.json"
    path.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    for name in ("passes", "limit", "worst error"):
        print(f"{name}: {found[name]}")
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
