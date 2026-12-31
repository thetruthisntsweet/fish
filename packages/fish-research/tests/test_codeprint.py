"""The fingerprint of the code behind a saved result (fish_research.codeprint)."""

import importlib
import sys
from pathlib import Path

import numpy
import pytest

from fish_research import codeprint


@pytest.fixture
def package(tmp_path: Path, monkeypatch):
    """fish_toy: top imports middle inside a function, which imports low by its package."""
    folder = tmp_path / "fish_toy"
    folder.mkdir()
    files = {
        "__init__.py": "",
        "top.py": "import math\n\ndef f():\n    from fish_toy.middle import g\n    return g()\n",
        "middle.py": "from fish_toy import low\n\ndef g():\n    return low.X\n",
        "low.py": '"""Words."""\nX = 1\n',
        "apart.py": "Y = 1\n",
    }
    for name, text in files.items():
        (folder / name).write_text(text)
    monkeypatch.syspath_prepend(str(tmp_path))
    importlib.invalidate_caches()
    yield folder
    for name in [m for m in sys.modules if m.startswith("fish_toy")]:
        del sys.modules[name]
    codeprint.fingerprint.cache_clear()


def fresh() -> str:
    codeprint.fingerprint.cache_clear()
    return codeprint.fingerprint("fish_toy.top")


def test_it_follows_every_import_and_nothing_else(package: Path) -> None:
    found = codeprint.modules("fish_toy.top")
    assert set(found) == {"fish_toy", "fish_toy.top", "fish_toy.middle", "fish_toy.low"}


def test_it_changes_with_the_code_and_not_with_the_words(package: Path, monkeypatch) -> None:
    first = fresh()
    assert len(first) == 16
    assert fresh() == first
    (package / "low.py").write_text('"""Other words."""\n\n# a comment\nX  =  1\n')
    (package / "apart.py").write_text("Y = 2\n")
    assert fresh() == first
    (package / "low.py").write_text("X = 2\n")
    changed = fresh()
    assert changed != first
    monkeypatch.setattr(numpy, "__version__", "0.0")
    assert fresh() != changed


def test_a_process_keeps_the_fingerprint_it_began_with(package: Path) -> None:
    first = fresh()
    (package / "low.py").write_text("X = 2\n")
    assert codeprint.fingerprint("fish_toy.top") == first
    assert fresh() != first


def test_a_relative_import_is_refused(package: Path) -> None:
    (package / "middle.py").write_text("from . import low\n")
    with pytest.raises(ValueError, match="relative"):
        fresh()


def test_the_ways_batches_cover_what_makes_their_numbers() -> None:
    found = codeprint.modules("fish_research.ss1x.ways")
    assert {
        "fish_research.confirmatory.shared", "fish_research.confirmatory.procedure",
        "fish_research.ss1.corpus", "fish_research.ss1.model", "fish_research.ss1.settings",
        "fish_research.ss1x.grid", "fish_research.ss1x.ways",
    } <= set(found)  # fmt: skip
