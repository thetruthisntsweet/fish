"""The synthetic set on disk: files of games, and the manifest that names them (T5.4;
docs/synthetic.md §4).

A part of the mix (``fish_research.mix``) is kept as shards, files of ``SHARD`` games in seed
order: ``mixed-train-00000.jsonl.gz`` holds the part's first 250. ``make_shard`` plays one.
A shard depends only on its name, so shards can be made in any order, by any number of
processes, over several runs, and come out the same.

``check_shard`` reads a shard back from disk: every game replayed, from the seed the mix puts
there, with the bots the mix seats, and one in ``REMAKE_EVERY`` played again by its bots and
compared. ``manifest`` lists every shard with what was found and the SHA-256 of its uncompressed
bytes, and holds nothing that depends on the machine or the run, so one digest, the manifest's,
names the whole set. ``load`` reads a part's games back, refusing a shard that is not the
manifest's.
"""

import hashlib
import json
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass
from itertools import islice
from pathlib import Path
from typing import Final

from fish_research.mix import MIX, Part, check
from fish_research.synthetic import (
    SYNTHETIC,
    SyntheticError,
    SyntheticGame,
    content_digest,
    play,
    read_games,
    remake,
    write_games,
)
from fish_rules.codec import ACTION_ENCODING
from fish_rules.events import Ask
from fish_rules.version import RULESET_VERSION

SHARD: Final = 250
"""Games in a shard: a few minutes of one core for a mixed one, which is what a stopped run can
lose."""
REMAKE_EVERY: Final = 100
"""``check_shard`` plays one game in this many again."""
MANIFEST: Final = "manifest.json"
SET_SHA256: Final = "c6980ef0e34271127402e7467bf44e639494886d177dd4bdc7e4fa6cd601626c"
"""The set made on 23 December 2026: 225,000 games, all of the mix. Its manifest is
docs/synthetic-manifest.json. A set with more games has another."""


@dataclass(frozen=True, slots=True)
class Shard:
    """The ``size`` games of ``part`` after its first ``number`` times ``size``, or as many as are
    left."""

    part: Part
    number: int
    size: int = SHARD

    @property
    def seeds(self) -> range:
        start = self.number * self.size
        return self.part.seeds[start : start + self.size]

    @property
    def file(self) -> str:
        return f"{self.part.name}-{self.number:05d}.jsonl.gz"


@dataclass(frozen=True, slots=True)
class Checked:
    """What a shard on disk was found to hold."""

    file: str
    part: str
    first_seed: int
    games: int
    finished: int
    asks: int
    sha256: str


def shards(part: Part, games: int | None = None, size: int = SHARD) -> list[Shard]:
    """The shards of ``part``, or of its first ``games`` games."""
    count = part.games if games is None else min(games, part.games)
    if count % size:
        raise ValueError(f"{part.name}: {count} games do not fill shards of {size}")
    return [Shard(part, n, size) for n in range(count // size)]


def make_shard(directory: Path, shard: Shard) -> None:
    """Play ``shard`` and write it. The file appears only once every game is in it."""
    records = (play(shard.part.players(seed), seed) for seed in shard.seeds)
    write_games(directory / shard.file, records)


def check_shard(directory: Path, shard: Shard, remake_every: int = REMAKE_EVERY) -> Checked:
    """Read ``shard`` back and check every game; ``SyntheticError`` names the first fault."""
    path = directory / shard.file
    games = finished = asks = 0
    seeds = iter(shard.seeds)
    for game in read_games(path):
        expected = next(seeds, None)
        if game.seed != expected:
            raise SyntheticError(f"{path.name}: game {game.seed} where {expected} belongs")
        check(game)
        if games % remake_every == 0:
            remake(game)
        games += 1
        finished += game.finished
        asks += sum(isinstance(action, Ask) for action in game.actions)
    if games != len(shard.seeds):
        raise SyntheticError(f"{path.name}: {games} games, not {len(shard.seeds)}")
    return Checked(
        file=shard.file,
        part=shard.part.name,
        first_seed=shard.seeds[0],
        games=games,
        finished=finished,
        asks=asks,
        sha256=content_digest(path),
    )


def manifest(checked: Iterable[Checked]) -> bytes:
    """The manifest of the shards ``checked``, in the order given: canonical JSON, the same
    bytes on every machine."""
    data = {
        "synthetic": SYNTHETIC,
        "mix": MIX,
        "ruleset": RULESET_VERSION,
        "action_encoding": ACTION_ENCODING,
        "shards": [asdict(shard) for shard in checked],
    }
    return json.dumps(data, sort_keys=True, indent=1).encode("ascii") + b"\n"


def write_manifest(directory: Path, checked: Iterable[Checked]) -> str:
    """Write the manifest beside the shards and return its SHA-256, which names the set."""
    data = manifest(checked)
    partial = directory / (MANIFEST + ".partial")
    partial.write_bytes(data)
    partial.replace(directory / MANIFEST)
    return hashlib.sha256(data).hexdigest()


def read_manifest(directory: Path) -> tuple[list[Checked], str]:
    """The manifest in ``directory``: its shards and its SHA-256. ``SyntheticError`` if it was
    made for another format, mix, ruleset or action encoding than this code's."""
    data = (directory / MANIFEST).read_bytes()
    checked = [Checked(**shard) for shard in json.loads(data)["shards"]]
    if manifest(checked) != data:
        raise SyntheticError(f"{directory / MANIFEST} is not one this code writes")
    return checked, hashlib.sha256(data).hexdigest()


def require_set(directory: Path) -> None:
    """Refuse a directory whose manifest is not the set's (``SET_SHA256``), so that a model is
    trained on the set its paper names. ``load`` then checks each file as it reads it."""
    named = read_manifest(directory)[1]
    if named != SET_SHA256:
        raise SyntheticError(f"{directory} holds set {named}, not {SET_SHA256}")


def load(directory: Path, part: Part, games: int | None = None) -> Iterator[SyntheticGame]:
    """The first ``games`` games of ``part`` (None: all the manifest lists), in seed order,
    each replayed. ``SyntheticError`` if a shard is not the manifest's, or there are too few."""
    left = games
    for shard in read_manifest(directory)[0]:
        if shard.part != part.name or left == 0:
            continue
        path = directory / shard.file
        if content_digest(path) != shard.sha256:
            raise SyntheticError(f"{path.name} is not the file the manifest names")
        for game in islice(read_games(path), left):
            yield game
            left = left and left - 1
    if left:
        raise SyntheticError(f"the set holds {left} fewer games of {part.name} than asked for")
