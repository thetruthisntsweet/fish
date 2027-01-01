"""The batch for confirming only if both repairs agree (docs/shared-tables.md, 7; D189;
``fish_research.ss1x.agreement``, which has the cases and the pass mark).

    caffeinate -dims uv run python scripts/shared_tables_agreed.py --out ~/FishSS1x

Writes OUT/shared-tables-agreed.json. Stop it and run it again to go on. ``--time`` times a few
groups and stops; ``--report`` only sums up. Simulated data only.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

from fish_research.ss1x.agreement import BATCH, CHUNK, GROUPS, replicate, report, run
from fish_research.ss1x.limit import read_limit
from fish_research.ss1x.ways import DESIGNS

LIMIT = Path(__file__).resolve().parent.parent / "docs" / "shared-tables-limit.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="Test confirming only if both repairs agree.")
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
        began = time.perf_counter()
        for i in range(0, len(DESIGNS), 4):
            replicate(DESIGNS[i], 1, i)  # a root that no batch uses
        each = (time.perf_counter() - began) * 4 / len(DESIGNS)
        hours = each * len(DESIGNS) * GROUPS / args.workers / 3600
        print(f"{each:.2f} s a group: about {hours:.1f} hours or more on {args.workers} cores")
        return 0
    if not args.report:
        began = time.monotonic()

        def progress(done: int, total: int) -> None:
            elapsed = time.monotonic() - began
            print(f"\r{done}/{total} parts of {CHUNK}, {elapsed / 3600:.2f} h, "
                  f"~{elapsed / done * (total - done) / 3600:.2f} h left ",
                  end="", flush=True)  # fmt: skip

        print(f"\nran {run(out, args.workers, progress)} parts")
    found = report(out, read_limit(LIMIT).limit)
    path = out / f"shared-{BATCH}.json"
    path.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    for name in ("passes", "limit", "worst error", "lowest coverage"):
        print(f"{name}: {found[name]}")
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
