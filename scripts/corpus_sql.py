"""The corpus counted again in SQL (LG18; docs/corpus-sql.md).

    uv run python scripts/corpus_sql.py make /tmp/made.jsonl --crowd crowd.jsonl
    uv run --with duckdb==2.0.1 python scripts/corpus_sql.py tables /tmp/made.jsonl
    uv run --with duckdb==2.0.1 python scripts/corpus_sql.py compare /tmp/made.jsonl
    uv run --with duckdb==2.0.1 python scripts/corpus_sql.py count /tmp/made.jsonl
    uv run --with duckdb==2.0.1 python scripts/corpus_sql.py plants /tmp/made.jsonl

``make`` writes an export with no person in it: games of random players under the website's rules,
with the rare cases added (``made``), after those of a crowd's export if one is given. Every record
is read back and replayed, as in a real export.

``tables`` reads an export into DuckDB with ``languages/sql/tables.sql`` and holds the four tables
to the file, row by row.

``compare`` runs every query of ``languages/sql/counts.sql`` and works the counts out in Python, by
replaying each game. It also holds the fields in the file to the table in docs/corpus.md §7, and the
split in SQL to Python's at 100,000 seeds. ``count`` only prints what the queries give.

``plants`` puts one mistake at a time in a copy of the file or of the queries. A mistake in the file
has to change a count, or show in the queries that should give nothing. A mistake in a query has to
make SQL and Python part.
"""

import argparse
import importlib
import json
import re
import shutil
import tempfile
import uuid
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator, Sequence
from datetime import date
from pathlib import Path
from random import Random
from typing import Any, Final

from fish_research.splits import participation, read_export, sizes
from fish_rules.cards import SEATS
from fish_rules.corpus import analysis_flags, corpus_record, read_corpus_record
from fish_rules.engine import apply, legal_actions, replay
from fish_rules.events import Action, Ask, AskEvent, CallEvent, Declare
from fish_rules.partition import game_set, split_of, split_point
from fish_rules.playout import random_website_game
from fish_rules.state import State, new_game
from fish_rules.version import RULESET_VERSION
from fish_server.left_out import step_of
from fish_server.stats import Game

SQL: Final = Path(__file__).parents[1] / "languages/sql"
EDGES: Final = (0, 1, 2**63 - 1, 2**63, 2**64 - 1)
"""Seeds at the ends of what 64 bits hold, and where a signed number ends."""

type Record = dict[str, Any]
type Played = tuple[State, list[Action], list[Record], list[tuple[int, int]]]


def endless(seed: int) -> Played:
    """A game in which everyone always asks for a card the other does not have: it stops at the
    1,000th ask, unfinished (R.8.2)."""
    state = new_game(seed)
    actions: list[Action] = []
    causes: list[Record] = []
    times: list[tuple[int, int]] = []
    while state.outcome is None:
        seat = state.current
        assert seat is not None
        ask = next(
            a
            for a in legal_actions(state, seat)
            if isinstance(a, Ask) and a.card not in state.hands[a.target]
        )
        state, _ = apply(state, ask)
        actions.append(ask)
        causes.append({"seat": seat})
        times.append((2_000_000 * len(actions), 2_000_000 * len(actions) + 500))
    return state, actions, causes, times


def person(name: str, *, cohort: bool, note: str) -> Record:
    consent = {"version": "v1.0", "us_resident_adult": True, "agrees": True,
               "no_outside_communication": True}  # fmt: skip
    return {"person": name, "cohort": cohort, "agent": None, "memory": "human", "k": None,
            "note": note, "consent": consent}  # fmt: skip


BOT: Final[Record] = {"person": None, "cohort": None, "agent": "b1-v1", "memory": "last-k",
                      "k": 8, "note": None, "consent": None}  # fmt: skip


