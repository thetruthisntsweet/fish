"""Derive D148's error-rate limit for the pooled batches from the exploratory batch
(docs/ss1x.md §7; fish_research.ss1x.limit) and write docs/ss1x-limit.json. Run once, before
selection batch 2, on the exploratory batch's raw results:

    uv run python scripts/ss1x_limit.py --out ~/FishSS1x --source "explore, commit aa2f654"
"""

import argparse
import sys
from pathlib import Path

from fish_research.ss1x.grid import grid, read_calibration
from fish_research.ss1x.limit import calibrate, null_indicators, write_limit

DOCS = Path(__file__).resolve().parents[1] / "docs"


def main() -> int:
    parser = argparse.ArgumentParser(description="Derive the pooled batches' limit.")
    parser.add_argument("--out", type=Path, required=True, help="holds explore/")
    parser.add_argument("--source", required=True, help="the batch and commit it came from")
    args = parser.parse_args()
    settings = list(grid(read_calibration(DOCS / "ss1x-calibration.json")))
    indicators, _ = null_indicators(settings, args.out)
    limit = calibrate(indicators, args.source)
    write_limit(limit, DOCS / "ss1x-limit.json")
    print(limit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
