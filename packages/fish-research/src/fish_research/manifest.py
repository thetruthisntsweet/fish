"""Manifests: which export, and which games of it, a model or a recorded number used
(docs/corpus.md §6; D144, D146).

A manifest names the export file (its name, its SHA-256 and the date it was exported), the
partition and the game sets that were read, and the deal seed of every game used. The deal
seed is permanent and is in every record (D145), so a manifest can be checked against any
later export without the server:

- ``make(export, sets, games, exported)`` builds the manifest of ``games`` read from the
  export at ``export`` (normally ``fish_research.splits.load``'s result);
- ``write`` and ``read`` store it as JSON beside the model or number it describes;
- ``check(manifest, against)`` fails if any game it lists is missing from the export at
  ``against``. A game leaves the corpus when a person in it withdraws, when it is excluded
  after a fault, or when it is removed after the freeze, so checking against the newest export
  catches all three. With ``frozen`` (the frozen export's SHA-256) it also fails unless the
  manifest was made from that very file: every model and number behind a result, a decision
  or the release comes from the frozen export alone (D144).

``scripts/check_manifest.py`` runs ``check`` from the command line, before any result is
computed and again before release.
"""

import hashlib
import json
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Final, cast

from fish_research.splits import read_export
from fish_rules.corpus import CorpusGame
from fish_rules.partition import GAME_SETS, PARTITION, GameSet

MANIFEST: Final = "fish-manifest-v1"
"""Names this file format."""


class ManifestError(ValueError):
    """A manifest is malformed, or it fails its check."""


@dataclass(frozen=True)
class Manifest:
    """What one model or recorded number was made from."""

    export_name: str
    export_sha256: str
    exported: date
    partition: str
    sets: tuple[GameSet, ...]
    seeds: tuple[int, ...]
    """Deal seeds of the games used, ascending, each once."""


def sha256(path: Path) -> str:
    """The SHA-256 of the file at ``path``, in hex."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def make(
    export: Path, sets: Collection[GameSet], games: Iterable[CorpusGame], exported: date
) -> Manifest:
    """The manifest of ``games``, read from the export at ``export`` exported on ``exported``.
    Raises ManifestError if the same seed appears twice: one game, one entry."""
    seeds = [game.seed for game in games]
    if len(set(seeds)) != len(seeds):
        raise ManifestError("a deal seed appears twice; the integrity check `seeds` flags it")
    if not sets or not set(sets) <= set(GAME_SETS):
        raise ManifestError(f"sets must be some of {GAME_SETS}, got {sorted(sets)}")
    return Manifest(
        export_name=export.name,
        export_sha256=sha256(export),
        exported=exported,
        partition=PARTITION,
        sets=tuple(sorted(set(sets), key=GAME_SETS.index)),
        seeds=tuple(sorted(seeds)),
    )


def write(manifest: Manifest, path: Path) -> None:
    """Write ``manifest`` to ``path`` as JSON, refusing to overwrite a file."""
    data = {
        "manifest": MANIFEST,
        "export": {
            "name": manifest.export_name,
            "sha256": manifest.export_sha256,
            "exported": manifest.exported.isoformat(),
        },
        "partition": manifest.partition,
        "sets": list(manifest.sets),
        "seeds": [str(seed) for seed in manifest.seeds],
    }
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, indent=1)
        file.write("\n")


def read(path: Path) -> Manifest:
    """The manifest at ``path``. Raises ManifestError if it is malformed."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["manifest"] != MANIFEST:
            raise ManifestError(f"manifest is {MANIFEST!r}, got {data['manifest']!r}")
        export = data["export"]
        sets = tuple(data["sets"])
        if not sets or not set(sets) <= set(GAME_SETS):
            raise ManifestError(f"sets must be some of {GAME_SETS}, got {sets}")
        seeds = tuple(int(s) for s in data["seeds"])
        if list(seeds) != sorted(set(seeds)):
            raise ManifestError("seeds must be ascending, each once")
        return Manifest(
            export_name=str(export["name"]),
            export_sha256=str(export["sha256"]),
            exported=date.fromisoformat(export["exported"]),
            partition=str(data["partition"]),
            sets=cast(tuple[GameSet, ...], sets),
            seeds=seeds,
        )
    except (KeyError, TypeError, ValueError) as error:
        if isinstance(error, ManifestError):
            raise
        raise ManifestError(f"{path.name}: {error}") from error


def missing(manifest: Manifest, against: Path) -> tuple[int, ...]:
    """The seeds in ``manifest`` that are not in the export at ``against``, ascending."""
    present = {game.seed for game in read_export(against)}
    return tuple(seed for seed in manifest.seeds if seed not in present)


def check(manifest: Manifest, against: Path, *, frozen: str | None = None) -> None:
    """Raise ManifestError unless every game in ``manifest`` is still in the export at
    ``against``, it uses this module's partition, and (with ``frozen``) it was made from the
    frozen export whose SHA-256 is ``frozen``."""
    if manifest.partition != PARTITION:
        raise ManifestError(f"made under {manifest.partition!r}, not {PARTITION!r}")
    if frozen is not None and manifest.export_sha256 != frozen:
        raise ManifestError(
            f"made from {manifest.export_name} ({manifest.export_sha256[:12]}), "
            f"not the frozen export ({frozen[:12]}): a development artifact (D144)"
        )
    gone = missing(manifest, against)
    if gone:
        raise ManifestError(
            f"{len(gone)} of its {len(manifest.seeds)} games are no longer in {against.name} "
            "(withdrawn, excluded or removed): do not use it; retrain or recompute (D144)"
        )
