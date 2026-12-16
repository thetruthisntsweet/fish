"""Tests for fish_research.splits: an export is read by game set (docs/corpus.md §6), the test
sets are locked until the S11 analysis (D141), mixed games cannot be loaded, and sizes count
every set."""

import gzip
import json
from pathlib import Path

import pytest

from fish_research.splits import UNLOCK, LockedSetError, load, read_export, sizes
from fish_rules.corpus import corpus_record
from fish_rules.engine import replay
from fish_rules.partition import GAME_SETS, split_of
from fish_rules.playout import random_website_game

CONSENT = {"version": "v1.0", "us_resident_adult": True, "agrees": True,
           "no_outside_communication": True}  # fmt: skip


def _record(seed: int, cohorts: list[bool], number: int) -> dict[str, object]:
    actions, causes, times = random_website_game(seed, 3, 200)
    *_, (state, _) = replay(seed, actions)
    seats = [{"person": f"p{seed}-{n}", "cohort": c, "agent": None, "memory": "human",
              "k": None, "note": "no", "consent": dict(CONSENT)}
             for n, c in enumerate(cohorts)]  # fmt: skip
    game = {"id": f"g-{number:06d}", "month": "2026-12",
            "completion": "abandoned" if state.outcome is None else str(state.outcome),
            "matchmaking": "group" if len(set(cohorts)) == 2 else "solo",
            "cohort_table": all(cohorts), "server_commit": "abc1234", "protocol_version": 1,
            "bot_delays": "uniform-1.5-4s-v1"}  # fmt: skip
    return corpus_record(seed, actions, state, game=game, seats=seats, times=times, causes=causes)


# seeds 1 (train), 0 (validation), 10 (test); a cohort game; a mixed game
EXPORT = [
    ([False] * 6, 1),
    ([False] * 6, 0),
    ([False] * 6, 10),
    ([True] * 6, 18),
    ([True, *[False] * 5], 1),
]


def _write(path: Path) -> Path:
    records = [_record(seed, cohorts, n) for n, (cohorts, seed) in enumerate(EXPORT, start=1)]
    text = "".join(json.dumps(r) + "\n" for r in records)
    if path.name.endswith(".gz"):
        with gzip.open(path, "wt", encoding="utf-8") as file:
            file.write(text)
    else:
        path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture(params=["corpus.jsonl", "corpus.jsonl.gz"])
def export(request: pytest.FixtureRequest, tmp_path: Path) -> Path:
    return _write(tmp_path / str(request.param))


def test_the_fixture_covers_every_set() -> None:
    assert (split_of(1), split_of(0), split_of(10)) == ("train", "validation", "test")


def test_training_and_validation_load_without_unlocking(export: Path) -> None:
    assert [g.seed for g in load(export, ["train"])] == [1]
    assert [g.seed for g in load(export, ["validation"])] == [0]
    assert [g.seed for g in load(export, {"train", "validation"})] == [1, 0]


@pytest.mark.parametrize("locked", [["test"], ["cohort-test"], ["train", "test"]])
def test_a_test_set_is_locked(export: Path, locked: list[str]) -> None:
    with pytest.raises(LockedSetError):
        load(export, locked)  # type: ignore[arg-type]
    with pytest.raises(LockedSetError):
        load(export, locked, unlock="S11")  # type: ignore[arg-type]


def test_the_s11_analysis_can_open_the_test_sets(export: Path) -> None:
    assert [g.seed for g in load(export, ["test"], unlock=UNLOCK)] == [10]
    assert [g.seed for g in load(export, ["cohort-test"], unlock=UNLOCK)] == [18]


def test_mixed_games_cannot_be_loaded(export: Path) -> None:
    with pytest.raises(ValueError, match="no set"):
        load(export, ["mixed"])
    with pytest.raises(ValueError, match="no set"):
        load(export, ["mixed"], unlock=UNLOCK)


@pytest.mark.parametrize("bad", [[], ["training"], ["train", "all"]])
def test_unknown_or_no_sets_are_refused(export: Path, bad: list[str]) -> None:
    with pytest.raises(ValueError, match="sets must be"):
        load(export, bad)  # type: ignore[arg-type]


def test_sizes_count_every_set_without_unlocking(export: Path) -> None:
    counts = sizes(export)
    assert list(counts) == list(GAME_SETS)
    assert counts == {"train": 1, "validation": 1, "test": 1, "cohort-test": 1, "mixed": 1}


def test_a_line_that_does_not_read_is_named(tmp_path: Path) -> None:
    path = _write(tmp_path / "corpus.jsonl")
    path.write_text(path.read_text(encoding="utf-8") + "{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="line 6"):
        list(read_export(path))


S11_CALLERS: frozenset[str] = frozenset()
"""Modules allowed to name UNLOCK besides fish_research.splits: the S11 analysis, once written."""


def test_only_the_s11_analysis_names_the_unlock_value() -> None:
    """The lock guards against accidental use: no source file but splits.py (and, from S11,
    the analysis listed above) mentions UNLOCK."""
    root = Path(__file__).resolve().parents[3]
    sources = [*root.glob("packages/*/src/**/*.py"), *root.glob("scripts/**/*.py")]
    named = {str(p.relative_to(root)) for p in sources if "UNLOCK" in p.read_text(encoding="utf-8")}
    assert named == {"packages/fish-research/src/fish_research/splits.py"} | S11_CALLERS
