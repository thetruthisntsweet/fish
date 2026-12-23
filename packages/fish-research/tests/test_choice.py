"""Tests for fish_research.choice and scripts/choice_gain.py (MMA2; docs/leakage.md §8)."""

import importlib
import json
import math
from collections import Counter
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from fish_agents.layer2 import Deals
from fish_research.choice import (
    ASKERS,
    HAND_BLIND,
    HIDDEN,
    OWN,
    PUBLIC,
    Choice,
    Nested,
    choice_at,
    choice_gain,
    fit,
    game_choices,
    pack,
)
from fish_rules.deduce.history import constraints
from fish_rules.rng import SplitMix64
from fish_rules.state import new_game
from fish_rules.view import project

FIRST = 2_400_000


@pytest.fixture(scope="module")
def games() -> list[list[Choice]]:
    return [game_choices(seed) for seed in range(FIRST, FIRST + 12)]


def test_the_hand_helps_only_for_those_who_use_it(games: list[list[Choice]]) -> None:
    train, test = pack(games[:8]), pack(games[8:])
    gains = {asker: float(choice_gain(train, test, asker).mean()) for asker in ASKERS}
    assert gains["likeliest ask"] > 0.2
    assert max(gains[asker] for asker in HAND_BLIND) < 0.02 < gains["fuller sets"]


def test_a_habit_neither_model_can_see_looks_like_the_hand(games: list[list[Choice]]) -> None:
    """The comparison's weakness: docs/leakage.md §8."""
    train, test = pack(games[:8]), pack(games[8:])
    asker = "last set x50"
    seen = float(choice_gain(train, test, asker).mean())
    unseen = float(choice_gain(train, test, asker, HIDDEN["all asks"]).mean())
    assert unseen > 0.1 > seen


def test_the_hand_blind_models_features_do_not_change_with_the_hand() -> None:
    """The same history with every hand dealt again among the deals that fit it: what the
    hand-blind model sees of a set, and of a card, is the same in both."""
    state, events = new_game(FIRST), ()
    c = constraints(project(state, 0, None), events, use_hand=False)
    other = replace(state, hands=Deals(c).draw(SplitMix64(1)))
    public = len(PUBLIC)
    one, two = (choice_at(s, None, events, np.random.default_rng(0)) for s in (state, other))
    shared = set(one.sets) & set(two.sets)
    assert (one.of_set[:, public:] != two.of_set[:, public:]).any()
    assert shared
    for s in shared:
        assert (one.of_set[s, :public] == two.of_set[s, :public]).all()


def test_choosing_a_set_first_needs_the_nesting(games: list[list[Choice]]) -> None:
    """A set at random, then a card, uses the hand only for what is legal. Plain logits over cards
    cannot describe it, and call it hand use."""
    train, test = pack(games[:8]), pack(games[8:])
    asker = "random set, then card"
    assert float(choice_gain(train, test, asker, flat=True).mean()) > 0.02
    assert abs(float(choice_gain(train, test, asker).mean())) < 0.02


def test_choices_are_made_as_each_asker_makes_them(games: list[list[Choice]]) -> None:
    """Every choice is a row that exists, and the habit shows where it should."""
    data = pack(games)
    rows = np.arange(len(data.game))
    assert data.features.shape[2] == len(PUBLIC) + len(OWN)
    for asker in ASKERS:
        assert data.real[rows, data.chosen[asker]].all()
    last = PUBLIC.index("set asked for last")
    follows = {
        asker: data.features[rows, data.chosen[asker], last].mean()
        for asker in ("random", "last set x5", "last set x50")
    }
    assert follows["random"] < follows["last set x5"] < follows["last set x50"]
    held = len(PUBLIC) + OWN.index("cards held")
    by_count = data.features[rows, data.chosen["fuller sets"], held].mean()
    assert by_count > data.features[rows, data.chosen["random"], held].mean()


def test_the_slope_is_the_losses_own() -> None:
    rng = np.random.default_rng(1)
    x, sets = rng.normal(size=(40, 6, 3)), np.sort(rng.integers(0, 9, size=(40, 6)), axis=1)
    real = np.ones((40, 6), dtype=bool)
    real[::2, 5] = False
    of_set = rng.normal(size=(40, 9, 3))
    model, y = Nested(x, real, sets, of_set), rng.integers(0, 5, size=40)
    weights = rng.normal(size=7) / 2
    _, slope = model.loss(weights, y)
    for i in range(7):
        step = np.zeros(7)
        step[i] = 1e-6
        change = model.loss(weights + step, y)[0] - model.loss(weights - step, y)[0]
        assert slope[i] == pytest.approx(change / 2e-6, abs=1e-6)
    assert model.chances(weights).sum(axis=1) == pytest.approx(np.ones(40))
    assert not model.chances(weights)[~real].any()


@pytest.mark.parametrize("nesting", [0.0, 0.4, 1.0])
def test_the_fit_finds_known_weights(nesting: float) -> None:
    rng = np.random.default_rng(0)
    n = 20_000
    x, sets = rng.normal(size=(n, 6, 1)), np.sort(rng.integers(0, 4, size=(n, 6)), axis=1)
    real = np.ones((n, 6), dtype=bool)
    true = np.array([1.0, 0.0, nesting])
    model = Nested(x, real, sets, np.zeros((n, 9, 1)))
    chances = model.chances(true)
    y = (chances.cumsum(axis=1) < rng.random((n, 1))).sum(axis=1)
    assert fit(model, y) == pytest.approx(true, abs=0.08)


def test_the_script(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.syspath_prepend(Path(__file__).parents[3] / "scripts")
    script = importlib.import_module("choice_gain")
    out = tmp_path / "out.json"
    args = ["--train", "3", "--test", "2", "--workers", "2", "--json", str(out)]
    assert script.main(args) == 0
    assert "| likeliest ask | yes | nothing |" in capsys.readouterr().out
    rows = json.loads(out.read_text(encoding="utf-8"))["rows"]
    assert Counter(row["hidden"] for row in rows) == {
        "nothing": 8,
        "nothing, cards all compete": 8,
        "last ask": 4,
        "all asks": 4,
    }
    assert all(row["interval"][0] <= row["bits"] <= row["interval"][1] for row in rows)
    assert all(math.isfinite(row["bits"]) for row in rows)