def made(games: int, first: int) -> Iterator[Record]:
    """Random games of 90 made-up people, 30 of them held out. About one game in five is held out,
    one in ten mixed, one in six was joined as a group, one in six had a handover, one in 25 has a
    bot from the start, and one in 40 stops at 1,000 asks."""
    rng = Random("lg18")
    for n in range(games):
        seed = EDGES[n] if n < len(EDGES) else rng.getrandbits(64)
        if n % 40 == 39:
            state, actions, causes, times = endless(seed)
        else:
            played, why, when = random_website_game(seed, rng.getrandbits(32), 5_000)
            actions, causes, times = list(played), [dict(c) for c in why], list(when)
            *_, (state, _) = replay(seed, actions)
        if state.outcome is None:
            raise RuntimeError(f"the game from seed {seed} did not end")
        kind = rng.choices(("open", "held out", "mixed"), (70, 20, 10))[0]
        held_out = {"open": 0, "held out": 6, "mixed": rng.randint(1, 5)}[kind]
        names = [f"p-{i:04d}" for i in rng.sample(range(60), 6 - held_out)]
        names += [f"p-{i:04d}" for i in rng.sample(range(60, 90), held_out)]
        rng.shuffle(names)
        notes = rng.choices(("no", "yes", "declined", "unanswered"), (88, 4, 4, 4), k=6)
        seats = [person(name, cohort=name >= "p-0060", note=note)
                 for name, note in zip(names, notes, strict=True)]  # fmt: skip
        if kind == "open" and rng.random() < 0.05:
            seats[rng.choice(SEATS)] = dict(BOT)
        people = [s for s in SEATS if seats[s]["person"]]
        end = times[-1][1]
        log: list[Record] = [{"type": "rtt", "after": 0, "at_us": 0, "seat": s, "rtt_us": 20_000}
                             for s in people]  # fmt: skip
        for seat in rng.sample(people, rng.choice((0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2))):
            log.append({"type": "handover", "after": len(actions), "at_us": end, "seat": seat,
                        "agent": "b1-v1", "memory": "last-k", "k": 8,
                        "reason": rng.choice(("turn_timeout", "disconnect"))})  # fmt: skip
            seats[seat]["note"] = "unanswered"
        game = {
            "id": f"g-{first + n:06d}",
            "month": rng.choice(("2026-12", "2027-01", "2027-02")),
            "completion": str(state.outcome),
            "matchmaking": "group" if kind == "mixed" or rng.random() < 0.08 else "solo",
            "cohort_table": kind == "held out",
            "server_commit": "made-up",
            "protocol_version": 3,
            "bot_delays": "uniform-1.5-4s-v1",
        }
        yield corpus_record(seed, actions, state, game=game, seats=seats, times=times,
                            causes=causes, log=log)  # fmt: skip


def make(out: Path, crowd: Path | None, games: int) -> None:
    lines = crowd.read_text("utf-8").splitlines() if crowd else []
    for line in lines:
        read_corpus_record(json.loads(line))
    count = len(lines)
    with out.open("x", encoding="utf-8") as file:
        file.writelines(line + "\n" for line in lines)
        for record in made(games, count + 1):
            file.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
    print(f"{count} games of a crowd and {games} made up, in {out}")


def opened(path: Path, folder: Path = SQL) -> Any:
    """A DuckDB connection with the export's four tables."""
    duckdb: Any = importlib.import_module("duckdb")  # nothing else in the project needs it
    db = duckdb.connect()
    db.execute("SET VARIABLE export = ?", [str(path)])
    db.execute((folder / "tables.sql").read_text("utf-8"))
    return db


def tables(path: Path) -> None:
    db = opened(path)
    records = [json.loads(line) for line in path.read_text("utf-8").splitlines()]
    want: dict[str, list[tuple[Any, ...]]] = {"games": [], "seats": [], "actions": [], "log": []}
    for r in records:
        g = r["game"]
        want["games"].append((g["id"], int(r["seed"]), r["ruleset"], g["month"], g["completion"],
                              g["matchmaking"], g["cohort_table"], g["server_commit"],
                              g["protocol_version"], g["bot_delays"], r["outcome"],
                              r["winner"]))  # fmt: skip
        for n, s in enumerate(r["seats"]):
            c = s["consent"] or {}
            want["seats"].append((g["id"], n, s["person"], s["cohort"], s["agent"], s["memory"],
                                  s["k"], s["note"], c.get("version"),
                                  True if c else None))  # fmt: skip
        for n, (a, why, at) in enumerate(zip(r["actions"], r["causes"], r["times"], strict=True)):
            fields = ("type", "seat", "target", "card", "set_id", "chosen", "holders")
            want["actions"].append((g["id"], n, *(a.get(f) for f in fields), why.get("seat"),
                                    why.get("timer"), *at))  # fmt: skip
        want["log"] += [(g["id"], n, e["type"], e["seat"], e["after"], e["at_us"], e)
                        for n, e in enumerate(r["log"])]  # fmt: skip
    keys = {"games": "game", "seats": "game, seat", "actions": "game, seq",
            "server_log": "game, row_number"}  # fmt: skip
    for (table, order), rows in zip(keys.items(), want.values(), strict=True):
        got = db.execute(f"SELECT * FROM {table} ORDER BY {order}").fetchall()
        if table == "server_log":
            got = [(*row[:-1], json.loads(row[-1])) for row in got]
        same = sorted(rows, key=lambda row: row[:2]) == got
        print(f"{table}: {len(got):,} rows, {'as in the file' if same else 'DIFFERENT'}")
        if not same:
            raise SystemExit(1)


