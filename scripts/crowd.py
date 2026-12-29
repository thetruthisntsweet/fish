"""A crowd of made-up players for the real server, on this machine only (LG14; docs/server.md).

    set -a; source .env; set +a
    uv run python scripts/crowd.py calm --players 60 --elixir elixir

It makes an empty database beside the test databases, starts the server as its own program, as on
Render, and gives each player an account. The players are Elixir processes
(``languages/elixir``): they connect over real WebSockets, join the queue and play at random. When
they have gone home the server is stopped, and what is stored is checked:

- every game has an ending, and ``fish_server.integrity`` passes;
- every game the rules ended exports as a corpus record, which replays to its own end;
- **what each player was shown is what was recorded**: every view a player was sent is a view of
  its seat at some point of the stored game, in order;
- a game that players saw end by the rules is not stored as abandoned;
- the server logged no error, and no player met a message it did not understand.

``calm``: nobody misbehaves. ``bad``: everyone has a bad connection. Tabs are killed, fall silent,
are opened twice, read slowly, send nonsense and leave the queue as a table forms (``person.ex``).
Then the players' own notes are held to the server's terms (R.8.4) as well:

- whoever opens Fish is shown a game, the lobby or a reason within 2 seconds;
- nobody is dealt into a game more than 2 seconds after they have gone;
- a seat goes to a bot for a lost connection only if its person really was away for 30 seconds, and
  for running out of time only if they were not there to move;
- nobody is shown the lobby while they are at a table;
- whoever stays away longer loses the seat, and is told so on coming back;
- whoever is there when a game ends sees it end;
- afterwards no game is running, no connection is left open, and a calm crowd plays as usual.

``killed``, ``stopped`` and ``cut``: the players behave, and the server has the bad day
(docs/server.md §6). A third of the way through, with games running:

- ``killed``: it dies at once, as in a crash, and is started again. Every game it held has to be
  ended ``abandoned`` by the sweep, some six minutes later.
- ``stopped``: it is told to stop, as by a deploy, and is started again. Every player has to see
  code 1012, and every game to be ended ``abandoned`` before it is gone.
- ``cut``: it cannot reach its database for ``--without`` seconds. After ten, no game may stop or
  lose a move. After more than its retries last, the games may stop, but none may be stored as
  finished with a move missing.

In all three, people come back and play on afterwards. The database is dropped at the end, unless
``--keep``. Nothing here can
reach another machine: the server listens on 127.0.0.1, and the players know no other address.
"""

import argparse
import contextlib
import hashlib
import itertools
import json
import math
import os
import re
import secrets
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Final

from sqlalchemy import Engine, create_engine, func, make_url, pool, select, text

from fish_agents.delays import UNIFORM
from fish_rules.codec import action_from_data
from fish_rules.corpus import read_corpus_record
from fish_rules.engine import replay
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent
from fish_rules.state import State, new_game
from fish_rules.view import project, view_to_data
from fish_server import db, integrity
from fish_server.consent import accept
from fish_server.corpus_export import export
from fish_server.deploy import run as deploy
from fish_server.settings import (
    ADMIN_DATABASE_URL_VAR,
    APP_PASSWORD_VAR,
    APP_USER_VAR,
    BOT_DELAYS_VAR,
    COHORT_SEED_VAR,
    database_url,
)
from fish_server.signin import player_for, start_session

REPO: Final = Path(__file__).resolve().parents[1]
ELIXIR: Final = REPO / "languages/elixir/crowd.exs"
COHORT_SEED: Final = 7
SLACK: Final = 500
"""Milliseconds either way by which a player's clock and the server's may see things differently."""
PROMPT: Final = 2000
"""Milliseconds within which whoever opens Fish has to be shown something, and whoever leaves has to
be out of the queue."""


