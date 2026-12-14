"""How the study is going (T4.1, T4.3, T4.4): sign-ups, the corpus against its target of 1,000
games, the analysis sets within it (docs/corpus.md §6), each week's pace and share of games
with a bot handover, why seats were handed over, how long games take, and how full the database
is. Counts only, never an address (docs/runbooks/collection.md).

    python -m fish_server.stats

Run it in the service's **Shell** every Monday, before that week's M4 (docs/recruitment.md
§3): if two full weeks in a row fall short of 110 corpus games, it says to add a Friday night.
On the pilot site it leaves out the target and the pace. M3's ``{N}`` comes from
``fish_server.pilot_report`` instead, which leaves out games from before the pilot. A game
counts for the corpus exactly as the export decides (``fish_server.corpus_export.membership``),
so a withdrawal lowers past weeks too. Weeks run Monday to Sunday, Eastern time, as the game
nights do.
"""

import argparse
import statistics
import sys
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final, Literal

from sqlalchemy import Connection, Engine, create_engine, pool, text

from fish_server.corpus_export import Days, Standing, membership
from fish_server.settings import collection_days, consent_version, database_url

TARGET: Final = 1_000
WEEKLY: Final = 110
"""Corpus games a week that reach the target by the last day (docs/recruitment.md §3)."""
FIRST_FULL_WEEK: Final = date(2026, 12, 14)
LAST_DAY: Final = date(2027, 2, 14)
ZONE: Final = "America/New_York"
DAYS_SHOWN: Final = 14
DISK_GB: Final = {"pilot": 1, "study": 5}
"""Each site's database disk (render.yaml's ``diskSizeGB``; test_blueprint.py checks they
agree). It can grow but never shrink: raise it once the database passes ``FULL``."""
FULL: Final = 0.8
UNFINISHED_AT: Final = 1_000
"""Asks at which the engine ends a game unfinished (R.8.2)."""
HANDOVER_REASONS: Final = {"disconnect": "a person dropped out", "turn_timeout": "a turn ran out"}

LEFT_OUT: Final[dict[Standing, str]] = {
    "abandoned": "abandoned",
    "other_ruleset": "another ruleset",
    "outside_collection": "outside collection",
    "excluded": "excluded after a fault",
    "withdrawn": "a person withdrew",
    "unconsented": "a seat without consent",
    "no_person": "no person played",
}

_GAMES: Final = f"""
    SELECT g.game_id, (g.started_at AT TIME ZONE '{ZONE}')::date AS day, g.cohort_table,
           EXISTS (SELECT 1 FROM server_log l WHERE l.game_id = g.game_id AND l.type = 'handover')
           OR (SELECT count(*) FROM seats s WHERE s.game_id = g.game_id
               AND s.player_id IS NOT NULL) < 6 AS bot,
           e.completion = 'finished' AS finished,
           (SELECT max(a.sent_us) FROM actions a WHERE a.game_id = g.game_id) AS length_us,
           g.matchmaking = 'solo' AS solo,
           EXISTS (SELECT 1 FROM note_answers n WHERE n.game_id = g.game_id
                   AND n.answer = 'yes') AS note_yes,
           (SELECT count(*) FROM seats s WHERE s.game_id = g.game_id AND s.player_id IS NOT NULL
               AND NOT EXISTS (SELECT 1 FROM note_answers n WHERE n.game_id = s.game_id
                               AND n.seat = s.seat AND n.answer IN ('yes', 'no'))) > 0
               AS note_missing,
           (SELECT count(*) FILTER (WHERE p.cohort) || '/' || count(*)
              FROM seats s JOIN players p USING (player_id) WHERE s.game_id = g.game_id)
               AS held_out
    FROM games g LEFT JOIN game_endings e USING (game_id)
"""

_PEOPLE: Final = """
    SELECT count(*) AS signed_up,
           count(*) FILTER (WHERE NOT p.cohort) AS group_1,
           count(*) FILTER (WHERE p.cohort) AS group_2,
           count(*) FILTER (WHERE EXISTS (SELECT 1 FROM consents c
                             WHERE c.player_id = p.player_id AND c.version = :current))
               AS accepted,
           count(*) FILTER (WHERE EXISTS (SELECT 1 FROM withdrawals w
                             WHERE w.player_id = p.player_id)) AS withdrawn
    FROM players p
"""


