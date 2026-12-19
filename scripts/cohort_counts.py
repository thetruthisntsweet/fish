"""Count the held-out cohort's games per player in an export, without opening the cohort test
set (fish_research.splits.cohort_counts; D147). Counts only: no pseudonyms, no outcomes.

Weekly, on the newest export, to watch how unevenly the cohort plays (docs/runbooks/
collection.md); at the freeze, on the frozen export, to record the counts D147's projection of
the cohort's equivalence margin uses (docs/mde.md §4):

    uv run python scripts/cohort_counts.py ~/FishExports/corpus-2027-01-10.jsonl.gz
    uv run python scripts/cohort_counts.py FROZEN.jsonl.gz --json docs/cohort-counts.json
"""

import argparse
import json
import statistics
import sys
from pathlib import Path

from fish_research.splits import cohort_counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The cohort's games per player.")
    parser.add_argument("export", type=Path)
    parser.add_argument("--all-games", action="store_true",
                        help="every cohort-test game, not only the primary set")  # fmt: skip
    parser.add_argument("--json", type=Path, help="also write the counts here")
    args = parser.parse_args(argv)
    found = cohort_counts(args.export, primary_only=not args.all_games)
    m = found.games_per_player
    print(f"cohort test set ({'all games' if args.all_games else 'primary set'}): "
          f"{found.games} games, {found.players} players")  # fmt: skip
    if m:
        print(f"games per player: mean {statistics.fmean(m):.1f}, median "
              f"{statistics.median(m):g}, most {m[0]}, fewest {m[-1]}")  # fmt: skip
        print(f"effective players: {found.effective_players:.1f} of {found.players} "
              f"({found.effective_players / found.players:.0%})")  # fmt: skip
        top = max(1, found.players // 10)
        print(f"the most active {top} player(s) hold {sum(m[:top]) / sum(m):.0%} of seats")
    if args.json:
        args.json.write_text(json.dumps({
            "export": args.export.name, "primary_only": not args.all_games,
            "games": found.games, "games_per_player": list(m),
        }, indent=1) + "\n")  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