@contextmanager
def database(keep: bool) -> Iterator[Engine]:
    """A new database and a login of its own, with the environment pointing at them."""
    root = os.environ.get("FISH_TEST_DATABASE_URL", "").strip()
    if not root:
        raise SystemExit("FISH_TEST_DATABASE_URL is not set: load .env first (docs/setup.md)")
    if make_url(root).host not in ("127.0.0.1", "localhost"):
        raise SystemExit("only a database on this machine will do")
    name = f"fish_crowd_{uuid.uuid4().hex[:8]}"
    admin = create_engine(root, isolation_level="AUTOCOMMIT", poolclass=pool.NullPool)
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    owner = make_url(root).set(database=name).render_as_string(hide_password=False)
    os.environ |= {
        ADMIN_DATABASE_URL_VAR: owner,
        APP_USER_VAR: name,
        APP_PASSWORD_VAR: secrets.token_urlsafe(24),
        BOT_DELAYS_VAR: UNIFORM,
        COHORT_SEED_VAR: str(COHORT_SEED),
    }
    for var in ("FISH_COLLECTION", "FISH_OPENS", "FISH_CLOSES", "FISH_CONSENT_VERSION"):
        os.environ.pop(var, None)
    engine = create_engine(owner, poolclass=pool.NullPool)
    try:
        if problems := deploy(REPO / "alembic.ini"):
            raise RuntimeError("; ".join(problems))
        yield engine
    finally:
        engine.dispose()
        if keep:
            print(f"kept: {name}")
        else:
            with admin.connect() as conn:
                conn.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
                conn.execute(text(f'DROP ROLE IF EXISTS "{name}"'))
        admin.dispose()


@dataclass(slots=True)
class Site:
    """The server, run as Render runs it (the Dockerfile's command), with its output kept."""

    port: int
    log: Path
    database: str | None = None
    """The owner's address of the database, if the server is to use another than this program."""
    code: str | None = None
    """Another copy of the server's source to run, before the installed one."""
    process: subprocess.Popen[bytes] | None = None

    def start(self) -> None:
        environment = dict(os.environ)
        if self.database is not None:
            environment[ADMIN_DATABASE_URL_VAR] = self.database
        if self.code is not None:
            environment["PYTHONPATH"] = self.code
        with self.log.open("ab") as out:
            self.process = subprocess.Popen(
                [
                    *(sys.executable, "-m", "uvicorn", "fish_server.app:app"),
                    *("--host", "127.0.0.1", "--port", str(self.port), "--no-access-log"),
                    *("--ws-ping-interval", "15", "--ws-ping-timeout", "20"),
                ],
                cwd=REPO,
                env=environment,
                stdout=out,
                stderr=out,
            )
        for _ in range(100):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health/db", timeout=2):
                    return
            except OSError, urllib.error.URLError:
                time.sleep(0.2)
        raise RuntimeError(f"the server did not start: {self.log.read_text()[-1000:]}")

    def stop(self, how: int = signal.SIGTERM) -> None:
        if self.process is not None:
            self.process.send_signal(how)
            self.process.wait(60)
            self.process = None

    def connections(self) -> int:
        """How many players' connections the server still holds: open (1), or left by the player and
        not yet closed here (8). 0 where the system does not say."""
        table = Path("/proc/net/tcp")
        if not table.exists():
            return 0
        rows = [line.split()[1:4] for line in table.read_text().splitlines()[1:]]
        mine = f":{self.port:04X}"
        return sum(here.endswith(mine) and state in ("01", "08") for here, _, state in rows)

    def errors(self) -> list[str]:
        """Lines the server logged as faults."""
        bad = re.compile(r"ERROR|CRITICAL|Traceback|Exception|WARNING")
        return [line for line in self.log.read_text().splitlines() if bad.search(line)]


