"""The same bots from the same deals on the website and in the environment (MMA10;
docs/platforms.md §5).

The website games run the server's own game (``fish_server.game.Game``) with a bot in every seat
and a clock that jumps to whatever is due next, so its windows, races, waits and dropped decisions
are the real ones. The bots' waits come from the study's delay table, the pilot's response times.
Every game is read back through the rules engine, and at each point every seat's own memory is
asked which sets it could prove.

    uv run python scripts/platforms.py --json platforms.json

The same on every machine and for any ``--workers``. About 20 minutes on ten cores.
"""

import argparse
import json
import math
import os
import uuid
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import numpy as np
from numpy.typing import NDArray

from fish_agents.b1 import B1_VERSION, b1, certain_calls
from fish_agents.b2 import B2_VERSION, b2
from fish_agents.delays import load
from fish_agents.memory import FULL, Memory, MemorySetting, Remembering
from fish_agents.play import play_game
from fish_rules.cards import SEATS, Seat, SetId, team_of
from fish_rules.codec import action_from_data
from fish_rules.engine import apply
from fish_rules.events import (
    Action,
    Ask,
    AskEvent,
    CallEvent,
    ChoiceEvent,
    CloseWindow,
    Declare,
    Event,
)
from fish_rules.priority import first_in_priority, priority_order
from fish_rules.rng import SplitMix64
from fish_rules.state import CallSource, Outcome, Phase, new_game
from fish_rules.view import PlayerView, latest_event, project
from fish_server.game import Game

FIRST_SEED = 17_000_000_000
TABLE = "pilot-2026-12-v1"
LAST_8 = MemorySetting.last_k(8)
RESAMPLES = 10_000

B1_FULL = (B1_VERSION, FULL)
B2_FULL = (B2_VERSION, FULL)
B1_LAST_8 = (B1_VERSION, LAST_8)
type Kind = tuple[str, MemorySetting]

TABLES: Mapping[str, tuple[tuple[Kind, Kind], float]] = {
    "six B1s, full memory": ((B1_FULL, B1_FULL), 1),
    "six B2s, full memory": ((B2_FULL, B2_FULL), 0.5),
    "three B2s against three B1s, full memory": ((B2_FULL, B1_FULL), 2),
    "six B1s, last 8 events": ((B1_LAST_8, B1_LAST_8), 0.5),
}
"""Who plays, team by team, and games as a multiple of ``--games``. Where the teams differ, each
deal is played twice, with the teams swapped."""


class Bots:
    """Six bots as the website's one: each call goes to the bot in that seat."""

    def __init__(self, kinds: tuple[Kind, Kind]) -> None:
        make = {B1_VERSION: b1, B2_VERSION: b2}
        self.teams: list[Remembering] = [make[name](memory) for name, memory in kinds]

    def observe(self, view: PlayerView) -> None:
        self.teams[team_of(view.seat)].observe(view)

    def act(self, view: PlayerView, rng: SplitMix64) -> int:
        return self.teams[team_of(view.seat)].act(view, rng)

    def memory(self, seat: Seat) -> Memory:
        return self.teams[team_of(seat)].memory(seat)


class Nobody(frozenset[Seat]):
    """No seat is a person's, but the table is not to stop for want of people (D97)."""

    def __bool__(self) -> bool:
        return True


class BotGame(Game):
    """The website's game with a bot in every seat from the deal."""

    def __init__(self, seed: int, bots: Bots) -> None:
        super().__init__(uuid.UUID(int=0), seed, [uuid.UUID(int=n) for n in range(6)], load(TABLE))
        for seat in SEATS:
            self.table.connect(seat, 0)
        self.table.people = self._people = Nobody()
        self.table._turn_at = None  # pyright: ignore[reportPrivateUsage]
        self._bot = cast("Remembering", bots)
        self._after(0, changed=True, connected=set())

    def play(self) -> list[Action]:
        while (due := self.next_wake()) is not None:
            self.wake(due)
        assert self.table.state.phase is Phase.OVER
        return [entry.action for entry in self.table.entries]


