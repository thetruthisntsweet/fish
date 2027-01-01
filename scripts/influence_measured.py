"""Does the measurement of influence between players work? (docs/shared-tables.md, 7;
``fish_research.ss1x.measuring``, which has the rule.)

    caffeinate -dims uv run python scripts/influence_measured.py --out ~/FishSS1x

Writes OUT/influence-measured.json. Stop it and run it again to go on. ``--time`` times a few groups
and stops; ``--report`` only sums up. Simulated data only.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

from fish_research.ss1x.measuring import (
    BATCH,
    CHUNK,
    GROUPS,
    PARTS,
    SETTINGS,
    replicate,
    report,
    run,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Test the measurement of influence.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--time", action="store_true", help="time a few groups and stop")
    parser.add_argument("--report", action="store_true", help="only sum up what is on disk")
    args = parser.parse_args()
    out: Path = args.out.expanduser()
    # One thread for each worker's matrices: the workers already fill the machine.
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ.setdefault(name, "1")
    if args.time:
        hours = 0.0
        for part, fits in PARTS.items():
            began = time.perf_counter()
            for setting in (2, 7):
                replicate(SETTINGS[setting], 1, setting, fits)  # a root that no batch uses
            each = (time.perf_counter() - began) / 2
            hours += each * len(SETTINGS) * GROUPS[part] / args.workers / 3600
            print(f"{part}: {each:.0f} s a group")
        print(f"on {args.workers} cores: about {hours:.1f} hours or more")
        return 0
    if not args.report:
        began = time.monotonic()

        def progress(done: int, total: int) -> None:
            print(f"\r{done}/{total} parts, {(time.monotonic() - began) / 3600:.2f} h ",
                  end="", flush=True)  # fmt: skip

        print(f"pairs first, in parts of {CHUNK['pairs']}, then the rest in parts of "
              f"{CHUNK['four']}, which go faster")  # fmt: skip
        print(f"\nran {run(out, args.workers, progress)} parts")
    found = report(out)
    path = out / f"{BATCH}.json"
    path.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in found.items() if not k.startswith("passed")}, indent=1))
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