@dataclass(frozen=True, slots=True)
class Game:
    id: uuid.UUID
    day: date
    """The day it started, Eastern."""
    standing: Standing
    cohort_table: bool
    bot: bool
    """A bot held a seat at some point: from the start, or after a handover."""
    minutes: float | None
    """How long a finished game took, start to last action."""
    handovers: tuple[str, ...] = ()
    """Why each seat in it was handed to a bot (R.8.4): ``disconnect`` or ``turn_timeout``."""
    finished: bool = True
    solo: bool = True
    note_yes: bool = False
    """Somebody answered yes to the note-taking question."""
    note_missing: bool = False
    """Somebody's answer is declined or missing."""
    people: Literal["group 1", "group 2", "mixed"] = "group 1"
    """Whose game it was: all from one group, or both (possible only in a room)."""

    @property
    def primary(self) -> bool:
        """In the primary set (docs/corpus.md §6), as ``fish_rules.corpus.AnalysisFlags`` has
        it: a corpus game that finished, from solo matchmaking, with no bot at any point and
        no yes to the note-taking question."""
        return (
            self.standing == "exported"
            and self.finished
            and self.solo
            and not self.bot
            and not self.note_yes
        )

    @property
    def week(self) -> date:
        return self.day - timedelta(days=self.day.weekday())


@dataclass(frozen=True, slots=True)
class People:
    signed_up: int
    group_1: int
    group_2: int
    accepted: int
    withdrawn: int


_HANDOVERS: Final = """
    SELECT game_id, data->>'reason' AS reason FROM server_log WHERE type = 'handover'
    ORDER BY game_id, row_id
"""


def read(
    conn: Connection, current: str, days: Days | None = None
) -> tuple[People, list[Game], date]:
    """Everyone, every game, and today's date, Eastern; ``days`` as for ``membership``."""
    standing = membership(conn, days)
    handed: dict[uuid.UUID, list[str]] = {}
    for row in conn.execute(text(_HANDOVERS)):
        handed.setdefault(row.game_id, []).append(row.reason)
    games = [
        Game(
            row.game_id,
            row.day,
            standing[row.game_id],
            row.cohort_table,
            row.bot,
            row.length_us / 60_000_000 if row.finished and row.length_us is not None else None,
            tuple(handed.get(row.game_id, ())),
            bool(row.finished),
            row.solo,
            row.note_yes,
            row.note_missing,
            _people(row.held_out),
        )
        for row in conn.execute(text(_GAMES))
    ]
    counted = conn.execute(text(_PEOPLE), {"current": current}).one()
    people = People(*counted)
    today = conn.execute(text(f"SELECT (now() AT TIME ZONE '{ZONE}')::date")).scalar_one()
    return people, sorted(games, key=lambda g: (g.day, str(g.id))), today


def _people(held_out: str) -> Literal["group 1", "group 2", "mixed"]:
    """From "held-out people/people" in a game."""
    cohort, everyone = (int(n) for n in held_out.split("/"))
    return "group 1" if cohort == 0 else "group 2" if cohort == everyone else "mixed"


def database_bytes(conn: Connection) -> int:
    """How much disk the database takes now."""
    return conn.execute(text("SELECT pg_database_size(current_database())")).scalar_one()


def _day(day: date) -> str:
    return f"{day:%a} {day.day} {day:%b}"


def _row(label: str, value: int) -> str:
    return f"  {label:<24}{value:>6}"


def _share(part: int, whole: int) -> str:
    return f"{round(100 * part / whole)}%" if whole else "-"


