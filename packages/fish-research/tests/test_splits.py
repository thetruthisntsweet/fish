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


def _cohort_record(
    seed: int, people: list[str], number: int, note: str = "no"
) -> dict[str, object]:
    actions, causes, times = random_website_game(seed, 3, 200)
    *_, (state, _) = replay(seed, actions)
    seats = [{"person": person, "cohort": True, "agent": None, "memory": "human", "k": None,
              "note": note, "consent": dict(CONSENT)} for person in people]  # fmt: skip
    game = {"id": f"g-{number:06d}", "month": "2026-12",
            "completion": "abandoned" if state.outcome is None else str(state.outcome),
            "matchmaking": "solo", "cohort_table": True, "server_commit": "abc1234",
            "protocol_version": 1, "bot_delays": "uniform-1.5-4s-v1"}  # fmt: skip
    return corpus_record(seed, actions, state, game=game, seats=seats, times=times, causes=causes)


def test_cohort_counts_count_players_without_opening_anything(tmp_path: Path) -> None:
    from fish_research.splits import cohort_counts
    from fish_rules.corpus import analysis_flags, read_corpus_record

    a = ["ana", "bo", "cy", "di", "ed", "flo"]
    b = ["ana", "bo", "cy", "gus", "hal", "ida"]
    records = [_record(seed, cohorts, n) for n, (cohorts, seed) in enumerate(EXPORT, start=1)]
    cohort = [_cohort_record(18, a, 10), _cohort_record(18, b, 11),
              _cohort_record(18, a, 12, note="yes")]  # fmt: skip
    path = tmp_path / "corpus.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records + cohort), encoding="utf-8")
    assert analysis_flags(read_corpus_record(cohort[0])).primary  # the fixture game finished
    found = cohort_counts(path)  # the "yes" game is outside the primary set
    assert found.games == 3  # EXPORT's cohort game and the two "no" games
    assert found.games_per_player[:3] == (2, 2, 2)
    assert sorted(found.games_per_player) == [1] * 12 + [2] * 3
    everything = cohort_counts(path, primary_only=False)
    assert everything.games == 4
    assert everything.games_per_player[:3] == (3, 3, 3)
    assert everything.players == 15
    # three players at 3 games, three at 2, nine at 1: 24 seats, sum of squares 48
    assert everything.effective_players == pytest.approx(24**2 / 48)
    with pytest.raises(LockedSetError):  # the games themselves stay locked
        load(path, ["cohort-test"])


def test_the_cohort_counts_script(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "cohort_counts", Path(__file__).resolve().parents[3] / "scripts" / "cohort_counts.py"
    )
    assert spec is not None
    assert spec.loader is not None
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    export = _write(tmp_path / "corpus.jsonl")
    out = tmp_path / "counts.json"
    assert script.main([str(export), "--all-games", "--json", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "1 games, 6 players" in printed
    assert "effective players: 6.0 of 6" in printed
    record = json.loads(out.read_text())
    assert record == {"export": "corpus.jsonl", "primary_only": False, "games": 1,
                      "games_per_player": [1] * 6}  # fmt: skip


def _participation_export(tmp_path: Path) -> Path:
    a = ["ana", "bo", "cy", "di", "ed", "flo"]
    b = ["ana", "bo", "cy", "gus", "hal", "ida"]
    records = [_record(seed, cohorts, n) for n, (cohorts, seed) in enumerate(EXPORT, start=1)]
    cohort = [_cohort_record(18, a, 10), _cohort_record(18, b, 11, note="yes")]
    path = tmp_path / "corpus.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records + cohort), encoding="utf-8")
    return path


def test_participation_counts_both_groups_without_naming_anyone(tmp_path: Path) -> None:
    from fish_research.splits import participation
    from fish_rules.corpus import analysis_flags

    path = _participation_export(tmp_path)
    finished = {g.seed: analysis_flags(g).finished for g in read_export(path)}
    assert finished == {1: True, 0: True, 10: True, 18: True}
    found = participation(path)
    one, two = found["group 1"], found["group 2"]
    # three group 1 games of six people, and the room's five; the room is never primary, and
    # shares seed 1's names (p1-1 to p1-5) with the first game
    assert one.games == ((2, 1),) * 5 + ((1, 1),) * 13
    # EXPORT's cohort game and game a are primary; game b holds a yes; p1-0 is only in the room
    assert two.games == ((2, 1),) * 3 + ((1, 1),) * 9 + ((1, 0),) * 4
    assert (one.never_primary, two.never_primary) == (0, 4)
    assert (one.people, two.people) == (18, 16)
    assert two.counts(primary=False) == (2,) * 3 + (1,) * 13
    assert two.counts(primary=True) == (1,) * 12


def test_the_participation_script(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "participation", Path(__file__).resolve().parents[3] / "scripts" / "participation.py"
    )
    assert spec is not None
    assert spec.loader is not None
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    out = tmp_path / "counts.json"
    assert script.main([str(_participation_export(tmp_path)), "--json", str(out)]) == 0
    printed = capsys.readouterr().out
    # group 2 corpus: 19 seats, squares 3 x 4 + 13 = 25, so 19^2 / 25 = 14.4 of 16
    assert "  corpus    16 people, 19 seats; games each: median 1, most 2; effective people " \
           "14.4 (90%); the most active 1 hold 11%" in printed  # fmt: skip
    assert "  in the corpus but in no primary game: 4\n" in printed
    assert "by games played: 1 game: 69% of 13; 2 to 4: 50% of 6" in printed
    assert "ana" not in printed + out.read_text()
    assert json.loads(out.read_text())["corpus_and_primary_games_per_person"]["group 2"][0] == [
        2,
        1,
    ]
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    assert script.main([str(empty)]) == 0
    assert capsys.readouterr().out.count("corpus    none") == 2