class Relay:
    """Stands between the server and the database, and can be shut. Nothing else on the machine that
    uses the database notices."""

    def __init__(self, to: tuple[str, int]) -> None:
        self.to = to
        self.shut = threading.Event()
        self.open: set[socket.socket] = set()
        self.ears = socket.create_server(("127.0.0.1", 0))
        self.port = int(self.ears.getsockname()[1])
        threading.Thread(target=self._listen, daemon=True).start()

    def _listen(self) -> None:
        while True:
            here, _ = self.ears.accept()
            if self.shut.is_set():
                here.close()
                continue
            there = socket.create_connection(self.to)
            self.open |= {here, there}
            for a, b in ((here, there), (there, here)):
                threading.Thread(target=self._carry, args=(a, b), daemon=True).start()

    def _carry(self, a: socket.socket, b: socket.socket) -> None:
        with contextlib.suppress(OSError):
            while data := a.recv(65_536):
                b.sendall(data)
        for end in (a, b):
            self.open.discard(end)
            with contextlib.suppress(OSError):
                end.shutdown(socket.SHUT_RDWR)
            end.close()

    def cut(self, seconds: float) -> None:
        """No connection survives, and none is made, for this long."""
        self.shut.set()
        for end in list(self.open):
            with contextlib.suppress(OSError):
                end.shutdown(socket.SHUT_RDWR)
        time.sleep(seconds)
        self.shut.clear()


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def accounts(count: int, first: int = 0) -> tuple[list[uuid.UUID], list[str]]:
    """Players who have accepted the study information, and a session for each. Made straight in
    the database: signing in by email has tests of its own, and a limit an hour."""
    people: list[uuid.UUID] = []
    sessions: list[str] = []
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    n = first
    while len(people) < count:
        with engine.begin() as conn:
            player = player_for(conn, f"crowd{n}@example.org", cohort_seed=COHORT_SEED)
            n += 1
            cohort = conn.execute(
                select(db.players.c.cohort).where(db.players.c.player_id == player)
            ).scalar_one()
            if cohort:  # keep to one queue
                continue
            accept(conn, player, "v1.0", "v1.0")
            people.append(player)
            sessions.append(start_session(conn, player))
    engine.dispose()
    return people, sessions


@dataclass(slots=True)
class BadDay:
    """What happened to the server: when, until when, and the games it was holding."""

    what: str
    at: float = math.inf
    until: float = -math.inf
    held: set[uuid.UUID] = field(default_factory=set[uuid.UUID])
    unended: int = 0
    """Games without an ending once a server that was told to stop had gone."""

    def during(self, at: float) -> bool:
        return self.at - SLACK <= at <= self.until + PROMPT


def running(engine: Engine) -> set[uuid.UUID]:
    """The games without an ending."""
    with engine.connect() as conn:
        found = conn.execute(
            select(db.games.c.game_id)
            .outerjoin(db.game_endings, db.games.c.game_id == db.game_endings.c.game_id)
            .where(db.game_endings.c.game_id.is_(None))
        )
        return set(found.scalars())


# ---------------------------------------------------------------- the checks


def name(data: object) -> str:
    """``Notes.name`` in Elixir: a short hash of some JSON, whatever the order of its keys."""
    plain = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(plain.encode()).hexdigest()[:24]


@dataclass(frozen=True, slots=True)
class Stored:
    """A stored game: how it ended, and, for each seat's person, the name of the seat's view after
    every action, the deal first."""

    game: uuid.UUID
    completion: str | None
    began: float
    """When it started and when its last action was sent, in milliseconds since 1970."""
    ended: float
    handed: dict[uuid.UUID, tuple[float, str]]
    """Whose seat went to a bot, when and why."""
    seats: dict[uuid.UUID, list[str]]


def stored(engine: Engine) -> list[Stored]:
    """Every game in the database, oldest first, replayed from its actions."""
    out: list[Stored] = []
    with engine.connect() as conn:
        games = conn.execute(
            select(
                db.games.c.game_id,
                db.games.c.seed,
                db.game_endings.c.completion,
                db.games.c.started_at,
            )
            .outerjoin(db.game_endings, db.games.c.game_id == db.game_endings.c.game_id)
            .order_by(db.games.c.started_at)
        ).all()
        for game, seed, completion, started in games:
            rows = conn.execute(
                select(db.actions.c.action)
                .where(db.actions.c.game_id == game)
                .order_by(db.actions.c.seq)
            ).scalars()
            sitting = conn.execute(
                select(db.seats.c.seat, db.seats.c.player_id).where(db.seats.c.game_id == game)
            ).all()
            last: AskEvent | CallEvent | ChoiceEvent | None = None
            moments: list[tuple[State, AskEvent | CallEvent | ChoiceEvent | None]] = []
            moments.append((new_game(int(seed)), None))
            for after, records in replay(int(seed), map(action_from_data, rows)):
                for record in records:
                    if isinstance(record, AskEvent | CallEvent | ChoiceEvent):
                        last = record
                moments.append((after, last))
            views = {
                player: [name(view_to_data(project(s, seat, e))) for s, e in moments]
                for seat, player in sitting
            }
            began = started.timestamp() * 1000
            last_us = conn.execute(
                select(func.max(db.actions.c.sent_us)).where(db.actions.c.game_id == game)
            ).scalar_one()
            of: dict[int, uuid.UUID] = {row.seat: row.player_id for row in sitting}
            handed = {
                of[seat]: (began + at / 1000, data["reason"])
                for seat, at, data in conn.execute(
                    select(db.server_log.c.seat, db.server_log.c.at_us, db.server_log.c.data)
                    .where(db.server_log.c.game_id == game)
                    .where(db.server_log.c.type == "handover")
                )
            }
            ended = began + (last_us or 0) / 1000
            out.append(Stored(game, completion, began, ended, handed, views))
    return out


