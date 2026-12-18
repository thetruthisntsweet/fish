"""Run one batch of the SS1 extension (docs/ss1x.md): every setting of the grid, 4,000
replications each (fewer in the stress settings only, with --stress, if the benchmark
justifies it; D143). Results go to OUT/<batch>/ in chunk files; stop it any time and run it
again to resume.

    uv run python scripts/ss1x_run.py selection --out ~/FishSS1x
    uv run python scripts/ss1x_run.py selection --out ~/FishSS1x --report
    uv run python scripts/ss1x_run.py explore --out ~/FishSS1x    (docs/ss1x.md §6)
    uv run python scripts/ss1x_run.py selection-2 --out ~/FishSS1x    (D148, §7)
    uv run python scripts/ss1x_run.py explore-2 --out ~/FishSS1x      (D150, §8)

D148's pooled batches (selection-2, validation-2) run 8,000 replications per setting, two roots
of 4,000, judge option 1 alone and use the limit in docs/ss1x-limit.json, which must exist.

Besides printing the report, it saves each cell's worst values as OUT/<batch>-worst.json.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from fish_research.ss1x.grid import POOLED, REPLICATIONS, grid, read_calibration
from fish_research.ss1x.limit import FILES, read_limit
from fish_research.ss1x.report import markdown, summarise, worst_as_json
from fish_research.ss1x.run import run

DOCS = Path(__file__).resolve().parents[1] / "docs"
CALIBRATION = DOCS / "ss1x-calibration.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a batch of the SS1 extension.")
    parser.add_argument(
        "batch",
        choices=["selection", "validation", "explore", "selection-2", "validation-2",
                 "explore-2", "selection-3", "validation-3"],
    )  # fmt: skip
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=None, help="default: every core")
    parser.add_argument("--stress", type=int, default=REPLICATIONS, help="stress replications")
    parser.add_argument("--report", action="store_true", help="only judge what is on disk")
    args = parser.parse_args()
    settings = list(grid(read_calibration(CALIBRATION)))
    limit = None
    if args.batch in POOLED:
        path = DOCS / FILES[args.batch]
        if not path.exists():
            raise SystemExit(f"{path} is missing: derive the limit first (scripts/ss1x_limit.py)")
        limit = read_limit(path).limit
    if not args.report:
        each = REPLICATIONS * POOLED.get(args.batch, 1)
        stress = each if args.batch in POOLED else args.stress
        replications = {"expected": each, "all-alternative": each, "equivalence": each,
                        "stress": stress}  # fmt: skip
        began = time.monotonic()

        def progress(done: int, total: int) -> None:
            elapsed = time.monotonic() - began
            left = elapsed / done * (total - done)
            print(f"\r{done}/{total} chunks, {elapsed / 3600:.2f} h, ~{left / 3600:.2f} h left",
                  end="", flush=True)  # fmt: skip

        ran = run(settings, args.batch, replications, args.out, args.workers, progress)
        print(f"\nran {ran} chunks")
    summary = summarise(settings, args.out, args.batch, limit)
    (args.out / f"{args.batch}-worst.json").write_text(
        json.dumps(worst_as_json(summary), indent=1, sort_keys=True) + "\n"
    )
    print(markdown(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
