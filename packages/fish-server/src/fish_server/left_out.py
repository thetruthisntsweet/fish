"""Every stored game at the one step where it leaves the analysis, by game set (MMA9;
docs/selection.md). Counts only: no hand, action, result or address is read.

    python -m fish_server.left_out
    python -m fish_server.left_out --json /tmp/left-out.json

``fish_server.stats`` counts the same exclusions week by week, but its analysis-set lines
overlap (a room can also hold a yes to note-taking) and it does not split them by game set.
Here each game is counted once, at the first step it fails, so every column adds up to the
games stored. The steps are the export's own (``fish_server.corpus_export.membership``) and
then the primary set's, in the order docs/corpus.md §6 names them. So "a person withdrew"
counts the completed games withdrawals took out, not every game a withdrawn person played.

Run it with the frozen export (docs/runbooks/collection.md §7), whose counts it must match.
"""

import argparse
import json
import sys
import uuid
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

from sqlalchemy import Connection, Engine, create_engine, pool, text

from fish_rules.partition import GAME_SETS, GameSet, split_of
from fish_server.corpus_export import Days
from fish_server.settings import collection_days, consent_version, database_url
from fish_server.stats import Game, read

type Step = Literal[
    "not_ended",
    "everyone_left",
    "server_stopped",
    "other_ruleset",
    "outside_collection",
    "excluded",
    "no_person",
    "withdrawn",
    "unconsented",
    "unfinished",
    "room",
    "bot",
    "note_yes",
    "primary",
]

BEFORE_CORPUS: Final[dict[Step, str]] = {
    "not_ended": "still playing",
    "everyone_left": "abandoned: everyone left",
    "server_stopped": "abandoned: server stopped",
    "other_ruleset": "another ruleset",
    "outside_collection": "outside collection",
    "excluded": "excluded after a fault",
    "no_person": "no person played",
    "withdrawn": "a person withdrew",
    "unconsented": "a seat without consent",
}
AFTER_CORPUS: Final[dict[Step, str]] = {
    "unfinished": "reached 1,000 asks",
    "room": "joined as a room",
    "bot": "a bot held a seat",
    "note_yes": "a yes to note-taking",
}
STEPS: Final[tuple[Step, ...]] = (*BEFORE_CORPUS, *AFTER_CORPUS, "primary")

_SEATS: Final = """
    SELECT g.game_id, g.seed,
           (SELECT count(*) FROM seats s WHERE s.game_id = g.game_id AND s.player_id IS NOT NULL)
               AS people,
           (SELECT count(DISTINCT l.seat) FROM server_log l
             WHERE l.game_id = g.game_id AND l.type = 'handover') AS handed
    FROM games g
"""

_PLAYERS: Final = """
    SELECT p.player_id, p.cohort, s.game_id,
           EXISTS (SELECT 1 FROM withdrawals w WHERE w.player_id = p.player_id) AS withdrawn
    FROM players p LEFT JOIN seats s USING (player_id)
"""


@dataclass(frozen=True, slots=True)
class PlayerCounts:
    """One group's people, each line a part of the one before, except ``withdrawn``."""

    signed_up: int
    played: int
    """Held a seat in any stored game."""
    in_corpus: int
    in_primary: int
    withdrawn: int


@dataclass(frozen=True, slots=True)
class LeftOut:
    games: Mapping[GameSet, Counter[Step]]
    note_missing: Counter[GameSet]
    """Primary games in which somebody declined the note question or never answered it."""
    people: Mapping[Literal["group 1", "group 2"], PlayerCounts]

    def total(self, *steps: Step) -> int:
        return sum(self.games[name][step] for name in GAME_SETS for step in steps)


def step_of(game: Game, *, everyone_left: bool) -> Step:
    """The first step ``game`` fails, or ``primary``."""
    if game.standing == "abandoned":
        return "everyone_left" if everyone_left else "server_stopped"
    if game.standing != "exported":
        return game.standing
    if not game.finished:
        return "unfinished"
    if not game.solo:
        return "room"
    if game.bot:
        return "bot"
    if game.note_yes:
        return "note_yes"
    return "primary"


