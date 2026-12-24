"""The corpus export, read by game set, with the test sets locked (docs/corpus.md §6; D141,
D145).

``read_export(path)`` reads an export written by ``fish_server.corpus_export``, gzipped
(``.gz``) or plain JSON Lines, checking and replaying every record. Everything that trains,
tunes, selects or evaluates a model reads human games through ``load``:

- ``load(path, sets)`` returns the games of the named sets, in file order. Asking for a test
  set (``test`` or ``cohort-test``) raises ``LockedSetError`` unless ``unlock`` is ``UNLOCK``,
  which only the S11 analysis passes (D141: no behavioural analysis, outcome metric, model
  evaluation, feature selection, tuning or other research decision uses a test set before
  then). ``mixed`` games are in no set and cannot be loaded.
- ``sizes(path)`` counts the games in every set, the test sets included: the realized sizes
  are reported, and a count is not an outcome.
- ``cohort_counts(path)`` counts each held-out player's games in the cohort test set (its
  primary-set games by default), for the projection of the cohort's equivalence margin (D147)
  and for watching how unevenly the cohort plays (D149, D151). It returns counts only, sorted,
  without pseudonyms, and reads no outcome, so it needs no unlocking.
- ``participation(path)`` counts the same for both groups, and how many of each person's
  corpus games are in the primary set (MMA9; docs/selection.md). Also counts only.
"""

import gzip
import json
from collections import Counter
from collections.abc import Collection, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Final

from fish_rules.corpus import CorpusGame, analysis_flags, read_corpus_record
from fish_rules.partition import GAME_SETS, LOCKED, GameSet, game_set

UNLOCK: Final = "S11: the test sets are opened"
"""The one value of ``unlock`` that reads a test set. Only the S11 analysis passes it."""


class LockedSetError(PermissionError):
    """A test set was asked for before the S11 analysis."""


def _open(path: Path) -> IO[str]:
    if path.name.endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8")
    return path.open(encoding="utf-8")


def read_export(path: Path) -> Iterator[CorpusGame]:
    """Every game in the export at ``path``, checked and replayed, in file order. Raises
    ValueError naming the first line that does not read."""
    with _open(path) as file:
        for number, line in enumerate(file, start=1):
            try:
                yield read_corpus_record(json.loads(line))
            except (ValueError, KeyError, TypeError) as error:
                raise ValueError(f"{path.name} line {number}: {error}") from error


def load(path: Path, sets: Collection[GameSet], *, unlock: str | None = None) -> list[CorpusGame]:
    """The games of ``sets`` in the export at ``path``, in file order."""
    wanted = frozenset(sets)
    unknown = wanted - frozenset(GAME_SETS)
    if unknown or not wanted:
        raise ValueError(f"sets must be some of {GAME_SETS}, got {sorted(sets)}")
    if "mixed" in wanted:
        raise ValueError("mixed games are in no set (docs/corpus.md §6) and cannot be loaded")
    locked = wanted & LOCKED
    if locked and unlock != UNLOCK:
        raise LockedSetError(
            f"{sorted(locked)} locked until the S11 analysis (D141); counts are in sizes()"
        )
    return [game for game in read_export(path) if game_set(game) in wanted]


def sizes(path: Path) -> dict[GameSet, int]:
    """How many games of the export at ``path`` are in each set, every set listed."""
    counts = Counter(game_set(game) for game in read_export(path))
    return {name: counts[name] for name in GAME_SETS}


@dataclass(frozen=True, slots=True)
class CohortCounts:
    """How often the held-out cohort's players played in its test set: counts, not outcomes."""

    games: int
    games_per_player: tuple[int, ...]
    """Each player's number of games, largest first; no pseudonyms."""

    @property
    def players(self) -> int:
        return len(self.games_per_player)

    @property
    def effective_players(self) -> float:
        """(Σ m)² / Σ m², the number of equally active players with the same spread."""
        squares = sum(m * m for m in self.games_per_player)
        return sum(self.games_per_player) ** 2 / squares if squares else 0.0


def cohort_counts(path: Path, *, primary_only: bool = True) -> CohortCounts:
    """Each person's number of games in the cohort test set of the export at ``path``: by
    default only its primary-set games as the record decides them (finished, solo, no bot, no
    yes to the note question; docs/corpus.md §6), RQ1's analysis set."""
    per_person: Counter[str] = Counter()
    games = 0
    for game in read_export(path):
        if game_set(game) != "cohort-test":
            continue
        if primary_only and not analysis_flags(game).primary:
            continue
        games += 1
        per_person.update({seat.person for seat in game.seats if seat.person is not None})
    return CohortCounts(games, tuple(sorted(per_person.values(), reverse=True)))


@dataclass(frozen=True, slots=True)
class Participation:
    """How often one group's people played: counts, not outcomes. Each entry is one person's
    ``(corpus games, primary games)``, most corpus games first; no pseudonyms."""

    games: tuple[tuple[int, int], ...]

    @property
    def people(self) -> int:
        return len(self.games)

    @property
    def never_primary(self) -> int:
        """People with corpus games but none in the primary set."""
        return sum(primary == 0 for _, primary in self.games)

    def counts(self, *, primary: bool) -> tuple[int, ...]:
        """Each person's number of games, largest first, people with none left out."""
        picked = (p if primary else c for c, p in self.games)
        return tuple(sorted((n for n in picked if n), reverse=True))


def participation(path: Path) -> dict[str, Participation]:
    """Both groups' participation in the export at ``path``: ``group 1`` and ``group 2`` (the
    held-out cohort). Every game counts for each person in it, mixed games too, and group 1's
    three splits are never separated, so nothing here describes a test set by itself."""
    corpus: Counter[tuple[bool, str]] = Counter()
    primary: Counter[tuple[bool, str]] = Counter()
    for game in read_export(path):
        people = [(bool(s.cohort), s.person) for s in game.seats if s.person is not None]
        corpus.update(people)
        if analysis_flags(game).primary:
            primary.update(people)
    return {
        name: Participation(
            tuple(
                sorted(
                    ((n, primary[key]) for key, n in corpus.items() if key[0] == held_out),
                    reverse=True,
                )
            )
        )
        for name, held_out in (("group 1", False), ("group 2", True))
    }