def queries(folder: Path = SQL) -> dict[str, tuple[str, str]]:
    """The queries of ``counts.sql`` by name, each with what it says it counts."""
    parts = re.split(r"(?m)^-- @", (folder / "counts.sql").read_text("utf-8"))[1:]
    out: dict[str, tuple[str, str]] = {}
    for part in parts:
        head, _, query = part.partition("\n")
        name, _, says = head.partition(": ")
        out[name] = says, query
    return out


def documented() -> set[str]:
    """The fields that docs/corpus.md §7 names."""
    table = (SQL.parents[1] / "docs/corpus.md").read_text("utf-8")
    table = table.partition("**Names in the file.**")[2].partition("- **Players**")[0]
    named: set[str] = set()
    for line in table.splitlines():
        first, *rest = line.strip("|").split("|")[:2]
        lists = first + "".join(rest) if first.strip() == "`actions`" else first
        lists += "".join(rest) if first.strip() in ("`causes`", "`log`") else ""
        named |= {f for f in re.findall(r"`([^`]+)`", lists) if re.fullmatch(r"[a-z_\[\].]+", f)}
    return named - {"rtt", "[]"}


def group(held_out: object) -> str:
    return "group 2" if held_out else "group 1"


def in_python(path: Path) -> dict[str, set[tuple[Any, ...]]]:
    """What ``counts.sql`` should give, by replaying every game with the project's own code."""
    c: dict[str, Counter[Any]] = defaultdict(Counter)
    play: dict[str, Counter[str]] = {"corpus": Counter(), "train": Counter()}
    odd: set[tuple[Any, ...]] = set()
    for game in read_export(path):
        info, flags, where = game.game, analysis_flags(game), game_set(game)
        mine = Game(
            id=uuid.UUID(int=0), day=date.min, standing="exported", minutes=None,
            cohort_table=info.cohort_table, bot=flags.bot_seat, finished=flags.finished,
            solo=flags.solo, note_yes=flags.note_yes, note_missing=flags.note_missing,
        )  # fmt: skip
        step = step_of(mine, everyone_left=False)
        if (step == "primary") != flags.primary:
            raise AssertionError(f"{info.id}: our own two ways to say primary differ")
        c["months"][info.month,] += 1
        c["versions"][RULESET_VERSION, info.server_commit, info.protocol_version,
                      info.bot_delays] += 1  # fmt: skip
        c["endings"][info.completion,] += 1
        c["joined"][info.matchmaking, info.cohort_table] += 1
        c["sets"][where,] += 1
        c["steps"][where, step] += 1
        c["primary_note_missing"][where,] += step == "primary" and flags.note_missing
        c["same_seed"][game.seed,] += 1
        c["same_game"][info.id,] += 1
        for seat in game.seats:
            c["seats"][seat.agent or "person", seat.memory, seat.k] += 1
            if seat.consent:
                c["notes"][seat.note,] += 1
                flagged = seat.consent
                agreed = (flagged.us_resident_adult and flagged.agrees
                          and flagged.no_outside_communication)  # fmt: skip
                c["consents"][flagged.version, agreed] += 1
        kinds = Counter(row.type for row in game.log)
        c["log"].update({(kind,): n for kind, n in kinds.items()})
        reasons = Counter(str(r.fields["reason"]) for r in game.log if r.type == "handover")
        for reason, n in reasons.items():
            c["handovers"][reason] += n
            c["handed games"][reason] += 1
        odd |= {
            (info.id, n) for n, r in enumerate(game.log) if r.fields.get("reason") == "malformed"
        }
        events = [
            r for _, records in replay(game.seed, [s.action for s in game.steps]) for r in records
        ]
        for name in ("corpus", "train") if where == "train" else ("corpus",):
            play[name]["asks"] += sum(isinstance(e, AskEvent) for e in events)
            play[name]["calls"] += sum(isinstance(e, CallEvent) for e in events)
            play[name]["presses"] += sum(isinstance(s.action, Declare) for s in game.steps)
            play[name]["actions"] += len(game.steps)
    out = {name: {(*key, n) for key, n in count.items() if n} for name, count in c.items()
           if name not in ("same_seed", "same_game", "handovers", "handed games")}  # fmt: skip
    for name in ("same_seed", "same_game"):
        out[name] = {(*key, n) for key, n in c[name].items() if n > 1}
    out["handovers"] = {(r, n, c["handed games"][r]) for r, n in c["handovers"].items()}
    out["games"] = {(sum(c["sets"].values()),)}
    if {name: n for (name,), n in c["sets"].items()} != {k: n for k, n in sizes(path).items() if n}:
        raise AssertionError("our own two counts of the sets differ")
    groups = {name: found for name, found in participation(path).items() if found.people}
    out["people"] = {(name, found.people, found.people - found.never_primary)
                     for name, found in groups.items()}  # fmt: skip
    out["games_each"] = {(name, games, n) for name, found in groups.items()
                         for games, n in Counter(found.counts(primary=False)).items()}  # fmt: skip
    out["play"] = {(name, n["asks"], n["calls"], n["presses"], n["actions"])
                   for name, n in play.items()}  # fmt: skip
    out["unread_input"] = odd
    return out


