"""The map of a game's stages in docs/rules.md is what the engine does (scripts/stages.py, LG22)."""

import importlib
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).parents[3]
GAMES = range(6)
"""Numbers of random games that between them take every arrow, by every action that causes it."""


@pytest.fixture(scope="module")
def stages() -> ModuleType:
    """The script. It imports ``second_reader`` from beside it."""
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(ROOT / "scripts"))
        module = importlib.import_module("stages")
        for name in ("stages", "second_reader"):
            sys.modules.pop(name)
    return module


def test_games_take_every_arrow_of_the_map_and_no_other(stages: ModuleType) -> None:
    """R.4.2, R.5.2, R.6.2, R.7.2, R.8.2: from each stage a game goes only where the map says, by
    the actions it names, in the way of playing it names. The picture is drawn from such games."""
    seen = stages.total(map(stages.numbered, GAMES))
    assert list(stages.differences(seen, every=True)) == []
    assert stages.dot(seen) == stages.DOT.read_text(encoding="utf-8")


def test_the_picture_is_drawn_from_the_file_beside_it(stages: ModuleType) -> None:
    """Every arrow and every word of docs/stages.dot is in docs/stages.svg, and no other arrow."""
    svg = stages.SVG.read_text(encoding="utf-8")
    drawn = re.findall(r"<title>(\w+)[:\w]*&#45;&gt;(\w+)[:\w]*</title>", svg)
    assert sorted(drawn) == sorted((a.before, a.after) for a in stages.MAP)
    shown = " ".join(" ".join(re.findall(r"<text[^>]*>([^<]*)</text>", svg)).split())
    for arrow in stages.MAP:
        for word in (*arrow.what.replace("'", "&#39;").split(), *arrow.rules):
            assert word in shown


def test_the_rules_page_shows_the_picture_and_says_it_in_words(stages: ModuleType) -> None:
    page = (ROOT / "docs" / "rules.md").read_text(encoding="utf-8")
    assert "](stages.svg)" in page
    assert stages.table() in page
    for arrow in stages.MAP:
        for rule in arrow.rules:
            assert f"- **{rule}** " in page