@dataclass(frozen=True, slots=True)
class Played:
    """What one game showed."""

    finished: bool
    winner: int | None
    asks: int
    calls: int
    """Calls somebody chose to make: not those of run-out, or of a turn with no ask."""
    wrong: int
    late: tuple[int, ...]
    """For each such call, how many asks were made after somebody could first prove its set."""
    own: int
    """Asks by a player who could prove a set."""
    anyone: int
    """Asks made while anybody could prove a set."""
    races: int
    """Windows when more than one player could prove a set."""
    pressed: int
    """Of those, windows more than one player declared in."""
    upset: int
    """Of those, windows whose caller is not the one priority picks from all who could."""
    events: tuple[tuple[object, ...], ...]


def read(seed: int, actions: Sequence[Action], kinds: tuple[Kind, Kind]) -> Played:
    """``actions`` through the rules engine, with each seat's memory."""
    state, last = new_game(seed), None
    minds = [Memory(seat, kinds[team_of(seat)][1]) for seat in SEATS]
    provable: list[list[SetId]] = [[] for _ in SEATS]
    since: dict[SetId, int] = {}
    count = dict.fromkeys(("calls", "wrong", "own", "anyone", "races", "pressed", "upset"), 0)
    late: list[int] = []
    events: list[tuple[object, ...]] = []
    declared, stale = 0, True

    def look(last: Event | None) -> None:
        for seat, mind in enumerate(minds):
            mind.observe(project(state, seat, last))
            provable[seat] = certain_calls(seat, mind.deduction, state.scored_by)
        now = {s for sets in provable for s in sets}
        for set_id in [s for s in since if s not in now]:
            del since[set_id]
        for set_id in now:
            since.setdefault(set_id, state.asks)

    for action in actions:
        if stale:
            look(last)
            stale = False
        able = [seat for seat in SEATS if provable[seat]]
        if isinstance(action, Ask):
            count["own"] += action.seat in able
            count["anyone"] += bool(able)
        declared += isinstance(action, Declare)
        if isinstance(action, CloseWindow) and state.window is not None:
            if declared and len(able) > 1:
                pick = first_in_priority(priority_order(seed, state.window.index), able)
                called = first_in_priority(
                    priority_order(seed, state.window.index),
                    [s for s in SEATS if state.window.declared[s] is not None],
                )
                count["races"] += 1
                count["pressed"] += declared > 1
                count["upset"] += pick != called
            declared = 0
        state, records = apply(state, action)
        last = latest_event(records, last)
        for record in records:
            if isinstance(record, CallEvent):
                events.append(("call", record.caller, record.set_id))
                if record.source is CallSource.WINDOW:
                    count["calls"] += 1
                    count["wrong"] += not record.correct
                    late.append(state.asks - since[record.set_id])
            elif isinstance(record, AskEvent):
                events.append(("ask", record.asker, record.target, record.card))
            elif isinstance(record, ChoiceEvent):
                events.append(("choice", *map(str, (record,))))
            else:
                continue
            stale = True
    assert state.phase is Phase.OVER
    finished = state.outcome is Outcome.FINISHED
    winner = state.winner() if finished else None
    return Played(finished, winner, state.asks, late=tuple(late), events=tuple(events), **count)


def pair(task: tuple[str, int, bool]) -> tuple[str, bool, Played, Played]:
    """One deal on the website and in the environment."""
    name, seed, swapped = task
    kinds = TABLES[name][0]
    if swapped:
        kinds = (kinds[1], kinds[0])
    website = BotGame(seed, Bots(kinds)).play()
    bots = Bots(kinds)
    record = play_game([bots.teams[team_of(seat)] for seat in SEATS], seed)
    data = cast("list[Mapping[str, object]]", record["actions"])
    environment = [action_from_data(action) for action in data]
    return name, swapped, read(seed, website, kinds), read(seed, environment, kinds)


type Floats = NDArray[np.float64]


def interval(top: Sequence[float], bottom: Sequence[float]) -> list[float]:
    """Total of ``top`` over total of ``bottom``, with its 95% interval, resampling deals."""
    a, b = np.array(top, dtype=np.float64), np.array(bottom, dtype=np.float64)
    if not b.sum():
        return []
    picks = np.random.default_rng(0).integers(len(a), size=(RESAMPLES, len(a)))
    with np.errstate(invalid="ignore"):
        ratios: Floats = a[picks].sum(axis=1) / b[picks].sum(axis=1)
    low, high = np.nanpercentile(ratios, [2.5, 97.5])
    return [round(float(x), 3) for x in (a.sum() / b.sum(), low, high)]