def counted(db: Any, folder: Path = SQL) -> dict[str, list[tuple[Any, ...]]]:
    db.execute((folder / "sets.sql").read_text("utf-8"))
    return {name: db.execute(query).fetchall() for name, (_, query) in queries(folder).items()}


def fields_in(db: Any) -> set[str]:
    return {row[0] for row in db.execute((SQL / "fields.sql").read_text("utf-8")).fetchall()}


def unnamed(db: Any) -> set[str]:
    """Fields in the file that docs/corpus.md does not name."""
    return fields_in(db) - documented() - {"game", "seats[].consent"}


def differences(path: Path, ours: dict[str, set[tuple[Any, ...]]], folder: Path = SQL) -> list[str]:
    """Where SQL and Python part, in one export."""
    db = opened(path, folder)
    theirs = counted(db, folder)
    wrong: list[str] = []
    if set(theirs) != set(ours):
        wrong.append(f"not the same counts: {sorted(set(theirs) ^ set(ours))}")
    for name, rows in theirs.items():
        got = [row[:2] for row in rows] if name == "unread_input" else rows
        if len(set(got)) != len(got) or set(got) != ours.get(name):
            wrong.append(f"{name}: SQL {sorted(set(got) - ours[name], key=str)[:3]}, "
                         f"Python {sorted(ours[name] - set(got), key=str)[:3]}")  # fmt: skip
    if unknown := unnamed(db):
        wrong.append(f"fields that docs/corpus.md does not name: {sorted(unknown)}")
    if unseen := documented() - fields_in(db):
        print(f"named in docs/corpus.md and not in this file: {sorted(unseen)}")
    return wrong


def compare(path: Path) -> None:
    wrong = differences(path, in_python(path))
    db = opened(path)
    db.execute((SQL / "sets.sql").read_text("utf-8"))
    rng = Random("lg18 split")
    seeds = [*EDGES, *(rng.getrandbits(64) for _ in range(100_000 - len(EDGES)))]
    db.execute("CREATE TABLE seeds AS SELECT unnest(?::UBIGINT[]) AS seed", [seeds])
    found = db.execute("SELECT seed, split_point(seed), split_of(seed) FROM seeds").fetchall()
    apart = [s for s, point, split in found if (point, split) != (split_point(s), split_of(s))]
    if apart or len(found) != len(seeds):
        wrong.append(f"the split differs at {len(apart)} seeds, the first {apart[:3]}")
    if wrong:
        raise SystemExit("\n".join(["SQL and Python do not agree:", *wrong]))
    print(f"{len(queries())} counts, every field, and the split at {len(seeds):,} seeds agree")