@dataclass(slots=True)
class Report:
    games: Counter[str] = field(default_factory=Counter[str])
    exported: int = 0
    shown: int = 0
    did: Counter[str] = field(default_factory=Counter[str])
    faults: list[str] = field(default_factory=list[str])

    def add(self, fault: str) -> None:
        self.faults.append(fault)


@dataclass(slots=True)
class Tab:
    """One of a player's tabs, from its notes. Times in milliseconds since 1970."""

    n: int
    opened: float
    notes: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    gone: float = math.inf
    silent: list[tuple[float, float]] = field(default_factory=list[tuple[float, float]])
    """When it neither read nor said anything."""

    def there(self, since: float, until: float) -> bool:
        """Whether it was open and listening all this time."""
        awake = all(until < start or end < since for start, end in self.silent)
        return self.opened <= since and until <= self.gone and awake

    def heard(self, since: float, until: float) -> bool:
        """Whether the server said something to it in this time, and it was listening."""
        said = [n["at"] for n in self.notes if n["what"] in ("hello", "shown", "lobby", "told")]
        return any(since < at < until and self.there(at, at) for at in said)


def tabs(notes: Path, found: Report, day: BadDay) -> dict[int, list[Tab]]:
    """Every player's tabs, in the order they were opened."""
    out: defaultdict[int, dict[int, Tab]] = defaultdict(dict)
    with notes.open(encoding="utf-8") as file:
        for line in file:
            note = json.loads(line)
            what, at, who = note["what"], note["at"], note["who"]
            if what == "not opened" and day.during(at):
                found.did["turned away"] += 1
                continue
            if what in ("did not understand", "a player broke", "not opened"):
                found.add(f"player {who}: {note}")
                continue
            found.did[what if what != "nonsense" else f"nonsense: {note['kind']}"] += 1
            if what == "opened":
                out[who][note["tab"]] = Tab(note["tab"], at)
            if (tab := out[who].get(note["tab"])) is None:
                continue  # killed before it was open
            tab.notes.append(note)
            match what:
                case "killed" | "cut off" | "closed" | "went home":
                    tab.gone = min(tab.gone, at)
                case "silent" | "slow":
                    # Half a second more: what waited has to be read.
                    tab.silent.append((at, at + note["ms"] + 500))
                case _:
                    pass
    for mine in out.values():
        in_order = [mine[n] for n in sorted(mine)]
        for older, newer in itertools.pairwise(in_order):
            older.gone = min(older.gone, newer.opened)  # the newer one took over
        for tab in in_order:
            if tab.gone == math.inf:
                tab.gone = tab.notes[-1]["at"]
    return {who: [mine[n] for n in sorted(mine)] for who, mine in out.items()}


