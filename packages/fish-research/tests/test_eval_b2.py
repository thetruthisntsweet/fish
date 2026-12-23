"""B2's evaluation (scripts/eval_b2.py) plays every matchup in parallel, checks every game, and
fails, naming the game, when a check does."""

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPTS = Path(__file__).parents[3] / "scripts"


@pytest.fixture
def evaluation(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(SCRIPTS))  # it imports eval_b1's and the B0 soak's checks
    spec = importlib.util.spec_from_file_location("eval_b2", SCRIPTS / "eval_b2.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "eval_b2", module)  # so games can be sent to workers
    spec.loader.exec_module(module)
    return module


def test_every_matchup_is_played_and_reported(
    evaluation: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "eval.json"
    args = ["--self-games", "1", "--self-memories", "full", "--games", "1", "--memories", "full"]
    assert evaluation.main([*args, "--workers", "2", "--json", str(out)]) == 0
    result = json.loads(out.read_text(encoding="utf-8"))
    assert (result["agent"], result["failures"]) == ("b2-v1", [])
    rows = {(r["matchup"], r["memory"]): r for r in result["rows"]}
    assert {key: r["games"] for key, r in rows.items()} == {
        ("self", "full"): 1,
        ("b0", "full"): 2,
        ("b1", "full"): 2,
    }
    for r in rows.values():
        assert r["finished"] == r["games"]
        assert r["unfinished_locked"] == 0
        assert r["chosen_calls"] > 0
    assert rows["b0", "full"]["won"] == 2
    assert rows["self", "full"]["won"] is None
    printed = capsys.readouterr()
    assert "| b0 | full | 2 of 2 |" in printed.out
    assert "5 games; failures: 0" in printed.out


def test_a_failure_names_its_game_and_fails_the_run(
    evaluation: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(seed: int, record: object) -> object:
        raise evaluation.InvariantError("R.9: more than nine calls")

    monkeypatch.setattr(evaluation, "check_record", broken)
    failed = evaluation.play(evaluation.Game("b0", "none", 1, 7))
    assert failed.failure == "InvariantError: R.9: more than nine calls"
    assert (failed.matchup, failed.memory, failed.team, failed.seed) == ("b0", "none", 1, 7)


def test_memory_names(evaluation: ModuleType) -> None:
    assert [str(evaluation.setting(name)) for name in ("full", "none", "last-12")] == [
        "full",
        "none",
        "last-12",
    ]
    for bad in ("last-0", "last-x", "some"):
        with pytest.raises(ValueError, match="a memory is"):
            evaluation.setting(bad)
