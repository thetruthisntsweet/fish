"""Layer 1 and Layer 2 against a page of rules in Clingo (LG2; docs/rules-page.md).

``vectors/rules_page.json`` holds positions from bot games with the answers of
``languages/asp/where.lp``: for each card, every seat that some deal fitting what the player has
seen gives it, and where at most 100,000 deals fit, how many. The page is given the events as they
happened and nothing Layer 1 works out. ``scripts/asp_cases.py keep`` made the file; the full
comparison, at 12,000 positions, needs Clingo and is run by hand (``languages/asp/README.md``).
"""

import json
from functools import cache
from pathlib import Path
from typing import Any, Final

import pytest

from fish_agents.layer2 import count_deals
from fish_agents.memory import FULL
from fish_research.synthetic import Player, play, read_record
from fish_rules.cards import CARDS, SEATS
from fish_rules.deduce.solve import deduce
from fish_rules.engine import apply
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.playout import random_game
from fish_rules.state import State, new_game
from fish_rules.view import latest_event, project

POSITIONS: Final[list[dict[str, Any]]] = json.loads(
    (Path(__file__).parent / "vectors" / "rules_page.json").read_text(encoding="utf-8")
)
PLAYERS: Final = {"B0": Player("b0-v1"), "B1": Player("b1-v1", FULL)}


@cache
def moments(who: str, seed: int) -> list[tuple[State, tuple[Event, ...]]]:
    """One game played again: the state after every event, and the events so far."""
    if who == "random":
        actions = tuple(random_game(seed, seed + 1))
    else:
        actions = read_record(play([PLAYERS[who]] * len(SEATS), seed)).actions
    state, last, events = new_game(seed), None, list[Event]()
    out: list[tuple[State, tuple[Event, ...]]] = [(state, ())]
    for action in actions:
        state, records = apply(state, action)
        last = latest_event(records, last)
        new = [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
        if new:
            events += new
            out.append((state, tuple(events)))
    return out


@pytest.mark.parametrize("row", POSITIONS, ids=lambda r: f"{r['who']}-{r['seed']}-{r['event']}")
def test_layer_1_names_the_seats_the_rules_allow(row: dict[str, Any]) -> None:
    state, events = moments(row["who"], row["seed"])[row["event"]]
    seat, memory = row["seat"], row["memory"]
    kept = events if memory is None else events[max(0, len(events) - memory) :]
    view = project(state, 0 if seat is None else seat, events[-1] if events else None)
    found = deduce(view, kept, use_hand=seat is not None)
    assert {str(c): list(found.possible(c)) for c in CARDS if found.possible(c)} == row["seats"]
    if row["deals"] is not None:
        assert count_deals(found.constraints) == row["deals"]


def test_the_positions_are_of_every_kind() -> None:
    assert {row["who"] for row in POSITIONS} == {"random", "B0", "B1"}
    assert {(row["seat"] is None, row["memory"]) for row in POSITIONS} == {
        (public, memory) for public in (True, False) for memory in (None, 8, 0)
    }
    assert sum(row["deals"] is not None for row in POSITIONS) >= 5


def test_the_rules_printed_in_the_page_are_the_ones_that_were_run() -> None:
    top = Path(__file__).parents[3]
    program = (top / "languages" / "asp" / "where.lp").read_text(encoding="utf-8")
    page = (top / "docs" / "rules-page.md").read_text(encoding="utf-8")
    rules = program[program.index("seat(0..5).") : program.index("#show.")].strip()
    assert f"```\n{rules}\n```" in page