def follow(
    people: Sequence[uuid.UUID],
    opened: dict[int, list[Tab]],
    games: Sequence[Stored],
    found: Report,
    day: BadDay,
) -> None:
    """Lay what each player was shown beside the stored games it sat in."""
    for who, player in enumerate(people):
        # Where each view can be: which of the player's games, and after which action.
        places: defaultdict[str, list[tuple[int, int]]] = defaultdict(list)
        mine = [game for game in games if player in game.seats]
        for g, game in enumerate(mine):
            for k, view in enumerate(game.seats[player]):
                places[view].append((g, k))
        ends: set[int] = set()
        for tab in opened.get(who, []):
            at = (0, -1)
            for note in tab.notes:
                if note["what"] != "shown":
                    continue
                found.shown += 1
                now = next((place for place in places[note["view"]] if place >= at), None)
                if now is None and any(
                    game.game in day.held
                    and game.completion == "abandoned"
                    and game.began <= note["at"] <= max(day.until, day.at) + 120_000
                    for game in mine
                ):
                    found.did["shown, and lost with the server"] += 1
                    continue
                if now is None:
                    why = "out of order" if places[note["view"]] else "never recorded"
                    found.add(f"player {who} was shown a view that was {why}: {note}, after {at}")
                    continue
                at = now
                if note["phase"] == "over":
                    ends.add(at[0])
                    if mine[at[0]].completion == "abandoned" and mine[at[0]].game not in day.held:
                        found.add(f"player {who} saw {mine[at[0]].game} end, and it is abandoned")
        for g, game in enumerate(mine):
            if game.completion not in ("finished", "unfinished") or g in ends:
                continue
            there = any(t.there(game.ended - SLACK, game.ended + 1000) for t in opened.get(who, []))
            if there and player not in game.handed:
                found.add(f"player {who} never saw the end of game {game.game}")


def terms(
    people: Sequence[uuid.UUID],
    opened: dict[int, list[Tab]],
    games: Sequence[Stored],
    found: Report,
    day: BadDay,
) -> None:
    """Hold the server to R.8.4, by the players' own notes."""
    for who, player in enumerate(people):
        mine = [game for game in games if player in game.seats and game.game not in day.held]
        yours = opened.get(who, [])
        for tab in yours:
            first = next((n for n in tab.notes if n["what"] in ("shown", "lobby", "told")), None)
            late = tab.opened + PROMPT
            if day.during(tab.opened):
                continue
            if (first is None or first["at"] > late) and tab.there(tab.opened, late):
                found.add(f"player {who} opened tab {tab.n} and was shown nothing: {tab.notes[:3]}")
        for game in mine:
            if not any(t.opened <= game.began <= t.gone + SLACK for t in yours):
                gone = max((game.began - t.gone for t in yours if t.gone < game.began), default=0)
                if gone < PROMPT:  # they joined and left while the server was still checking them
                    found.did["dealt in just after leaving"] += 1
                else:
                    found.add(
                        f"player {who} was dealt into {game.game} {gone:.0f} ms after leaving"
                    )
            if player not in game.handed:
                continue
            at, reason = game.handed[player]
            found.did[f"seat lost: {reason}"] += 1
            for tab in yours:
                if reason == "disconnect":
                    # The server still had this player at some moment of the last 30 seconds.
                    fault = tab.heard(at - 30_000 + SLACK, at - SLACK)
                    fault |= tab.opened < at - SLACK and tab.there(tab.opened, at - SLACK)
                else:
                    fault = tab.there(at - 60_000 + SLACK, at - SLACK)
                if fault:
                    found.add(f"player {who} was there and lost the seat in {game.game}: {reason}")
        for game in mine:
            over = game.handed.get(player, (game.ended, ""))[0] - SLACK
            for tab in yours:
                # A silent tab that another has replaced reads what it was sent before that, late.
                notes = [n for n in tab.notes if n["at"] <= tab.gone]
                shown = [n["at"] for n in notes if n["what"] == "shown"]
                begun = next((at for at in shown if game.began <= at < over), math.inf)
                for note in notes:
                    if note["what"] == "lobby" and begun < note["at"] < over:
                        found.add(f"player {who} was shown the lobby while playing {game.game}")
        for before, tab in itertools.pairwise(yours):
            told = [n["message"] for n in tab.notes[:4] if n["what"] == "told"]
            lost = any("while you were away" in message for message in told)
            first = next((n["what"] for n in tab.notes if n["what"] in ("shown", "lobby")), None)
            for game in mine:
                over = game.handed.get(player, (game.ended, ""))[0]
                if not game.began < before.gone < over - SLACK:
                    continue  # not at this table when the last tab went
                if game.completion == "abandoned" and player not in game.handed:
                    continue
                if first is None:
                    continue  # gone again before anything came
                found.did["came back to a game"] += 1
                if tab.opened < over - SLACK and (lost or first != "shown"):
                    found.add(
                        f"player {who} was back in time in {game.game}, and saw {first} {told}"
                    )
                if tab.opened > over + SLACK and not lost:
                    found.add(f"player {who} lost the seat in {game.game} and was not told")
                if tab.opened > before.gone + 30_000 + SLACK and over > tab.opened:
                    found.add(f"player {who} was away too long in {game.game} and kept the seat")


