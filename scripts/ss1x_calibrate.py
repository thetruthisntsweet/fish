"""Calibrate the SS1 extension's grid (docs/ss1x.md §2): each cell's MDEs and population
margin from 500 complete-null corpora drawn from the calibration root, written to
docs/ss1x-calibration.json, which must not exist yet.

    uv run python scripts/ss1x_calibrate.py
"""

import sys
from pathlib import Path

from fish_research.ss1x.grid import write_calibration

OUT = Path(__file__).resolve().parents[1] / "docs" / "ss1x-calibration.json"

if __name__ == "__main__":
    write_calibration(OUT)
    print(f"wrote {OUT}")
    sys.exit(0)
