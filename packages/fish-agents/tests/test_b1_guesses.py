"""scripts/b1_guesses.py counts the assignments B1 has to guess (A1 Symmetry Plan §6), the one
place it is not equivariant even over random seeds."""

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).parents[3] / "scripts" / "b1_guesses.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("b1_guesses", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_game_with_a_guess_counts_it() -> None:
    """Six full-memory B1s, seed 3: one assignment guessed, two cards in it, right anyway."""
    counts = load().play("self", "full", 3)
    assert (counts.games, counts.guessed, counts.guessed_cards, counts.guessed_right) == (
        1,
        1,
        2,
        1,
    )
    assert counts.guessed <= counts.assignments <= counts.decisions


def test_b1_against_b0_counts_only_b1s_decisions() -> None:
    """Against three B0s only B1's seats count, and it plays either team."""
    module = load()
    for seed in (0, 1):
        counts = module.play("b0", "full", seed)
        assert counts.decisions > 0
        assert counts.guessed <= counts.assignments


def test_it_prints_a_table_and_writes_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "guesses.json"
    assert (
        load().main(["--games", "1", "--memories", "full", "--workers", "1", "--json", str(out)])
        == 0
    )
    assert "| self | full | 1 |" in capsys.readouterr().out
    data = json.loads(out.read_text(encoding="utf-8"))
    assert [(row["matchup"], row["memory"]) for row in data] == [("b0", "full"), ("self", "full")]


def test_an_unknown_memory_setting_is_refused() -> None:
    with pytest.raises(SystemExit):
        load().main(["--memories", "last-3"])