def primary_seat(records: list[Record]) -> Record:
    """The first seat of the first game in which nobody took notes and no bot sat."""
    return next(
        r["seats"][0]
        for r in records
        if r["game"]["completion"] == "finished" and r["game"]["matchmaking"] == "solo"
        and not any(e["type"] == "handover" for e in r["log"])
        and all(s["note"] == "no" for s in r["seats"])
    )  # fmt: skip


def no_handover(records: list[Record]) -> None:
    game = next(r for r in records if any(e["type"] == "handover" for e in r["log"]))
    game["log"] = [e for e in game["log"] if e["type"] != "handover"]


IN_THE_FILE: Final[dict[str, Callable[[list[Record]], object]]] = {
    "a game twice": lambda r: r.append(r[0]),
    "a game missing": lambda r: r.pop(0),
    "one note answer changed": lambda r: primary_seat(r).update(note="yes"),
    "a game's handovers removed": no_handover,
    "a person given a second name": lambda r: primary_seat(r).update(person="p-second"),
    "a field that should not be there": lambda r: r[0]["game"].update(started_at="2026-12-13"),
}
IN_THE_QUERIES: Final = {
    "seeds read as ordinary numbers": (
        "tables.sql", "seed::UBIGINT AS seed", "seed::DOUBLE::HUGEINT AS seed"),
    "mixed games put with the held-out ones": (
        "sets.sql", "WHEN held_out = people THEN", "WHEN held_out > 0 THEN"),
    "a seat a bot took over not counted as a bot's": (
        "sets.sql", "WHEN bot_at_start OR handed_over.game IS NOT NULL", "WHEN bot_at_start"),
    "only the actions named Call counted as calls": (
        "counts.sql", "type IN ('Assign', 'AssignTimeout')", "type = 'Call'"),
}  # fmt: skip


def plants(path: Path) -> None:
    before = {name: set(rows) for name, rows in counted(opened(path)).items()}
    ours = in_python(path)
    missed: list[str] = []

    def say(mistake: str, noticed: Sequence[str]) -> None:
        print(f"| {mistake} | {', '.join(noticed) or 'NOT NOTICED'} |")
        if not noticed:
            missed.append(mistake)

    print("| Mistake | Shows in |\n|---|---|")
    with tempfile.TemporaryDirectory() as made_in:
        folder = Path(made_in)
        for mistake, change in IN_THE_FILE.items():
            records = [json.loads(line) for line in path.read_text("utf-8").splitlines()]
            change(records)
            copy = folder / "copy.jsonl"
            copy.write_text("".join(json.dumps(r) + "\n" for r in records), "utf-8")
            db = opened(copy)
            moved = [name for name, rows in counted(db).items() if set(rows) != before[name]]
            say(mistake, [*moved, *(f"field {f}" for f in sorted(unnamed(db)))])
        for mistake, (name, was, now) in IN_THE_QUERIES.items():
            for file in SQL.glob("*.sql"):
                shutil.copy(file, folder)
            text = (folder / name).read_text("utf-8")
            if text.count(was) != 1:
                raise SystemExit(f"{name} has changed: {was!r} is not there once")
            (folder / name).write_text(text.replace(was, now), "utf-8")
            try:
                say(mistake, [d.partition(":")[0] for d in differences(path, ours, folder)])
            except Exception as error:  # DuckDB's own, and refusing is noticing
                say(mistake, [f"DuckDB stops: {str(error).splitlines()[0][:70]}"])
    if missed:
        raise SystemExit(f"not noticed: {missed}")


def count(path: Path) -> None:
    db = opened(path)
    found = counted(db)
    for name, (says, query) in queries().items():
        names = [column[0] for column in db.execute(query).description]
        print(f"\n{name}: {says}\n  {' | '.join(names)}")
        for row in found[name]:
            print(f"  {' | '.join('' if v is None else str(v) for v in row)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="The corpus counted again in SQL (LG18).")
    parser.add_argument("step", choices=("make", "tables", "compare", "count", "plants"))
    parser.add_argument("export", type=Path)
    parser.add_argument("--crowd", type=Path, help="an export of LG14's crowd, to put first")
    parser.add_argument("--games", type=int, default=400, help="how many to make up")
    args = parser.parse_args()
    if args.step == "make":
        make(args.export, args.crowd, args.games)
    else:
        {"tables": tables, "compare": compare, "count": count, "plants": plants}[args.step](
            args.export
        )


if __name__ == "__main__":
    main()
