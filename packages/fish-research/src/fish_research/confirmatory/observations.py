"""One metric's observations in one test set (Research Questions §5.4).

Each primary metric is a ratio of totals: bits over card-decisions for RQ1, bits over actions
for RQ2's leakage, and for H2c the per-action differences over the aligned actions. An
observation has a total ``y``, a denominator ``d`` and a game. A player observation also has a
player (one person in one game, a seat); a game-level observation, the part of a game that no
player carries (RQ1), has none.

Players and games are named by any ids (pseudonyms, seeds) and numbered here in order of first
appearance. Only clusters with observations are counted: a player or game with none does not
exist for the analysis (D143).

**A row with total 0 and denominator 0 is not an observation** (D174): it is, say, a player who
made no ask in a game. ``Observations.of`` leaves such rows out, so a player or game with nothing
else does not count either. Left in, its seat would have no share of the denominator, no CR2
factor, and the whole test would come out as not testable.

``Observations.of`` refuses a fault rather than analyse it (D143: software or data faults stop
the analysis): lengths that disagree, a value that is not finite, a game with two game-level
observations. It does not judge whether the data can be tested; ``twoway`` does that.
"""

from collections.abc import Hashable, Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

type Floats = NDArray[np.float64]
type Ints = NDArray[np.int64]


class ObservationsError(ValueError):
    """The observations are malformed: a fault, which stops the analysis (D143)."""


def _floats(values: Sequence[float], what: str) -> Floats:
    array = np.asarray(values, dtype=np.float64)
    if array.ndim != 1:
        raise ObservationsError(f"{what} must be one-dimensional")
    if not np.all(np.isfinite(array)):
        raise ObservationsError(f"{what} must be finite")
    return array


def _numbered(ids: Sequence[Hashable], numbers: dict[Hashable, int]) -> Ints:
    for name in ids:
        numbers.setdefault(name, len(numbers))
    return np.asarray([numbers[name] for name in ids], dtype=np.int64)


@dataclass(frozen=True, slots=True)
class Observations:
    """One metric's observations, clusters numbered from 0."""

    y: Floats
    """Each player observation's total."""
    d: Floats
    """Each player observation's denominator."""
    game: Ints
    player: Ints
    game_y: Floats
    """Each game-level observation's total."""
    game_d: Floats
    game_level_game: Ints
    """The game of each game-level observation."""
    games: int
    """Games with at least one observation."""
    players: int
    """Players with at least one observation."""
    game_ids: tuple[Hashable, ...] = ()
    """What the caller calls each numbered game."""
    player_ids: tuple[Hashable, ...] = ()
    """And each numbered player."""

    @classmethod
    def of(
        cls,
        y: Sequence[float],
        d: Sequence[float],
        games: Sequence[Hashable],
        players: Sequence[Hashable],
        game_level: Sequence[tuple[Hashable, float, float]] = (),
    ) -> Observations:
        """Player observations ``y``, ``d``, ``games``, ``players`` (one entry each), and
        game-level observations as (game, total, denominator), at most one per game. Rows of 0
        over 0 are left out (D174)."""
        y_, d_ = _floats(y, "y"), _floats(d, "d")
        if not len(y_) == len(d_) == len(games) == len(players):
            raise ObservationsError("y, d, games and players must have the same length")
        level_games = [g for g, _, _ in game_level]
        if len(set(level_games)) != len(level_games):
            raise ObservationsError("a game has at most one game-level observation")
        # Rows that count nothing are not observations (D174).
        kept = [i for i, (v, w) in enumerate(zip(y_, d_, strict=True)) if v != 0 or w != 0]
        y_, d_ = y_[kept], d_[kept]
        games, players = [games[i] for i in kept], [players[i] for i in kept]
        game_level = [row for row in game_level if row[1] != 0 or row[2] != 0]
        level_games = [g for g, _, _ in game_level]
        game_numbers: dict[Hashable, int] = {}
        game = _numbered(games, game_numbers)
        player_numbers: dict[Hashable, int] = {}
        player = _numbered(players, player_numbers)
        game_level_game = _numbered(level_games, game_numbers)
        return cls(
            y=y_,
            d=d_,
            game=game,
            player=player,
            game_y=_floats([v for _, v, _ in game_level], "game-level totals"),
            game_d=_floats([v for _, _, v in game_level], "game-level denominators"),
            game_level_game=game_level_game,
            games=len(game_numbers),
            players=len(player_numbers),
            game_ids=tuple(game_numbers),
            player_ids=tuple(player_numbers),
        )

    @property
    def total(self) -> float:
        return float(self.y.sum() + self.game_y.sum())

    @property
    def denominator(self) -> float:
        return float(self.d.sum() + self.game_d.sum())

    def game_totals(self) -> tuple[Floats, Floats]:
        """Each game's total and denominator."""
        y = np.bincount(self.game, self.y, minlength=self.games)
        d = np.bincount(self.game, self.d, minlength=self.games)
        y += np.bincount(self.game_level_game, self.game_y, minlength=self.games)
        d += np.bincount(self.game_level_game, self.game_d, minlength=self.games)
        return y, d
