"""Random runs of the real game server, for the model in ``languages/tla`` to follow (LG9).

    uv run python scripts/server_runs.py /tmp/runs.ndjson --runs 2000

Each run is one table of six on the server's own code: the hub, the game, the table, the rules
engine and the bots, with a made-up clock and no sockets or database. Pages open and close (a
second page before the first has gone, too), players send moves, presses and nonsense, inputs
wait in the queue, and the loop comes to its timers exactly on time, a microsecond either side,
or late, as a busy server would.

After every step of the loop, and every small step inside one, what the model calls the state is
written down: the phase, who holds each seat, who is connected, the timers running, the inputs
waiting, what each page shows, and what the bots wait to do. ``languages/tla/Trace.tla`` then
checks that each step is one the model allows. The cards are used to play, and not written.

Players here may peek at the cards, so that games reach run-out and every kind of ending. In some
runs the bots decide to press Call often and at random, where B1 would wait for a proof: when a
press may land is what is being checked, and B1 seldom presses.
"""

import argparse
import json
import uuid
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path
from random import Random
from typing import Any, Final

from fish_agents.b1 import would_call
from fish_rules.action_index import NUM_ACTIONS, encode
from fish_rules.cards import SEATS, Seat, set_cards, team_of, team_seats
from fish_rules.events import Action, Ask, Assign
from fish_rules.state import CallSource, Phase
from fish_server import game as game_module
from fish_server.game import Game
from fish_server.hub import Connection, Hub, Running
from fish_server.lobby import Player
from fish_server.protocol import update

LONGEST: Final = 600
"""Steps after which a run stops, over or not."""

WAITING: Final = 8
"""Players do nothing more while this many inputs wait."""

type Row = dict[str, Any]


@dataclass
class Page:
    """One open page: its connection, and the last thing it was sent that it would show."""

    connection: Connection
    shows: str = "blank"
    sent: object = None

    def read(self, now: int) -> None:
        queue = self.connection.queue
        while not queue.empty():
            text = queue.get_nowait()
            if text is None:
                continue
            message = json.loads(text)
            if message["type"] == "lobby":
                self.shows = "lobby"
            elif message["type"] == "update":
                self.shows = "update"
                self.sent = shown(message, now)


