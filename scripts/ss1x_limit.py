"""Derive a pooled batch's error-rate limit from an exploratory batch (D148's method,
docs/ss1x.md §7; fish_research.ss1x.limit) and write it to docs/. Run once, before the pooled
batches it serves, on the exploratory batch's raw results:

    uv run python scripts/ss1x_limit.py --out ~/FishSS1x --source "explore, commit aa2f654"
    uv run python scripts/ss1x_limit.py --out ~/FishSS1x --batch explore-2 \
        --variant "option 3" --file ss1x-limit-3.json --source "explore-2, commit ..."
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
    parser.add_argument("--batch", default="explore", choices=["explore", "explore-2"])
    parser.add_argument("--variant", default="option 1")
    parser.add_argument("--file", default="ss1x-limit.json")
    args = parser.parse_args()
    settings = list(grid(read_calibration(DOCS / "ss1x-calibration.json")))
    indicators, _ = null_indicators(settings, args.out, args.batch, args.variant)
    limit = calibrate(indicators, args.source)
    write_limit(limit, DOCS / args.file)
    print(limit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
