"""The synthetic set's record, ``fish-synthetic-v1``: bot-only games under environment mechanics
(T5.4; docs/synthetic.md).

One game as plain data, ready for JSON: the game record of ``fish_rules.record`` (ruleset, action
encoding, seed, outcome, winner, actions), so ``replay_record`` replays it, plus:

- ``synthetic``: ``"fish-synthetic-v1"``;
- ``seats``: six entries, seat 0 first, each ``agent`` (its frozen version, ``b0-v1``),
  ``memory`` and ``k``, written as a bot's seat in the corpus (docs/corpus.md §4).

Every agent draws only from its game's seed, so a record's seed and seats decide its actions:
``play`` makes a record from them, and ``remake`` plays them again and compares. There are no
times: a bot in the environment has none.

``read_record`` checks every field and replays the game. Files are JSON Lines, one game a line,
gzipped: ``write_games``, ``read_games``. ``content_digest`` names a file by its uncompressed
bytes, which are the same on every machine; compressed bytes depend on the compressor.
"""

import gzip
import hashlib
import json
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, cast

from fish_agents.b0 import B0, B0_VERSION
from fish_agents.b1 import B1_VERSION, b1
from fish_agents.b2 import B2_VERSION, b2
from fish_agents.base import Agent
from fish_agents.memory import NONE, MemorySetting
from fish_agents.play import play_game
from fish_rules.cards import NUM_SEATS
from fish_rules.codec import action_from_data
from fish_rules.events import Action, AssignTimeout, ChoiceTimeout
from fish_rules.record import replay_record
from fish_rules.state import Outcome, State

SYNTHETIC: Final = "fish-synthetic-v1"
"""Names this record format. A change of shape or meaning needs a new name."""

_AGENTS: Final[Mapping[str, Callable[[MemorySetting], Agent]]] = {
    B0_VERSION: lambda _: B0(),
    B1_VERSION: b1,
    B2_VERSION: b2,
}
_KEYS: Final = frozenset(
    {"synthetic", "seats", "ruleset", "action_encoding", "seed", "outcome", "winner", "actions"}
)
_SEAT_KEYS: Final = frozenset({"agent", "memory", "k"})


class SyntheticError(ValueError):
    """A synthetic record is malformed, or its bots do not play the game it records."""


@dataclass(frozen=True, slots=True)
class Player:
    """The bot in a seat: a frozen agent version and what it remembers. B0 looks at nothing
    but its legal actions, so its memory is always ``none``: one bot, one name."""

    agent: str
    memory: MemorySetting = NONE

    def __post_init__(self) -> None:
        if self.agent not in _AGENTS:
            raise SyntheticError(f"agent is one of {sorted(_AGENTS)}, got {self.agent!r}")
        if self.agent == B0_VERSION and self.memory != NONE:
            raise SyntheticError(f"{B0_VERSION} has memory none, not {self.memory}")

    def build(self) -> Agent:
        """The agent, new, ready to play."""
        return _AGENTS[self.agent](self.memory)

    def as_data(self) -> dict[str, object]:
        """The seat as a record writes it."""
        return {"agent": self.agent, **self.memory.as_corpus()}


@dataclass(frozen=True, slots=True)
class SyntheticGame:
    """A record that has been checked and replayed."""

    seed: int
    players: tuple[Player, ...]
    actions: tuple[Action, ...]
    final: State

    @property
    def finished(self) -> bool:
        """Whether a team won; if not, the game stopped at 1,000 asks (R.8.2)."""
        return self.final.outcome is Outcome.FINISHED


def play(players: Sequence[Player], seed: int) -> dict[str, object]:
    """The record of the game from ``seed`` with ``players[s]`` in seat ``s``."""
    if len(players) != NUM_SEATS:
        raise SyntheticError(f"a game has {NUM_SEATS} players, got {len(players)}")
    record = play_game([player.build() for player in players], seed)
    return {"synthetic": SYNTHETIC, "seats": [p.as_data() for p in players], **record}


