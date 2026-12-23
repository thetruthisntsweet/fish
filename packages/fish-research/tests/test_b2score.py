"""B2 scored beside the floor and L1 (``fish_research.b2score``; T5.3).

- The floor's and L1's losses, and the cards scored, are ``fish_research.l1score``'s exactly.
- At the deal the three models agree: log2 5 bits a card.
- B2's loss is its exact belief's: recomputed here from Layer 2's fractions on one position.
- Summaries are ratios of totals; the scripts run and do not depend on the number of workers.
"""

import importlib.util
import json
import math
from pathlib import Path
from types import ModuleType
from typing import cast

import pytest

from fish_agents.b0 import B0
from fish_agents.layer2 import layer2
from fish_agents.memory import FULL
from fish_agents.play import play_game
from fish_research.b2score import Losses, play_and_score, score_game, score_position, summarize
from fish_research.l1score import score_game as l1_score_game
from fish_rules.cards import SEATS
from fish_rules.codec import action_from_data
from fish_rules.deduce.solve import deduce
from fish_rules.engine import apply
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.state import new_game
from fish_rules.view import latest_event, project

SCRIPTS = Path(__file__).parents[3] / "scripts"


def actions_of(seed: int) -> list[dict[str, object]]:
    return cast("list[dict[str, object]]", play_game([B0()] * 6, seed)["actions"])


@pytest.mark.parametrize("remembered", [None, 8])
def test_the_floor_and_l1_are_l1scores(remembered: int | None) -> None:
    seed = 63  # a short game
    mine = score_game(seed, actions_of(seed), remembered)
    theirs = l1_score_game(seed, actions_of(seed), remembered)
    for a, b in zip(mine, theirs.stages, strict=True):
        assert (a.floor, a.l1, a.cards) == (b.floor, b.l1, b.cards)


def test_at_the_deal_the_three_agree() -> None:
    losses = score_position(new_game(2026), None, [])
    assert losses.cards == 6 * 45
    for bits in losses.bits:
        assert math.isclose(bits, 270 * math.log2(5), rel_tol=1e-12)


def test_b2s_loss_is_its_exact_beliefs() -> None:
    seed, played = 22, 60
    state, last = new_game(seed), None
    events: list[Event] = []
    for data in actions_of(seed)[:played]:
        state, records = apply(state, action_from_data(data))
        last = latest_event(records, last)
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
    public = deduce(project(state, 0, last), events, use_hand=False)
    expected, cards = 0.0, 0
    for seat in SEATS:
        belief = layer2(project(state, seat, last), events)
        for other in SEATS:
            for card in state.hands[other]:
                if other != seat and public.known(card) is None:
                    expected -= math.log2(belief.p(card, other))
                    cards += 1
    losses = score_position(state, last, events)
    assert losses.cards == cards
    assert math.isclose(losses.b2, expected, rel_tol=1e-9)
    assert losses.b2 < losses.floor


def test_summaries_are_ratios_of_totals() -> None:
    a = (Losses(10.0, 9.0, 7.0, 5), Losses(), Losses())
    b = (Losses(), Losses(30.0, 27.0, 22.0, 15), Losses())
    s = summarize([a, b])
    assert (s.games, s.cards, s.stage_cards) == (2, 20, (5, 15, 0))
    assert s.loss == pytest.approx((2.0, 1.8, 1.45))
    assert s.gains["hand sizes"].gain == pytest.approx(0.2)
    assert s.gains["whole deals"].gain == pytest.approx(0.35)
    assert s.gains["both"].gain == pytest.approx(0.55)
    assert s.gains["whole deals"].stages == (pytest.approx(0.4), pytest.approx(1 / 3), None)
    assert s.hand_size_share == pytest.approx(4 / 11)
    same = summarize([a, a, a])
    assert same.gains["both"].interval == pytest.approx((0.6, 0.6))
    assert same.share_interval == pytest.approx((1 / 3, 1 / 3))
    nothing = summarize([(Losses(1.0, 1.0, 1.0, 1), Losses(), Losses())])
    assert nothing.hand_size_share is None
    assert nothing.share_interval is None
    with pytest.raises(ValueError, match="nothing"):
        summarize([])


def test_every_bots_games_can_be_scored(monkeypatch: pytest.MonkeyPatch) -> None:
    """The three bots' games, played with their memory and scored with it (the scoring itself
    is stubbed: whole B1 and B2 games take a while)."""
    seen: list[tuple[int, int | None]] = []

    def stub(seed: int, actions: list[object], remembered: int | None) -> tuple[Losses, ...]:
        seen.append((len(actions), remembered))
        return (Losses(),)

    monkeypatch.setattr("fish_research.b2score.score_game", stub)
    for bot in ("b0", "b1", "b2"):
        play_and_score(bot, FULL, 3)
    assert [remembered for _, remembered in seen] == [None] * 3
    assert len({n for n, _ in seen}) == 3  # three different games


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_scoring_script_does_not_depend_on_the_number_of_workers(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    script = load("b2_score")
    files = [tmp_path / "one.json", tmp_path / "two.json"]
    for workers, out in zip(("1", "2"), files, strict=True):
        args = ["--b0", "1", "--b1", "0", "--b2", "0", "--first-seed", "63"]
        assert script.main([*args, "--workers", workers, "--json", str(out)]) == 0
    printed = capsys.readouterr()
    assert "| 1 B0 |" in printed.out
    assert "| B0 | whole deals |" in printed.out
    assert "b0: 1 of 1 games" in printed.err
    first, second = (json.loads(f.read_text(encoding="utf-8")) for f in files)
    assert first == second
    assert set(first["runs"]) == {"B0"}


def test_the_timing_script_times_and_checks(tmp_path: Path) -> None:
    out = tmp_path / "times.json"
    assert load("time_layer2").main(["--games", "1", "--every", "150", "--json", str(out)]) == 0
    rows = json.loads(out.read_text(encoding="utf-8"))["rows"]
    assert {(r["view"], r["memory"], r["what"]) for r in rows} == {
        (view, memory, what)
        for view in ("seat", "public")
        for memory in ("full", "last-8")
        for step in ("layer 1", "count", "prototype", "deals", "draw")
        for what in (step, f"{step}, at the deal")
    }
    assert all(0 < r["median_ms"] <= r["max_ms"] for r in rows)
