"""The Python tests run in CI in groups (scripts/ci_groups.py, .github/workflows/ci.yml): none may
be left out, and a group that fails has to fail the check that merging waits for."""

import importlib.util
from collections import Counter
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest
import yaml

ROOT: Final = Path(__file__).resolve().parents[3]


def _script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("ci_groups", ROOT / "scripts/ci_groups.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SCRIPT = _script()


@pytest.fixture(scope="module")
def jobs() -> dict[str, Any]:
    found = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
    return found["jobs"]


def test_every_test_file_is_in_exactly_one_group() -> None:
    there = {
        str(path.relative_to(ROOT))
        for path in (ROOT / "packages").rglob("test_*.py")
        if not {"prototypes", ".venv", "node_modules"} & set(path.parts)
    }
    often = Counter(file for group in SCRIPT.groups() for file in group)
    assert set(often) == there
    assert set(often.values()) == {1}
    assert str(Path(__file__).relative_to(ROOT)) in often


def test_the_groups_take_about_as_long_as_each_other() -> None:
    assert set(SCRIPT.TIMES) <= set(SCRIPT.files())  # a file that was renamed or removed
    times = [sum(map(SCRIPT.seconds, group)) for group in SCRIPT.groups()]
    assert max(times) < 1.1 * min(times)


def test_the_command_prints_a_group(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.argv", ["ci_groups.py", "2"])
    assert SCRIPT.main() == 0
    assert capsys.readouterr().out.split() == SCRIPT.groups()[1]


def test_ci_runs_every_group(jobs: dict[str, Any]) -> None:
    job = jobs["python-group"]
    assert job["strategy"]["matrix"]["group"] == list(range(1, SCRIPT.GROUPS + 1))
    assert job["strategy"]["fail-fast"] is False
    steps = " ".join(step.get("run", "") for step in job["steps"])
    assert "scripts/ci_groups.py ${{ matrix.group }}" in steps


def test_a_group_that_fails_fails_the_required_check(jobs: dict[str, Any]) -> None:
    """A skipped job counts as passed, so this one runs whatever the groups did and looks first."""
    job = jobs["python"]
    assert job["name"] == "Python tests + coverage + migrations"  # the required check's name
    assert job["needs"] == "python-group"
    assert job["if"] == "${{ !cancelled() }}"
    assert job["steps"][0]["run"] == 'test "${{ needs.python-group.result }}" = success'
