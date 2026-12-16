"""Check a model's or a recorded number's manifest against an export (D144, D146;
docs/corpus.md §6). Run before any result is computed and again before release:

    uv run python scripts/check_manifest.py b3.manifest.json \
        --export ~/FishBackups/corpus-2027-02-17.jsonl.gz --frozen <frozen export SHA-256>

PASS if every game the manifest lists is still in the export (none withdrawn, excluded or
removed since) and, with ``--frozen``, the manifest was made from the frozen export itself.
FAIL otherwise, saying why, and exits 1.
"""

import argparse
import sys
from pathlib import Path

from fish_research.manifest import ManifestError, check, read


def main() -> int:
    parser = argparse.ArgumentParser(description="Check a manifest against an export (D144, D146).")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--export", type=Path, required=True, help="the newest export")
    parser.add_argument("--frozen", help="the frozen export's SHA-256 (D144)")
    args = parser.parse_args()
    try:
        manifest = read(args.manifest)
        check(manifest, args.export, frozen=args.frozen)
    except (ManifestError, ValueError, OSError) as error:
        print(f"FAIL: {error}")
        return 1
    print(
        f"{len(manifest.seeds)} games from {manifest.export_name}, all still in {args.export.name}"
    )
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
