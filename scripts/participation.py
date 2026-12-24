"""How unevenly people play, and whose games the primary set drops, from an export
(fish_research.splits.participation; MMA9, docs/selection.md §3). Counts only: no pseudonyms,
no outcomes, and nothing about either test set by itself except the counts D147 already allows.

    uv run python scripts/participation.py ~/FishBackups/corpus-2026-12-28.jsonl.gz
    uv run python scripts/participation.py FROZEN.jsonl.gz --json docs/participation.json
"""

import argparse
import json
import statistics
import sys
from pathlib import Path

from fish_research.splits import Participation, participation


def _spread(label: str, m: tuple[int, ...]) -> str:
    if not m:
        return f"  {label:<9} none"
    effective = sum(m) ** 2 / sum(n * n for n in m)
    top = max(1, len(m) // 10)
    return (
        f"  {label:<9} {len(m)} people, {sum(m)} seats; games each: median "
        f"{statistics.median(m):g}, most {m[0]}; effective people {effective:.1f} "
        f"({effective / len(m):.0%}); the most active {top} hold {sum(m[:top]) / sum(m):.0%}"
    )


def _kept(found: Participation) -> str:
    """Do people who play more keep more of their seats in the primary set?"""
    parts: list[str] = []
    for label, low, high in (("1 game", 1, 1), ("2 to 4", 2, 4), ("5 or more", 5, None)):
        mine = [(c, p) for c, p in found.games if c >= low and (high is None or c <= high)]
        if mine:
            seats = sum(c for c, _ in mine)
            parts.append(f"{label}: {sum(p for _, p in mine) / seats:.0%} of {seats}")
    return "  seats kept in the primary set, by games played: " + "; ".join(parts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="How unevenly people play.")
    parser.add_argument("export", type=Path)
    parser.add_argument("--json", type=Path, help="also write the counts here")
    args = parser.parse_args(argv)
    found = participation(args.export)
    for name, group in found.items():
        print(name)
        print(_spread("corpus", group.counts(primary=False)))
        print(_spread("primary", group.counts(primary=True)))
        if group.people:
            print(f"  in the corpus but in no primary game: {group.never_primary}")
            print(_kept(group))
    if args.json:
        args.json.write_text(json.dumps({
            "export": args.export.name,
            "corpus_and_primary_games_per_person": {k: v.games for k, v in found.items()},
        }) + "\n", encoding="utf-8")  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
