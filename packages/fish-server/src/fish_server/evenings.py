"""Which corpus games were played on the same evening (D191, D192; docs/shared-tables.md §7).

    python -m fish_server.evenings --counts
    python -m fish_server.evenings --out /tmp/evenings.csv

**Counts.** ``--counts`` prints how many games the held-out group and the others played on each of
their evenings, as JSON, and writes nothing. Primary games only (docs/corpus.md §6), mixed games
left out. The evenings that both groups played on come first, in the same order for both. The
order is by the numbers themselves, the largest first, so it does not say when an evening was, and
the same games always give the same text. The counts are not private: they hold no seed and no date.

**The file.** The export keeps a game's month and nothing finer, and the evening check needs to know
which games go together. So ``--out`` writes one line for each game of the corpus: its deal seed
and the number of its evening. **It is private.** The released corpus has the seeds too, so the two
together say which released games share an evening. It is never released, it is used for that check
alone, and it is deleted with the laptop's copy of the corpus by 30 June 2027
(docs/runbooks/backups.md §4).

An evening is the day a game started, Eastern time, each day running from 6 am to 6 am. Evenings
are numbered in random order and the lines are in order of seed, so neither says when a game was
played. The file holds no date, clock time, person or internal id.

Write it straight after the frozen export (docs/runbooks/collection.md §7): the games it counts must
be the export's ``exported``. Two corpus games with one seed cannot be told apart in the file, so
it refuses them.
"""

import argparse
import json
import secrets
import sys
import uuid
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Final

from sqlalchemy import Connection, Engine, create_engine, pool, text

from fish_server.corpus_export import Days, membership, sha256
from fish_server.opening import EASTERN
from fish_server.settings import collection_days, consent_version, database_url
from fish_server.stats import read

HEADER: Final = "seed,evening"
_STARTED: Final = f"""
    SELECT game_id, seed,
           ((started_at AT TIME ZONE '{EASTERN.key}') - interval '6 hours')::date AS evening
    FROM games
"""


class EveningsError(Exception):
    """The games cannot be told apart by their seeds."""


def evenings(conn: Connection, days: Days | None = None) -> dict[int, int]:
    """Each corpus game's seed and the number of its evening, from 1; ``days`` as for
    ``membership``."""
    standing = membership(conn, days)
    played: dict[int, date] = {}
    for row in conn.execute(text(_STARTED)):
        game: uuid.UUID = row.game_id
        if standing[game] != "exported":
            continue
        if int(row.seed) in played:
            raise EveningsError(f"two corpus games have the seed {row.seed}")
        played[int(row.seed)] = row.evening
    order = sorted(set(played.values()))
    secrets.SystemRandom().shuffle(order)
    number = {evening: n for n, evening in enumerate(order, start=1)}
    return {seed: number[played[seed]] for seed in sorted(played)}


def counts(conn: Connection, current: str, days: Days | None = None) -> dict[str, object]:
    """The games on each evening, as ``--counts`` prints them; ``current`` is the consent version,
    for ``stats.read``."""
    when = {row.game_id: row.evening for row in conn.execute(text(_STARTED))}
    ours: Counter[date] = Counter()
    others: Counter[date] = Counter()
    _, stored, _ = read(conn, current, days)
    for game in stored:
        if game.primary and game.people != "mixed":
            (ours if game.people == "group 2" else others)[when[game.id]] += 1
    both = sorted(((ours[n], others[n]) for n in ours.keys() & others.keys()), reverse=True)
    return {
        "cohort": [a for a, _ in both]
        + sorted((ours[n] for n in ours.keys() - others.keys()), reverse=True),
        "others": [b for _, b in both]
        + sorted((others[n] for n in others.keys() - ours.keys()), reverse=True),
        "shared": len(both),
    }


def main(argv: list[str] | None = None, engine: Engine | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m fish_server.evenings",
        description="Which corpus games share an evening: the counts, or the private file.",
    )
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--counts", action="store_true", help="print the games on each evening")
    what.add_argument("--out", type=Path, help="a new CSV file, private")
    args = parser.parse_args(argv)
    out: Path | None = args.out
    if out is not None and out.exists():
        parser.error(f"{out} exists; refusing to overwrite it")
    engine = engine or create_engine(database_url(), poolclass=pool.NullPool)
    try:
        with engine.connect() as conn:
            conn.execution_options(isolation_level="REPEATABLE READ")
            if out is None:
                print(json.dumps(counts(conn, consent_version(), collection_days())))
                return 0
            found = evenings(conn, collection_days())
    except EveningsError as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    lines = [HEADER, *(f"{seed},{evening}" for seed, evening in found.items())]
    out.touch(mode=0o600)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"games: {len(found)}")
    print(f"evenings: {len(set(found.values()))}")
    print(f"sha256: {sha256(out)}")
    print("This file is private: never release it (D192).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
