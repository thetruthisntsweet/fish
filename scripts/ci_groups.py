"""The Python tests cut into groups that take about as long as each other, so that CI can run them
side by side (docs/testing.md §4).

    uv run python scripts/ci_groups.py 1      # the files of the first group, for pytest
    uv run python scripts/ci_groups.py        # how long each group should take

Every test file is in exactly one group: a new one goes wherever there is most room. ``TIMES`` only
makes the groups even, and no test depends on it. To bring it up to date, run
``HYPOTHESIS_PROFILE=ci uv run pytest --junitxml=times.xml`` and copy the files of 10 seconds or
more.
"""

import sys
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parent.parent
GROUPS: Final = 4
OTHERS: Final = 2.4
"""Seconds for a file that is not in ``TIMES``: what they take on average."""
TIMES: Final = {
    "packages/fish-agents/tests/test_b1.py": 139,
    "packages/fish-agents/tests/test_b2.py": 19,
    "packages/fish-agents/tests/test_eval_b1.py": 17,
    "packages/fish-agents/tests/test_layer2.py": 47,
    "packages/fish-agents/tests/test_symmetry_b1.py": 12,
    "packages/fish-research/tests/test_agreement.py": 18,
    "packages/fish-research/tests/test_alternatives.py": 17,
    "packages/fish-research/tests/test_asking.py": 47,
    "packages/fish-research/tests/test_b2score.py": 18,
    "packages/fish-research/tests/test_budget.py": 79,
    "packages/fish-research/tests/test_cc1.py": 29,
    "packages/fish-research/tests/test_choice.py": 39,
    "packages/fish-research/tests/test_coherence.py": 11,
    "packages/fish-research/tests/test_common.py": 23,
    "packages/fish-research/tests/test_confirmatory_agreed.py": 27,
    "packages/fish-research/tests/test_dy1.py": 42,
    "packages/fish-research/tests/test_evening_condition.py": 31,
    "packages/fish-research/tests/test_evening_interval.py": 21,
    "packages/fish-research/tests/test_evenings.py": 19,
    "packages/fish-research/tests/test_habits.py": 54,
    "packages/fish-research/tests/test_influence.py": 16,
    "packages/fish-research/tests/test_l1score.py": 26,
    "packages/fish-research/tests/test_leakage.py": 48,
    "packages/fish-research/tests/test_measuring.py": 15,
    "packages/fish-research/tests/test_misses.py": 30,
    "packages/fish-research/tests/test_randomplay.py": 14,
    "packages/fish-research/tests/test_ring.py": 16,
    "packages/fish-research/tests/test_selection.py": 37,
    "packages/fish-research/tests/test_synthetic_set.py": 19,
    "packages/fish-research/tests/test_teams.py": 37,
    "packages/fish-research/tests/test_walk.py": 55,
    "packages/fish-research/tests/test_whole.py": 36,
    "packages/fish-research/tests/test_wholeset.py": 15,
    "packages/fish-rules/tests/test_engine_ask.py": 15,
    "packages/fish-rules/tests/test_rng.py": 11,
    "packages/fish-rules/tests/test_symmetry.py": 31,
    "packages/fish-rules/tests/test_symmetry_engine.py": 15,
    "packages/fish-rules/tests/test_symmetry_seats.py": 13,
    "packages/fish-server/tests/test_corpus_tables.py": 25,
    "packages/fish-server/tests/test_end_to_end.py": 62,
    "packages/fish-server/tests/test_game.py": 14,
    "packages/fish-server/tests/test_rehearse.py": 11,
    "packages/fish-server/tests/test_wire_leaks.py": 11,
}
"""Seconds of the slowest files at the ``ci`` Hypothesis profile, on 2 January 2027."""


def files() -> list[str]:
    """Every test file, by its path from the root."""
    return sorted(str(p.relative_to(ROOT)) for p in ROOT.glob("packages/*/tests/**/test_*.py"))


def seconds(file: str) -> float:
    return TIMES.get(file, OTHERS)


def groups() -> list[list[str]]:
    """The slowest file first, each to the group with the least so far."""
    found: list[list[str]] = [[] for _ in range(GROUPS)]
    for file in sorted(files(), key=lambda f: (-seconds(f), f)):
        min(found, key=lambda group: sum(map(seconds, group))).append(file)
    return [sorted(group) for group in found]


def main() -> int:
    made = groups()
    if len(sys.argv) > 1:
        print("\n".join(made[int(sys.argv[1]) - 1]))
        return 0
    for number, group in enumerate(made, start=1):
        print(f"group {number}: {len(group)} files, about {sum(map(seconds, group)):.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
