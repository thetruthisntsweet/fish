"""Time the SS1 extension on this machine and project one batch's run time (D143: the
benchmark comes first). Times a few replications of an expected setting and of an equivalence
setting (which runs the bootstrap), then projects the whole grid at 4,000 replications over
every core.

    uv run python scripts/ss1x_benchmark.py
"""

import os
import sys
import time
from pathlib import Path

from fish_research.ss1x.grid import REPLICATIONS, grid, read_calibration
from fish_research.ss1x.run import replicate

CALIBRATION = Path(__file__).resolve().parents[1] / "docs" / "ss1x-calibration.json"
SAMPLE = 20


def main() -> int:
    settings = list(grid(read_calibration(CALIBRATION)))
    pick = {
        "expected": next(
            i for i, s in enumerate(settings) if s.name == "shape 1.5, rho 0.2: complete null"
        ),
        "equivalence": next(
            i for i, s in enumerate(settings) if s.name == "shape 1.5, rho 0.2: theta +1 delta"
        ),
    }
    seconds: dict[str, float] = {}
    for kind, index in pick.items():
        began = time.perf_counter()
        for k in range(SAMPLE):
            replicate(settings[index], index, "selection", 10_000 + k)
        seconds[kind] = (time.perf_counter() - began) / SAMPLE
        print(f"{kind}: {seconds[kind] * 1000:.0f} ms a replication")
    counts = {
        kind: sum(s.kind == kind for s in settings)
        for kind in ("expected", "all-alternative", "equivalence", "stress")
    }
    plain = (counts["expected"] + counts["all-alternative"] + counts["stress"]) * seconds[
        "expected"
    ]
    total = (plain + counts["equivalence"] * seconds["equivalence"]) * REPLICATIONS
    cores = os.cpu_count() or 1
    print(f"settings: {counts}")
    hours = total / 3600
    print(f"one batch: {hours:.1f} core-hours, about {hours / cores:.1f} h on {cores} cores")
    return 0


if __name__ == "__main__":
    sys.exit(main())
