"""Run and sum up the shared-tables grid (SS1 Shared Tables Plan, subtask 2; docs/shared-tables.md):
what players who affect each other's scores do to the registered tests.

    uv run python scripts/shared_tables.py --out ~/FishSS1x --time     (how long it will take)
    caffeinate -dims uv run python scripts/shared_tables.py --out ~/FishSS1x
    uv run python scripts/shared_tables.py --out ~/FishSS1x --report   (only sum up what is there)

Stop it any time and run it again to go on. Simulated data only. Every run ends by writing
OUT/shared-tables.json, one line of figures for each setting.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

from fish_research.ss1x.grid import root
from fish_research.ss1x.tables import (
    BATCH,
    CHUNK,
    REPLICATIONS,
    cases,
    load,
    replicate,
    run,
    summary,
    worst,
)


def report(out: Path) -> None:
    chosen = cases()
    found = {c.name: summary(load(out, i)) for i, c in enumerate(chosen) if len(load(out, i))}
    path = out / "shared-tables.json"
    path.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    fewest = min(f["replications"] for f in found.values())
    print(f"{len(found)} of {len(chosen)} settings, at least {fewest:.0f} replications: {path}")
    print("Worst error rate / lowest coverage over shapes and rho:")
    print("players  kind       none        0.1         0.25        0.5         1")
    for players in sorted({c.players for c in chosen}):
        for kind in dict.fromkeys(c.kind for c in chosen):
            cells: list[str] = []
            for coefficient in (0.0, 0.1, 0.25, 0.5, 1.0):
                pairs = [
                    worst(found[c.name]) for c in chosen
                    if c.players == players and c.coefficient == coefficient
                    and (c.kind == kind or not coefficient) and c.name in found
                ]  # fmt: skip
                cells.append(f"{max(p[0] for p in pairs):.3f}/{min(p[1] for p in pairs):.3f}"
                             if pairs else "-")  # fmt: skip
            print(f"{players:>7}  {kind:<10}" + " ".join(f"{c:<11}" for c in cells))


def main() -> int:
    parser = argparse.ArgumentParser(description="The shared-tables grid.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--replications", type=int, default=REPLICATIONS)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--time", action="store_true", help="time 40 groups and stop")
    parser.add_argument("--report", action="store_true", help="only sum up what is on disk")
    args = parser.parse_args()
    out: Path = args.out.expanduser()
    chosen = cases()
    if args.time:
        began = time.perf_counter()
        for k in range(40):
            replicate(chosen[k * 18].settings, root(BATCH), 1_000_000 + k)  # used by no batch
        each = (time.perf_counter() - began) / 40
        hours = each * len(chosen) * args.replications / args.workers / 3600
        groups = f"{len(chosen)} settings x {args.replications} groups on {args.workers} cores"
        print(f"{1000 * each:.0f} ms a group; {groups}: about {hours:.1f} hours or more")
        return 0
    if not args.report:
        began = time.monotonic()

        def progress(done: int, total: int) -> None:
            elapsed = time.monotonic() - began
            left = elapsed / done * (total - done)
            print(f"\r{done}/{total} chunks of {CHUNK}, {elapsed / 3600:.2f} h, "
                  f"~{left / 3600:.2f} h left ", end="", flush=True)  # fmt: skip

        ran = run(chosen, args.replications, out, args.workers, progress)
        print(f"\nran {ran} chunks")
    report(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
