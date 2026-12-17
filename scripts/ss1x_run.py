"""Run one batch of the SS1 extension (docs/ss1x.md): every setting of the grid, 4,000
replications each (fewer in the stress settings only, with --stress, if the benchmark
justifies it; D143). Results go to OUT/<batch>/ in chunk files; stop it any time and run it
again to resume.

    uv run python scripts/ss1x_run.py selection --out ~/FishSS1x
    uv run python scripts/ss1x_run.py selection --out ~/FishSS1x --report
"""

import argparse
import sys
import time
from pathlib import Path

from fish_research.ss1x.grid import REPLICATIONS, grid, read_calibration
from fish_research.ss1x.report import markdown, summarise
from fish_research.ss1x.run import run

CALIBRATION = Path(__file__).resolve().parents[1] / "docs" / "ss1x-calibration.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a batch of the SS1 extension.")
    parser.add_argument("batch", choices=["selection", "validation"])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=None, help="default: every core")
    parser.add_argument("--stress", type=int, default=REPLICATIONS, help="stress replications")
    parser.add_argument("--report", action="store_true", help="only judge what is on disk")
    args = parser.parse_args()
    settings = list(grid(read_calibration(CALIBRATION)))
    if not args.report:
        replications = {"expected": REPLICATIONS, "all-alternative": REPLICATIONS,
                        "equivalence": REPLICATIONS, "stress": args.stress}  # fmt: skip
        began = time.monotonic()

        def progress(done: int, total: int) -> None:
            elapsed = time.monotonic() - began
            left = elapsed / done * (total - done)
            print(f"\r{done}/{total} chunks, {elapsed / 3600:.2f} h, ~{left / 3600:.2f} h left",
                  end="", flush=True)  # fmt: skip

        ran = run(settings, args.batch, replications, args.out, args.workers, progress)
        print(f"\nran {ran} chunks")
    print(markdown(summarise(settings, args.out, args.batch)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
