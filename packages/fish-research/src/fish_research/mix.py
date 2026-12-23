"""The synthetic set's mix, ``fish-mix-v1``: which bots play which game (D159; docs/synthetic.md).

The set has seven parts. Each has a range of game seeds to itself and a number of games: its
first ``games`` seeds. A game's seed says which part it is in and who sits where, so nothing
else has to be stored, and more games can be added at the end of a part without changing one
already made.

- ``mixed-train``, ``mixed-validation``: B3's games. Each seat is drawn on its own: one time
  in ten B0, otherwise B1 or B2 with full, last-24 or last-8 memory, the six equally likely.
- ``placebo-train``, ``placebo-validation``, ``placebo-test``: six B0s, for H1c.
- ``b1-self``, ``b2-self``: six full-memory B1s, or B2s.

A seat is drawn from a generator of the mix's own, seeded by SHA-256 of its name and the game's
seed, so the draw shares nothing with the deal or the bots' choices.

FROZEN as ``fish-mix-v1``: a different draw, pool or range needs a new name. ``games`` may grow.
"""

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from fish_agents.b0 import B0_VERSION
from fish_agents.b1 import B1_VERSION
from fish_agents.b2 import B2_VERSION
from fish_agents.memory import FULL, MemorySetting
from fish_research.synthetic import Player, SyntheticError, SyntheticGame
from fish_rules.cards import NUM_SEATS
from fish_rules.rng import SplitMix64

MIX: Final = "fish-mix-v1"
"""Names this mix."""

type Players = tuple[Player, ...]

B0_PLAYER: Final = Player(B0_VERSION)
POOL: Final = tuple(
    Player(agent, memory)
    for agent in (B1_VERSION, B2_VERSION)
    for memory in (FULL, MemorySetting.last_k(24), MemorySetting.last_k(8))
)
"""The six bots a mixed seat is drawn from when it is not B0."""
B0_ONE_IN: Final = 10


def _mixed(seed: int) -> Players:
    digest = hashlib.sha256(MIX.encode("ascii") + seed.to_bytes(8, "big")).digest()
    rng = SplitMix64(int.from_bytes(digest[:8], "big"))
    return tuple(
        B0_PLAYER if rng.below(B0_ONE_IN) == 0 else POOL[rng.below(len(POOL))]
        for _ in range(NUM_SEATS)
    )


def _six(player: Player) -> Callable[[int], Players]:
    return lambda _: (player,) * NUM_SEATS


FIRST_SEED: Final = 10_000_000_000
"""Above every seed a script, test or evaluation used before the set was made."""
ROOM: Final = 1_000_000_000
"""Seeds kept for each part."""


@dataclass(frozen=True, slots=True)
class Part:
    """One part: its name, its place in the seeds, its number of games and who plays them."""

    name: str
    place: int
    games: int
    seat: Callable[[int], Players]

    @property
    def first_seed(self) -> int:
        return FIRST_SEED + self.place * ROOM

    @property
    def seeds(self) -> range:
        """The part's games."""
        return range(self.first_seed, self.first_seed + self.games)

    def players(self, seed: int) -> Players:
        """Who plays the game from ``seed``, seat 0 first."""
        if not self.first_seed <= seed < self.first_seed + ROOM:
            raise SyntheticError(f"seed {seed} is not in {self.name}'s range")
        return self.seat(seed)


PARTS: Final = (
    Part("mixed-train", 0, 100_000, _mixed),
    Part("mixed-validation", 1, 5_000, _mixed),
    Part("placebo-train", 2, 100_000, _six(B0_PLAYER)),
    Part("placebo-validation", 3, 5_000, _six(B0_PLAYER)),
    Part("placebo-test", 4, 5_000, _six(B0_PLAYER)),
    Part("b1-self", 5, 5_000, _six(Player(B1_VERSION, FULL))),
    Part("b2-self", 6, 5_000, _six(Player(B2_VERSION, FULL))),
)


def part_of(seed: int) -> Part:
    """The part whose range holds ``seed``; ``SyntheticError`` if none does."""
    place = (seed - FIRST_SEED) // ROOM
    if not 0 <= place < len(PARTS):
        raise SyntheticError(f"seed {seed} is in no part of {MIX}")
    return PARTS[place]


def check(game: SyntheticGame) -> Part:
    """The part ``game`` is in; ``SyntheticError`` if the mix seats other bots at its seed."""
    part = part_of(game.seed)
    if part.players(game.seed) != game.players:
        raise SyntheticError(f"game {game.seed}: {MIX} seats other bots in {part.name}")
    return part