def report(
    people: People, games: list[Game], today: date, current: str, size: int | None = None
) -> list[str]:
    pilot = current.endswith("-pilot")
    corpus = [g for g in games if g.standing == "exported"]
    lines = [
        f"Fish study on {_day(today)} {today.year} (Eastern), study information {current}",
        "",
        "People",
        _row("signed up", people.signed_up)
        + f"  (group 1: {people.group_1}, group 2: {people.group_2})",
        _row(f"accepted {current}", people.accepted),
        _row("withdrawn", people.withdrawn),
        "",
        "Games",
        _row("in the corpus", len(corpus)) + ("" if pilot else f" of {TARGET:,}"),
        _row("playing now", sum(g.standing == "not_ended" for g in games)),
    ]
    out = {reason: sum(g.standing == reason for g in games) for reason in LEFT_OUT}
    why = ", ".join(f"{label} {out[reason]}" for reason, label in LEFT_OUT.items() if out[reason])
    lines.append(_row("ended, left out", sum(out.values())) + (f"  ({why})" if why else ""))
    bots = sum(g.bot for g in corpus)
    lines.append(_row("a bot held a seat", bots) + f"  ({_share(bots, len(corpus))} of corpus)")
    reasons = [r for g in games for r in g.handovers]
    if reasons:
        told = ", ".join(
            f"{label} {reasons.count(why)}"
            for why, label in HANDOVER_REASONS.items()
            if reasons.count(why)
        )
        lines.append(_row("seats handed to a bot", len(reasons)) + f"  ({told})")
    lengths = sorted(g.minutes for g in games if g.minutes is not None)
    if lengths:
        quarters = statistics.quantiles(lengths, n=4) if len(lengths) > 1 else lengths * 3
        lines.append(
            _row("minutes a game takes", round(statistics.median(lengths)))
            + f"  (middle half {quarters[0]:.0f} to {quarters[2]:.0f};"
            f" {len(lengths)} finished games)"
        )

    if not pilot:
        primary = [g for g in corpus if g.primary]
        ours = sum(g.people == "group 2" for g in primary)
        handed = sum(bool(g.handovers) for g in corpus)
        lines += [
            "",
            "Analysis sets (of the corpus)",
            _row("primary set", len(primary))
            + f"  ({_share(len(primary), len(corpus))} of corpus; group 1: {len(primary) - ours},"
            f" group 2: {ours})",
            _row("held-out test set", ours) + "  (group 2's primary games)",
            _row("with a bot handover", handed) + f"  ({_share(handed, len(corpus))} of corpus)",
            _row("joined as a room", sum(not g.solo for g in corpus)),
            _row("a yes to note-taking", sum(g.note_yes for g in corpus)),
            _row("a note answer missing", sum(g.note_missing for g in corpus)),
            _row("finished", sum(g.finished for g in corpus))
            + f"  (the rest reached {UNFINISHED_AT:,} asks, R.8.2)",
        ]

    weeks = sorted({g.week for g in games})
    if weeks and not pilot:
        head = "corpus  primary  group 2 primary  with a handover"
        lines += ["", f"  {'Week, analysis sets':<24}{head}"]
        for week in weeks:
            kept = [g for g in corpus if g.week == week]
            first = [g for g in kept if g.primary]
            handed = sum(bool(g.handovers) for g in kept)
            lines.append(
                f"  {_day(week) + ' - ' + _day(week + timedelta(days=6)):<24}{len(kept):>6}"
                f"{len(first):>9}{sum(g.people == 'group 2' for g in first):>17}"
                f"{f'{handed} ({_share(handed, len(kept))})':>17}"
            )
    if weeks:
        lines += ["", f"  {'Week (Mon - Sun)':<24}corpus  started  group 2 tables  bot held a seat"]
        for week in weeks:
            mine = [g for g in games if g.week == week]
            kept = [g for g in mine if g.standing == "exported"]
            label = f"{_day(week)} - {_day(week + timedelta(days=6))}"
            note = "  (so far)" if week + timedelta(days=6) >= today else ""
            lines.append(
                f"  {label:<24}{len(kept):>6}{len(mine):>9}{sum(g.cohort_table for g in mine):>16}"
                f"{sum(g.bot for g in kept):>17}{note}"
            )

    if not pilot:
        full = [w for w in weeks if w >= FIRST_FULL_WEEK and w + timedelta(days=6) < today]
        by_week = {w: sum(g.week == w and g.standing == "exported" for g in games) for w in full}
        lines += ["", f"Pace: {WEEKLY} corpus games a week reach {TARGET:,} by {_day(LAST_DAY)}."]
        if full:
            last = full[-1]
            short = by_week[last] < WEEKLY
            lines.append(
                f"  last full week ({_day(last)}): {by_week[last]}" + ("  short" if short else "")
            )
            recent = [by_week[w] for w in full[-2:]]
            weeks_left = max(0, (LAST_DAY - today).days + 1) / 7
            ahead = len(corpus) + statistics.mean(recent) * weeks_left
            rate = "last week's rate" if len(recent) == 1 else "last two weeks' rate"
            lines.append(f"  at the {rate}: about {ahead:,.0f} by the last day")
            if len(recent) == 2 and all(n < WEEKLY for n in recent):
                lines.append(
                    "  Two full weeks in a row short: add a Friday night (docs/recruitment.md §3)."
                )
        else:
            lines.append("  no full week yet")

    if size is not None:
        disk = DISK_GB["pilot" if pilot else "study"] * 1024**3
        used = size / disk
        lines += [
            "",
            "Database",
            _row("size, MB", round(size / 1024**2)) + f"  ({used:.0%} of the disk)",
        ]
        if corpus and not pilot:
            at_target = size / len(corpus) * TARGET
            lines.append(f"  at {TARGET:,} corpus games, about {at_target / 1024**2:,.0f} MB")
        if used >= FULL:
            lines.append(
                f"  past {FULL:.0%}: raise diskSizeGB in render.yaml (docs/runbooks/collection.md)"
            )

    recent_days = [today - timedelta(days=d) for d in range(DAYS_SHOWN - 1, -1, -1)]
    played = [d for d in recent_days if any(g.day == d for g in games)]
    if played:
        lines += ["", f"  {f'Day (last {DAYS_SHOWN} days)':<24}corpus  started"]
        for day in played:
            mine = [g for g in games if g.day == day]
            kept = sum(g.standing == "exported" for g in mine)
            lines.append(f"  {_day(day):<24}{kept:>6}{len(mine):>9}")
    return lines


def main(argv: list[str] | None = None, engine: Engine | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m fish_server.stats", description="How the study is going."
    )
    parser.parse_args(argv)
    current = consent_version()
    engine = engine or create_engine(database_url(), poolclass=pool.NullPool)
    try:
        with engine.connect() as conn:
            people, games, today = read(conn, current, collection_days())
            size = database_bytes(conn)
    finally:
        engine.dispose()
    print("\n".join(report(people, games, today, current, size)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