def _object(value: object, what: str, keys: frozenset[str]) -> Mapping[str, object]:
    if not isinstance(value, dict):
        raise SyntheticError(f"{what} is an object, got {value!r}")
    data = cast("Mapping[str, object]", value)
    if frozenset(data) != keys:
        raise SyntheticError(f"{what} has keys {sorted(data)}; expected {sorted(keys)}")
    return data


def _player(value: object, seat: int) -> Player:
    data = _object(value, f"seat {seat}", _SEAT_KEYS)
    if not isinstance(data["agent"], str):
        raise SyntheticError(f"seat {seat}: agent is a string, got {data['agent']!r}")
    try:
        return Player(data["agent"], MemorySetting.from_corpus(data["memory"], data["k"]))
    except ValueError as error:
        raise SyntheticError(f"seat {seat}: {error}") from error


def read_record(value: object) -> SyntheticGame:
    """Check a record and replay it. Raises ``SyntheticError`` for a malformed field or a game
    that is not over, and ``replay_record``'s ValueErrors for wrong versions, an illegal action
    or a wrong outcome. That its bots would play it so is ``remake``'s to check."""
    if isinstance(value, dict) and "synthetic" in value and value["synthetic"] != SYNTHETIC:
        raise SyntheticError(f"synthetic is {SYNTHETIC!r}, got {value['synthetic']!r}")
    data = _object(value, "a synthetic record", _KEYS)
    seats = data["seats"]
    if not isinstance(seats, list) or len(cast("list[object]", seats)) != NUM_SEATS:
        raise SyntheticError(f"seats is a list of {NUM_SEATS}, got {seats!r}")
    players = tuple(_player(seat, n) for n, seat in enumerate(cast("list[object]", seats)))
    final = replay_record(data)
    if final.outcome is None:
        raise SyntheticError("the game is not over")
    actions = tuple(
        action_from_data(a) for a in cast("list[Mapping[str, object]]", data["actions"])
    )
    if any(isinstance(action, AssignTimeout | ChoiceTimeout) for action in actions):
        raise SyntheticError("nobody runs out of time in the environment")
    return SyntheticGame(int(cast("str", data["seed"])), players, actions, final)


def remake(record: Mapping[str, object]) -> None:
    """Play ``record``'s seats from its seed again; ``SyntheticError`` unless it comes out the
    same, action for action."""
    game = read_record(record)
    if play(game.players, game.seed) != record:
        raise SyntheticError(f"the bots of game {game.seed} play it differently")


def as_line(record: Mapping[str, object]) -> bytes:
    """``record`` as one line of a file: compact JSON with sorted keys, so equal records are
    equal bytes."""
    text = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return text.encode("ascii") + b"\n"


def write_games(path: Path, records: Iterable[Mapping[str, object]]) -> str:
    """Write ``records`` to ``path``, gzipped JSON Lines, in order, and return the file's
    ``content_digest``. The file appears only once complete: a stopped run leaves none."""
    partial = path.with_name(path.name + ".partial")
    digest = hashlib.sha256()
    with partial.open("wb") as raw, gzip.GzipFile("", "wb", fileobj=raw, mtime=0) as file:
        for record in records:
            line = as_line(record)
            digest.update(line)
            file.write(line)
    partial.replace(path)
    return digest.hexdigest()


def read_games(path: Path) -> Iterator[SyntheticGame]:
    """Every game in ``path``, checked and replayed, in file order. Raises ``SyntheticError``
    naming the first line that does not read."""
    with gzip.open(path, "rb") as file:
        for number, line in enumerate(file, start=1):
            try:
                yield read_record(json.loads(line))
            except ValueError as error:
                raise SyntheticError(f"{path.name} line {number}: {error}") from error


def content_digest(path: Path) -> str:
    """SHA-256 of ``path``'s uncompressed bytes, in hex."""
    with gzip.open(path, "rb") as file:
        digest = hashlib.sha256()
        while block := file.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()