def shown(message: Row, now: int) -> tuple[Row, list[tuple[str, int]]]:
    """What an update shows, with each timer as the moment it runs out."""
    timers = [(t["name"], (now + t["ms_left"] * 1000) // 1000) for t in message["timers"]]
    return {k: v for k, v in message.items() if k != "timers"}, timers


def alike(a: Any, b: Any) -> bool:
    """The same, but for a millisecond's rounding in a timer."""
    return (
        a[0] == b[0]
        and [name for name, _ in a[1]] == [name for name, _ in b[1]]
        and all(abs(x[1] - y[1]) <= 1 for x, y in zip(a[1], b[1], strict=True))
    )


async def _never(_: str) -> None: ...
async def _shut() -> None: ...


@dataclass
class Style:
    """How the players of one run behave."""

    wander: float
    """How often a page opens or closes between steps."""
    prompt: float
    """How often someone who may move does, between steps."""
    call: float
    peek: float
    """How often an ask is one that will succeed, and a call one that is right."""
    nonsense: float
    eager: float
    """How often a bot decides to press; 0 leaves it to B1."""

    @classmethod
    def draw(cls, rng: Random) -> Style:
        return cls(
            wander=rng.choice([0.0, 0.05, 0.3]), prompt=rng.choice([0.1, 0.5, 0.9]),
            call=rng.choice([0.02, 0.1, 0.4]), peek=rng.choice([0.2, 0.7, 0.97]),
            nonsense=rng.choice([0.0, 0.1]), eager=rng.choice([0.0, 0.0, 0.5]),
        )  # fmt: skip


@dataclass
class Run:
    rng: Random
    style: Style
    now: int = 0
    rows: list[Row] = field(default_factory=list[Row])
    pages: dict[Seat, Page] = field(default_factory=dict[Seat, Page])
    older: list[tuple[Seat, Page]] = field(default_factory=list[tuple[Seat, Page]])
    head: list[Any] = field(default_factory=list[Any])
    """The input being handled, which the model keeps in its queue until it is applied."""
    step: str = "idle"

    def __post_init__(self) -> None:
        rng = self.rng
        ids = [uuid.UUID(int=rng.getrandbits(128)) for _ in SEATS]
        self.players = tuple(Player(i, cohort=False) for i in ids)
        self.game = Game(uuid.UUID(int=rng.getrandbits(128)), rng.getrandbits(64), ids)
        self.hub = Hub(_no_engine, "runs")
        self.table = self.game.table
        for seat in SEATS:
            if rng.random() < 0.8:
                self.pages[seat] = page = Page(self._connection(seat))
                self.hub.connections[self.players[seat].id] = page.connection
        self.running = Running(self.hub, self.game, self.players, 0)
        vars(self.running)["now"] = lambda: self.now
        for player in self.players:
            self.hub.games[player.id] = self.running
        self.began = (0, 0)
        self._watch()
        decide = self._would_call if self.style.eager else would_call
        setattr(game_module, "would_call", decide)  # noqa: B010

    def _would_call(self, *_: object) -> int | None:
        sets = self.table.state.sets_in_play()
        must = not any(isinstance(a, Ask) for s in SEATS for a in self.table.actions(s))
        return self.rng.choice(sets) if must or self.rng.random() < self.style.eager else None

    def _connection(self, seat: Seat) -> Connection:
        return Connection(self.players[seat], _never, _shut)

    # ------------------------------------------------------------ watching the small steps

    def _watch(self) -> None:
        """Write a row after each small step inside the loop's own calls."""
        game, table = self.game, self.table

        def after(owner: object, name: str, then: Callable[..., None]) -> None:
            inner = getattr(owner, name)

            def wrapped(*args: Any, **kwargs: Any) -> Any:
                out = inner(*args, **kwargs)
                then(*args, **kwargs)
                return out

            vars_of(owner)[name] = wrapped

        def applied(_action: Action, cause: Row, _at: int) -> None:
            if "timer" in cause:
                self.write("Timer")

        def bot(seat: Seat, *_args: Any, **_kwargs: Any) -> None:
            if self.step == "wake":
                self.write("BotMoves", seat)

        def pressed(seat: Seat, *_args: Any, **_kwargs: Any) -> None:
            if self.step == "wake":
                self.write("BotPresses", seat)

        def waited(seat: Seat, _delay: int, *, dropped: bool, now: int) -> None:
            if self.step == "wake" and dropped:
                self.write("BotPresses", seat)

        after(table, "_apply", applied)
        after(table, "_hand_over", lambda *_: self.write("Timer"))
        after(table, "act", bot)
        after(table, "press", pressed)
        after(table, "bot_waited", waited)
        send = game._after  # pyright: ignore[reportPrivateUsage]

        def before_sending(now: int, **kwargs: Any) -> Any:
            kind = "Handle" if self.step == "handle" else "Woken"
            self.step, self.head = "send", []
            self.write(kind)
            return send(now, **kwargs)

        vars(game)["_after"] = before_sending

    # ------------------------------------------------------------ the state, as the model has it

    def write(self, kind: str, seat: Seat | None = None) -> None:
        game, table, state = self.game, self.table, self.table.state
        window, choice, call = state.window, state.choice, state.call
        phase = state.phase
        members = team_seats(choice.team) if choice is not None else ()
        votes = dict(zip(members, choice.votes, strict=True)) if choice is not None else {}
        runout = phase is Phase.RUNOUT or (call is not None and call.source is CallSource.RUNOUT)
        caller = call.caller if call is not None else None
        if choice is not None and choice.chooser is not None:
            caller = choice.chooser
        entries = table.entries
        queue = [*self.head, *(named(e) for e in _peek(self.running))]
        self.rows.append({
            "kind": kind, "seat": 0 if seat is None else seat + 1,
            "phase": str(phase), "current": 0 if state.current is None else state.current + 1,
            "caller": 0 if caller is None else caller + 1,
            "team": choice.team if phase is Phase.VOTE and choice is not None else -1,
            "holding": -1 if not runout or state.current is None else team_of(state.current),
            "declared": [int(window is not None and window.declared[s] is not None) for s in SEATS],
            "voted": [int(phase is Phase.VOTE and votes.get(s) is not None) for s in SEATS],
            "people": seats(table.people), "conn": seats(s for s in SEATS if table.connected(s)),
            "phaseT": table.phase_deadline() is not None,
            "turnT": table.turn_deadline() is not None,
            "awayT": [s in table._away for s in SEATS],  # pyright: ignore[reportPrivateUsage]
            "page": [self.shows(s) for s in SEATS],
            "queue": [] if game.ended else queue,
            "step": self.step, "held": seats(game._people),  # pyright: ignore[reportPrivateUsage]
            "moved": len(entries) > self.began[0], "event": state.events > self.began[1],
            "canAsk": phase is not Phase.TURN or state.current is None
            or any(isinstance(a, Ask) for a in table.actions(state.current)),
            "wait": seats(game._bot_due), "press": seats(game._press_due),  # pyright: ignore[reportPrivateUsage]
            "ended": game.ended,
        })  # fmt: skip

    def shows(self, seat: Seat) -> str:
        page = self.pages.get(seat)
        if page is None:
            return "none"
        if page.shows != "update":
            return page.shows
        table = self.table
        would, _ = shown(json.loads(update(table, seat, self.now).model_dump_json()), self.now)
        timers = [d for d in (table.phase_deadline(), ("turn", table.turn_deadline())) if d]
        ends = [(name, at // 1000) for name, at in timers if at is not None]
        return "current" if alike(page.sent, (would, ends)) else "old"

    def read(self) -> None:
        for page in self.pages.values():
            page.read(self.now)

    # ------------------------------------------------------------ what players do

    def open(self, seat: Seat) -> None:
        old = self.pages.get(seat)
        if old is not None:
            self.older.append((seat, old))
        self.pages[seat] = page = Page(self._connection(seat))
        self.hub.connect(page.connection)
        self.read()
        self.write("Open", seat)

    def close(self, seat: Seat) -> None:
        page = self.pages.pop(seat)
        self.hub.disconnect(page.connection)
        self.write("Close", seat)

    def close_older(self) -> None:
        """An older page's connection ends at last. Nothing must come of it."""
        _, page = self.older.pop()
        self.hub.disconnect(page.connection)
        self.write("Nothing")

    def send(self, seat: Seat, message: Row) -> None:
        page = self.pages.get(seat)
        if page is None or self.game.seat_of(self.players[seat].id) is None:
            return
        call = self.hub.receive(page.connection, json.dumps(message))
        try:
            call.send(None)
        except StopIteration:
            pass
        else:
            raise AssertionError("the hub waited for something")
        self.write("Arrive", seat)

    def choice_of(self, seat: Seat) -> Row:
        """A message ``seat`` might send now."""
        rng, table, state, style = self.rng, self.table, self.table.state, self.style
        if rng.random() < style.nonsense:
            return rng.choice([
                {"type": "act", "index": rng.randrange(NUM_ACTIONS)},
                {"type": "press", "set_id": rng.randrange(9), "seen": None},
                {"type": "press", "set_id": 99, "seen": None},
                {"type": "what"},
            ])  # fmt: skip
        actions = table.actions(seat)
        if not actions or (state.phase is Phase.TURN and rng.random() < style.call):
            us = team_seats(team_of(seat))
            mine = [
                s for s in state.sets_in_play() if all(state.holder(c) in us for c in set_cards(s))
            ]
            sets = mine if mine and rng.random() < style.peek else state.sets_in_play()
            seen = state.events - 1 if state.events else None
            return {"type": "press", "set_id": rng.choice(sets or (0,)), "seen": seen}
        good = [a for a in actions if self._works(a)]
        return {"type": "act", "index": encode(rng.choice(
            good if good and rng.random() < style.peek else actions))}  # fmt: skip

    def _works(self, action: Action) -> bool:
        state = self.table.state
        if isinstance(action, Ask):
            return state.holder(action.card) == action.target
        if isinstance(action, Assign) and state.call is not None:
            cards = set_cards(state.call.set_id)
            return all(state.holder(c) == h for c, h in zip(cards, action.holders, strict=True))
        return False

    # ------------------------------------------------------------ the loop

    def loop(self) -> None:
        """One step of ``Running.run``: the next input, or a wake-up if none is waiting."""
        game, running = self.game, self.running
        due = game.next_wake()
        self.began = (len(self.table.entries), self.table.state.events)
        late = due is not None and due <= self.now
        if running.inputs.empty() or (late and self.rng.random() < 0.1):
            self.step = "wake"
            self.write("Begin")
            outs = game.wake(self.now)
        else:
            self.head = [named(running.inputs._queue[0])]  # type: ignore[attr-defined]
            event = running.inputs.get_nowait()
            assert event is not None
            self.step = "handle"
            self.write("Begin")
            outs = game.handle(event, self.now)
        running._do(outs)  # pyright: ignore[reportPrivateUsage]
        self.read()
        self.step = "idle"
        self.began = (len(self.table.entries), self.table.state.events)
        self.write("Send")

    def pass_time(self) -> None:
        rng, due = self.rng, self.game.next_wake()
        kind = rng.random()
        if due is None or kind < 0.3:
            self.now += rng.randrange(50_000)
        elif kind < 0.8:
            self.now = max(self.now, due + rng.choice([0, 0, -1, 1]))
        else:
            self.now = max(self.now, due) + rng.randrange(20_000_000)

    def play(self) -> list[Row]:
        rng, style = self.rng, self.style
        self.write("Start")
        while len(self.rows) < LONGEST and not self.game.ended:
            for seat in rng.sample(SEATS, len(SEATS)):
                if self.running.inputs.qsize() >= WAITING:
                    break
                if rng.random() < style.wander:
                    if seat in self.pages and rng.random() < 0.6:
                        self.close(seat)
                    else:
                        self.open(seat)
                elif rng.random() < (style.prompt if self.table.actions(seat) else 0.03):
                    for _ in range(rng.choice([1, 1, 1, 2])):
                        self.send(seat, self.choice_of(seat))
            if self.older and rng.random() < 0.5:
                self.close_older()
            if self.running.inputs.empty() or rng.random() < 0.3:
                self.pass_time()
            self.loop()
        for seat in rng.sample(SEATS, 2):
            self.open(seat)
        return self.rows


def _no_engine() -> Any:
    raise AssertionError("a run touches no database")


def vars_of(owner: object) -> dict[str, Any]:
    return vars(owner)


def seats(some: Any) -> list[int]:
    return sorted(s + 1 for s in some)


def named(event: object) -> list[Any]:
    kinds = {"Connected": "connected", "Disconnected": "gone"}
    seat: Seat = getattr(event, "seat")  # noqa: B009
    return [kinds.get(type(event).__name__, "input"), seat + 1]


def _peek(running: Running) -> list[object]:
    return list(running.inputs._queue)  # type: ignore[attr-defined]


def main() -> None:
    parser = argparse.ArgumentParser(description="Random runs of the real game server.")
    parser.add_argument("out", type=Path)
    parser.add_argument("--runs", type=int, default=200)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    seen: Counter[str] = Counter()
    ends: Counter[str] = Counter()
    with args.out.open("w", encoding="utf-8") as file:
        for n in range(args.runs):
            rng = Random(f"{args.seed}/{n}")
            run = Run(rng, Style.draw(rng))
            rows = run.play()
            file.write(json.dumps(rows, separators=(",", ":")) + "\n")
            for a, b in pairwise(rows):
                same = a["phase"] == b["phase"]
                seen[b["kind"] + ("" if same else f": {a['phase']} to {b['phase']}")] += 1
            outcome = run.table.state.outcome
            ends[str(outcome or ("nobody left" if run.game.ended else "stopped"))] += 1
    print(f"{args.runs} runs, {seen.total():,} steps; ended: {dict(ends)}")
    for kind, times in sorted(seen.items()):
        print(f"  {kind}: {times:,}")


if __name__ == "__main__":
    main()