def check(
    engine: Engine, site: Site, people: Sequence[uuid.UUID], notes: Path, day: BadDay
) -> Report:
    """Every check of this module's first lines, once the server has stopped."""
    found = Report()
    games = stored(engine)
    found.games = Counter(str(game.completion) for game in games)
    for game in games:
        if game.completion is None:
            found.add(f"game {game.game} has no ending")
    with engine.connect() as conn:
        for fault in integrity.check(conn, COHORT_SEED).faults:
            found.add(f"integrity, {fault.check}: game {fault.game}: {fault.detail}")
        records, _ = export(conn)
        for record in records:
            read_corpus_record(record)
    found.exported = len(records)
    opened = tabs(notes, found, day)
    follow(people, opened, games, found, day)
    terms(people, opened, games, found, day)
    ends = {game.game: game.completion for game in games}
    held = Counter(str(ends.get(game)) for game in day.held)
    for ending, n in held.items():
        found.did[f"held when it was {day.what}, and then {ending}"] = n
    if day.unended:
        found.add(f"{day.unended} games had no ending when the server was gone")
    if day.what == "stopped":
        for who, mine in opened.items():
            for tab in mine:
                if tab.opened < day.at - SLACK and tab.gone > day.at:
                    codes = [n.get("code") for n in tab.notes if n["what"] in ("closed", "cut off")]
                    found.did[f"closed with {codes[0] if codes else None}"] += 1
                    if codes != [1012]:
                        found.add(f"player {who} was not told of a restart: {codes}")
    faults = Counter(re.sub(r"[0-9a-f]{8}-[0-9a-f-]+|\d+", "…", x)[:110] for x in site.errors())
    for line, n in faults.items():
        # Without its database it is right to complain, and after a crash to say what it ended.
        if day.what == "cut" or (day.what == "killed" and "now abandoned" in line):
            found.did[f"logged: {line}"] = n
        else:
            found.add(f"the server's log, {n} times: {line}")
    return found


def settled(engine: Engine, seconds: int) -> bool:
    """Wait for every game to have an ending."""
    for _ in range(seconds):
        if not running(engine):
            return True
        time.sleep(1)
    return False


@dataclass(frozen=True, slots=True)
class Crowd:
    elixir: str
    mood: str
    seed: int
    hurry: int
    seconds: int
    often: int = 20_000
    grace: int = 60

    def play(
        self,
        site: Site,
        sessions: Sequence[str],
        folder: Path,
        meanwhile: Callable[[], None] = lambda: None,
    ) -> Path:
        """Let them play until they go home. Returns their notes."""
        cookies, notes = folder / f"cookies-{self.mood}", folder / f"notes-{self.mood}.jsonl"
        cookies.write_text("\n".join(sessions))
        files = (site.port, cookies, notes)
        more = (self.seed, self.hurry, 8000, self.seconds, self.often, self.grace)
        command = [self.elixir, str(ELIXIR), self.mood, *map(str, (*files, *more))]
        playing = subprocess.Popen(command, env=os.environ | {"ELIXIR_ERL_OPTIONS": "+fnu"})
        meanwhile()
        if playing.wait():
            raise RuntimeError("the crowd broke")
        return notes


