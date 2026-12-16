"""The game sets of the corpus (docs/corpus.md §6; D141 as amended by D145).

Every corpus game is in exactly one game set:

- ``cohort-test``: every person in it is in the held-out cohort;
- ``mixed``: it has both cohort and other people (possible only through group joins). It is
  in no set: not the cohort test set, not training, validation or the in-population test set.
  Mixed games are counted and reported;
- otherwise ``train``, ``validation`` or ``test``, the in-population split, decided by the
  game's deal seed alone (``split_of``).

The split hashes the seed with SHA-256:

    u = the first 8 bytes, big-endian, of SHA-256(PARTITION || PARTITION_SEED || seed)

where ``PARTITION`` is the ASCII bytes of ``"fish-partition-v1"`` and both seeds are 8 bytes
big-endian. The game is in ``train`` if u < ``TRAIN_BELOW`` (70% of 2^64), ``validation`` if
u < ``VALIDATION_BELOW`` (85%), and ``test`` otherwise: 70/15/15 in expectation. A game's set
depends only on its own seed and people, so adding, excluding or withdrawing a game moves no
other game, and anyone can recompute the split from a released record, whose deal seed is
published and permanent.

FROZEN as ``fish-partition-v1``. ``PARTITION_SEED`` is not drawn but derived from the name:
the first 8 bytes, big-endian, of SHA-256 of the ASCII bytes ``fish-partition-v1``. Nobody
chose it, so nobody could have tried seeds until the allocation of the games already
collected looked good, and anyone can check it. Changing the hash, the encoding, the seed or
the thresholds reassigns games: it needs a new name and a decision.

Two games with the same deal seed (the integrity check ``seeds`` flags them) always land in
the same set, so one deal can never be in both training and a test set.
"""

import hashlib
from typing import Final, Literal

from fish_rules.corpus import CorpusGame, analysis_flags

PARTITION: Final = "fish-partition-v1"
"""Names this partition. Recorded with the seed in the registration and the data sheet."""

PARTITION_SEED: Final = 4550962349483549771
"""The first 8 bytes, big-endian, of SHA-256(b"fish-partition-v1"): derived, not chosen."""

TRAIN_BELOW: Final = (70 << 64) // 100
"""u below this is ``train``: 70% of 2^64, rounded down."""

VALIDATION_BELOW: Final = (85 << 64) // 100
"""u at or above ``TRAIN_BELOW`` and below this is ``validation``: the next 15%."""

type Split = Literal["train", "validation", "test"]
type GameSet = Literal["train", "validation", "test", "cohort-test", "mixed"]

SPLITS: Final[tuple[Split, ...]] = ("train", "validation", "test")
GAME_SETS: Final[tuple[GameSet, ...]] = ("train", "validation", "test", "cohort-test", "mixed")
LOCKED: Final[frozenset[GameSet]] = frozenset({"test", "cohort-test"})
"""The test sets, locked until the S11 analysis (D141)."""

_U64: Final = 1 << 64


def _u64(value: object, what: str) -> bytes:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{what} must be an int, got {type(value).__name__}")
    if not 0 <= value < _U64:
        raise ValueError(f"{what} must be in [0, 2**64), got {value}")
    return value.to_bytes(8, "big")


def split_point(seed: int) -> int:
    """u for the game with deal seed ``seed``: an integer in [0, 2^64)."""
    digest = hashlib.sha256(
        PARTITION.encode("ascii") + _u64(PARTITION_SEED, "PARTITION_SEED") + _u64(seed, "seed")
    ).digest()
    return int.from_bytes(digest[:8], "big")


def split_of(seed: int) -> Split:
    """The in-population split of the game with deal seed ``seed``."""
    u = split_point(seed)
    if u < TRAIN_BELOW:
        return "train"
    if u < VALIDATION_BELOW:
        return "validation"
    return "test"


def game_set(game: CorpusGame) -> GameSet:
    """The set ``game`` is in: by its people's cohort flags first, then by its seed. Raises
    ValueError for a game with no person, which is never a corpus game (docs/corpus.md §6)."""
    if all(seat.person is None for seat in game.seats):
        raise ValueError("a game with no person is not a corpus game and is in no set")
    flags = analysis_flags(game)
    if flags.mixed_cohort:
        return "mixed"
    if flags.all_cohort:
        return "cohort-test"
    return split_of(game.seed)
