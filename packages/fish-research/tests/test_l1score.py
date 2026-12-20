"""L1 scored against the floor (``fish_research.l1score``; L1 Belief Scaling Plan §3).

- The floor here is RQ1's floor exactly: the same bits and the same cards as
  ``fish_server.mde``'s, at every decision point of real games.
- At the deal both models give every scored card 1 in 5, so they agree to the bit.
- Remembering less never lowers the floor's loss (Layer 1 knows less), and never changes
  which cards are scored.
- The stages add up to the total, the pooled figures are ratios of totals, and the script's
  numbers do not depend on how many processes it uses.
"""

import importlib.util
import json
import math
from pathlib import Path
from types import ModuleType
from typing import cast

import pytest

from fish_agents.b0 import B0
from fish_agents.memory import FULL
from fish_agents.play import play_game
from fish_research.l1score import (
    STAGES,
    GameScore,
    Totals,
    play_and_score,
    quantile,
    score_game,
    score_position,
    summarize,
)
from fish_rules.codec import action_from_data
from fish_rules.engine import apply
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.state import State, new_game
from fish_rules.view import latest_event
from fish_server import mde

SCRIPT = Path(__file__).parents[3] / "scripts" / "l1_score.py"


def positions(seed: int) -> list[tuple[State, Event | None, list[Event]]]:
    """Every decision point of a B0 game from ``seed``: the deal and after each event."""
    actions = play_game([B0()] * 6, seed)["actions"]
    state, last = new_game(seed), None
    events: list[Event] = []
    out: list[tuple[State, Event | None, list[Event]]] = [(state, last, [])]
    for data in cast("list[dict[str, object]]", actions):
        state, records = apply(state, action_from_data(data))
        last = latest_event(records, last)
        produced = [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
        if produced:
            events += produced
            out.append((state, last, list(events)))
    return out


@pytest.mark.parametrize("seed", [11, 12])
def test_the_floor_is_rq1s_floor_card_for_card(seed: int) -> None:
    """The floor's bits and cards equal ``fish_server.mde``'s at every decision point."""
    for state, last, events in positions(seed):
        totals, _ = score_position(state, last, events)
        loss, cards = mde._scored(state, last, events)  # pyright: ignore[reportPrivateUsage]
        assert totals.cards == cards
        assert math.isclose(totals.floor, loss, rel_tol=1e-12, abs_tol=1e-9)


def test_at_the_deal_both_models_say_one_in_five() -> None:
    """Every seat, 45 hidden cards each, five seats that may hold each: log2 5 bits a card."""
    totals, passes = score_position(new_game(2026), None, [])
    assert totals.cards == 6 * 45
    assert math.isclose(totals.floor, 270 * math.log2(5), rel_tol=1e-12)
    assert math.isclose(totals.l1, 270 * math.log2(5), rel_tol=1e-12)
    assert passes == [1] * 6


def test_remembering_less_never_lowers_the_floors_loss() -> None:
    for state, last, events in positions(13)[::5]:
        full, _ = score_position(state, last, events)
        eight, _ = score_position(state, last, events, 8)
        none, _ = score_position(state, last, events, 0)
        assert full.cards == eight.cards == none.cards
        assert full.floor <= eight.floor + 1e-9 <= none.floor + 2e-9


def test_a_game_is_the_sum_of_its_stages_and_its_positions() -> None:
    seed = 14
    actions = cast("list[dict[str, object]]", play_game([B0()] * 6, seed)["actions"])
    game = score_game(seed, actions)
    total = Totals()
    for stage in game.stages:
        total = total + stage
    assert total == game.total
    floor = sum(score_position(s, last, e)[0].floor for s, last, e in positions(seed))
    assert math.isclose(game.total.floor, floor, rel_tol=1e-12)
    assert game.stages[0].cards > 0
    assert sum(n for _, n in game.passes) == 6 * len(positions(seed))
    assert play_and_score("b0", FULL, seed) == game


def test_stages_cover_every_count_of_cards_in_play_once() -> None:
    covered = sorted(n for low, high in STAGES for n in range(low, high + 1))
    assert covered == list(range(55))


def test_summaries_are_ratios_of_totals() -> None:
    a = GameScore(Totals(10.0, 8.0, 5), (Totals(10.0, 8.0, 5), Totals(), Totals()), ((1, 6),))
    b = GameScore(Totals(30.0, 27.0, 15), (Totals(), Totals(30.0, 27.0, 15), Totals()), ((3, 6),))
    s = summarize([a, b])
    assert (s.games, s.cards) == (2, 20)
    assert math.isclose(s.floor, 2.0)
    assert math.isclose(s.l1, 1.75)
    assert math.isclose(s.gain, 0.25)
    assert s.interval[0] <= s.gain <= s.interval[1]
    assert s.stage_gain == (pytest.approx(0.4), pytest.approx(0.2), None)
    assert s.stage_cards == (5, 15, 0)
    assert s.passes == ((1, 6), (3, 6))
    same = summarize([a, a, a])
    assert same.interval == pytest.approx((0.4, 0.4))
    with pytest.raises(ValueError, match="nothing"):
        summarize([])


def test_quantiles_of_passes() -> None:
    passes = ((1, 50), (2, 49), (9, 1))
    assert quantile(passes, 0.5) == 1
    assert quantile(passes, 0.99) == 2
    assert quantile(passes, 1.0) == 9
    with pytest.raises(ValueError, match="no passes"):
        quantile((), 0.5)


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("l1_score_script", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_script_does_not_depend_on_the_number_of_workers(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    script = load_script()
    one, two = tmp_path / "one.json", tmp_path / "two.json"
    common = ["--b0", "4", "--b1", "1", "--b1-none", "1", "--first-seed", "21"]
    assert script.main([*common, "--workers", "1", "--json", str(one)]) == 0
    printed = capsys.readouterr().out
    assert "| 4 B0 |" in printed
    assert "| 1 B1, no memory |" in printed
    assert (
        script.main(
            [
                "--b0",
                "4",
                "--b1",
                "0",
                "--b1-none",
                "0",
                "--first-seed",
                "21",
                "--workers",
                "2",
                "--json",
                str(two),
            ]
        )
        == 0
    )
    first = json.loads(one.read_text(encoding="utf-8"))
    second = json.loads(two.read_text(encoding="utf-8"))
    assert first["runs"]["B0"] == second["runs"]["B0"]
    assert set(first["runs"]) == {"B0", "B1, full memory", "B1, no memory"}
    assert set(second["runs"]) == {"B0"}