def strike(engine: Engine, site: Site, relay: Relay, day: BadDay, after: int, without: int) -> None:
    """The server's bad day, after so many seconds."""
    time.sleep(after)
    day.held = running(engine)
    day.at = time.time() * 1000
    if day.what == "cut":
        relay.cut(without)
    else:
        site.stop(signal.SIGKILL if day.what == "killed" else signal.SIGTERM)
        day.held |= running(engine)  # one may have begun in between
        if day.what == "stopped":
            day.unended = len(running(engine))
        time.sleep(3)
        site.start()
    day.until = time.time() * 1000


def main() -> int:
    parser = argparse.ArgumentParser(description="Made-up players for a server on this machine.")
    parser.add_argument("what", choices=("calm", "bad", "killed", "stopped", "cut"))
    parser.add_argument("--elixir", default="elixir", help="where Elixir is")
    parser.add_argument("--players", type=int, default=60)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--hurry", type=int, default=20, help="the longest wait, in ms")
    parser.add_argument("--seconds", type=int, default=30, help="then no new games")
    parser.add_argument("--often", type=int, default=20_000, help="longest calm, in ms")
    parser.add_argument("--without", type=int, default=10, help="for cut: seconds, database gone")
    parser.add_argument("--code", help="a folder with another copy of fish_server to run")
    parser.add_argument("--keep", action="store_true", help="keep the database")
    args = parser.parse_args()
    folder = Path(tempfile.mkdtemp(prefix="fish-crowd-"))
    day = BadDay(args.what)
    struck = args.what not in ("calm", "bad")
    crowd = Crowd(args.elixir, args.what, args.seed, args.hurry, args.seconds, args.often)
    if struck:  # people who behave, and come back when the server does
        crowd = replace(crowd, mood="bad", often=1_000_000_000)
    late: list[str] = []
    more: list[uuid.UUID] = []
    calm_notes = folder
    with database(args.keep) as engine:
        people, sessions = accounts(args.players)
        owner = make_url(os.environ[ADMIN_DATABASE_URL_VAR])
        relay = Relay((owner.host or "127.0.0.1", owner.port or 5432))
        through = owner.set(host="127.0.0.1", port=relay.port)
        site = Site(
            free_port(),
            folder / "server.log",
            database=through.render_as_string(hide_password=False),
            code=args.code,
        )
        site.start()

        def meanwhile() -> None:
            if struck:
                strike(engine, site, relay, day, args.seconds // 3, args.without)

        began = time.monotonic()
        try:
            notes = crowd.play(site, sessions, folder, meanwhile)
            played = time.monotonic() - began
            if args.what != "calm":
                # The last to leave are given up on after 30 seconds, and their games stop. Games
                # that a server lost are ended once they have been quiet for five minutes.
                if not settled(engine, 45 if args.what == "bad" else 420):
                    late.append("games were still without an ending long after everyone had gone")
                if left := site.connections():
                    late.append(f"{left} connections were still open")
                calm = replace(crowd, mood="calm", seconds=5)
                more, extra = accounts(12, first=1_000_000)
                calm_notes = calm.play(site, extra, folder)
        finally:
            site.stop()
        found = check(engine, site, people, notes, day)
        if args.what != "calm":
            after = check(engine, site, more, calm_notes, BadDay("calm" if not struck else "cut"))
            late += [f"in the calm crowd afterwards: {fault}" for fault in after.faults]
            late = [f for f in dict.fromkeys(late) if f.partition(": ")[2] not in found.faults]
        found.faults += late
    print(f"{args.players} players, {played:.0f} s; games {dict(found.games)}")
    print(f"corpus records read back: {found.exported}; views laid beside them: {found.shown:,}")
    if args.what != "calm":
        print("; ".join(f"{what}: {n:,}" for what, n in sorted(found.did.items())))
    kinds = Counter(re.sub(r"[0-9a-f]{8}-[0-9a-f-]+|\d+", "…", f)[:70] for f in found.faults)
    for kind, n in kinds.most_common():
        print(f"{n} of this kind: {kind}")
    for fault in found.faults[:10]:
        print(f"FAULT: {fault[:600]}")
    print(f"{len(found.faults)} faults. Kept in {folder}" if found.faults else "PASS")
    return 1 if found.faults else 0


if __name__ == "__main__":
    raise SystemExit(main())