def count(conn: Connection, current: str, days: Days | None = None) -> LeftOut:
    """Every stored game and person, counted; ``days`` as for ``membership``."""
    _, stored, _ = read(conn, current, days)
    seats = {row.game_id: row for row in conn.execute(text(_SEATS))}
    games: dict[GameSet, Counter[Step]] = {name: Counter() for name in GAME_SETS}
    note_missing: Counter[GameSet] = Counter()
    steps: dict[uuid.UUID, Step] = {}
    for game in stored:
        row = seats[game.id]
        step = step_of(game, everyone_left=0 < row.people <= row.handed)
        steps[game.id] = step
        where: GameSet = (
            "mixed"
            if game.people == "mixed"
            else "cohort-test"
            if game.people == "group 2"
            else split_of(int(row.seed))
        )
        games[where][step] += 1
        if step == "primary" and game.note_missing:
            note_missing[where] += 1

    cohort: dict[uuid.UUID, bool] = {}
    withdrawn: set[uuid.UUID] = set()
    reached: dict[uuid.UUID, set[Step]] = {}
    for row in conn.execute(text(_PLAYERS)):
        cohort[row.player_id] = row.cohort
        if row.withdrawn:
            withdrawn.add(row.player_id)
        mine = reached.setdefault(row.player_id, set())
        if row.game_id is not None:
            mine.add(steps[row.game_id])
    corpus: set[Step] = {*AFTER_CORPUS, "primary"}

    def group(held_out: bool) -> PlayerCounts:
        ours = [p for p, c in cohort.items() if c == held_out]
        return PlayerCounts(
            signed_up=len(ours),
            played=sum(bool(reached[p]) for p in ours),
            in_corpus=sum(bool(reached[p] & corpus) for p in ours),
            in_primary=sum("primary" in reached[p] for p in ours),
            withdrawn=sum(p in withdrawn for p in ours),
        )

    return LeftOut(games, note_missing, {"group 1": group(False), "group 2": group(True)})


def _line(label: str, values: list[int]) -> str:
    return f"  {label:<27}" + "".join(f"{n:>12}" for n in [*values, sum(values)])


def lines(found: LeftOut) -> list[str]:
    def row(label: str, *steps: Step) -> str:
        return _line(label, [sum(found.games[s][step] for step in steps) for s in GAME_SETS])

    head = "".join(f"{name:>12}" for name in [*GAME_SETS, "all"])
    out = [f"  {'Games':<27}{head}", row("stored", *STEPS)]
    out += [row(f"- {label}", step) for step, label in BEFORE_CORPUS.items() if found.total(step)]
    out.append(row("in the corpus", *AFTER_CORPUS, "primary"))
    out += [row(f"- {label}", step) for step, label in AFTER_CORPUS.items()]
    out.append(row("primary set", "primary"))
    out.append(_line("  a note answer missing", [found.note_missing[s] for s in GAME_SETS]))
    out += ["", f"  {'People':<27}{'group 1':>12}{'group 2':>12}{'all':>12}"]
    both = [found.people["group 1"], found.people["group 2"]]
    out += [
        _line("signed up", [p.signed_up for p in both]),
        _line("played a game", [p.played for p in both]),
        _line("in a corpus game", [p.in_corpus for p in both]),
        _line("in a primary game", [p.in_primary for p in both]),
        _line("withdrew", [p.withdrawn for p in both]),
    ]
    return out


def as_json(found: LeftOut) -> dict[str, object]:
    return {
        "games": {s: {step: found.games[s][step] for step in STEPS} for s in GAME_SETS},
        "primary_note_missing": {s: found.note_missing[s] for s in GAME_SETS},
        "people": {
            name: {
                "signed_up": p.signed_up,
                "played": p.played,
                "in_corpus": p.in_corpus,
                "in_primary": p.in_primary,
                "withdrawn": p.withdrawn,
            }
            for name, p in found.people.items()
        },
    }


def main(argv: list[str] | None = None, engine: Engine | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m fish_server.left_out",
        description="Every stored game at the step where it leaves the analysis.",
    )
    parser.add_argument("--json", type=Path, help="also write the counts here")
    args = parser.parse_args(argv)
    engine = engine or create_engine(database_url(), poolclass=pool.NullPool)
    try:
        with engine.connect() as conn:
            conn.execution_options(isolation_level="REPEATABLE READ")
            found = count(conn, consent_version(), collection_days())
    finally:
        engine.dispose()
    print("\n".join(lines(found)))
    if args.json:
        args.json.write_text(json.dumps(as_json(found), indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