def platform(games: Sequence[Played]) -> dict[str, object]:
    late = [n for game in games for n in game.late]
    ones = [1.0] * len(games)
    return {
        "finished": interval([g.finished for g in games], ones),
        "asks a game": interval([g.asks for g in games], ones),
        "calls chosen": sum(g.calls for g in games),
        "of them wrong": sum(g.wrong for g in games),
        "asks before a provable set is called: mean": round(float(np.mean(late)), 2),
        "the same: none, one, two or more": [
            round(float(np.mean([low <= n <= high for n in late])), 3)
            for low, high in ((0, 0), (1, 1), (2, math.inf))
        ],
        "asks by a player who could prove a set": interval(
            [g.own for g in games], [g.asks for g in games]
        ),
        "asks while anybody could": interval([g.anyone for g in games], [g.asks for g in games]),
        "windows more than one could call in, of all": interval(
            [g.races for g in games], [g.calls for g in games]
        ),
        "of them: more than one pressed": interval(
            [g.pressed for g in games], [g.races for g in games]
        ),
        "of them: priority among all who could picks another": interval(
            [g.upset for g in games], [g.races for g in games]
        ),
    }


def together(web: Played, env: Played) -> int:
    """How many events two games of one deal share before they part."""
    pairs = zip(web.events, env.events, strict=False)
    return next(
        (n for n, (a, b) in enumerate(pairs) if a != b), min(len(web.events), len(env.events))
    )


def summary(name: str, rows: Sequence[tuple[bool, Played, Played]]) -> dict[str, object]:
    web, env = [r[1] for r in rows], [r[2] for r in rows]
    both = [(w, e) for w, e in zip(web, env, strict=True) if w.finished and e.finished]
    out: dict[str, object] = {
        "games on each": len(rows),
        "website": platform(web),
        "environment": platform(env),
        "events before the pair parts, median": float(
            np.median([together(w, e) for w, e in zip(web, env, strict=True)])
        ),
        "pairs that never part": sum(w.events == e.events for w, e in zip(web, env, strict=True)),
        "pairs with the same winner": interval(
            [w.winner == e.winner for w, e in both], [1.0] * len(both)
        ),
    }
    teams = TABLES[name][0]
    if teams[0] != teams[1]:

        def wins(games: Sequence[Played]) -> list[float]:
            return [float(g.winner == int(row[0])) for g, row in zip(games, rows, strict=True)]

        def by_deal(values: Sequence[float]) -> list[float]:
            return [a + b for a, b in zip(values[::2], values[1::2], strict=True)]

        won = {"website": wins(web), "environment": wins(env)}
        done = {"website": web, "environment": env}
        out["finished games B2 won"] = {
            where: interval(by_deal(won[where]), by_deal([float(g.finished) for g in done[where]]))
            for where in won
        }
        gap = [a - b for a, b in zip(won["website"], won["environment"], strict=True)]
        out["B2's wins on the website less in the environment"] = interval(
            by_deal(gap), [2.0] * (len(rows) // 2)
        )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=400)
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    tasks: list[tuple[str, int, bool]] = []
    for name, (teams, times) in TABLES.items():
        sides = (False, True) if teams[0] != teams[1] else (False,)
        deals = round(args.games * times) // len(sides)
        tasks += [(name, FIRST_SEED + n, side) for n in range(deals) for side in sides]
    rows: dict[str, list[tuple[bool, Played, Played]]] = {name: [] for name in TABLES}
    with ProcessPoolExecutor(args.workers) as pool:
        for n, (name, swapped, web, env) in enumerate(pool.map(pair, tasks), 1):
            rows[name].append((swapped, web, env))
            if n % 20 == 0:
                print(f"{n} of {len(tasks)} pairs", flush=True)
    result = {name: summary(name, some) for name, some in rows.items()}
    print(json.dumps(result, indent=2))
    if args.json:
        args.json.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
