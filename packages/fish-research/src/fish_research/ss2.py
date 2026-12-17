"""SS2: how much is the player, and how much the situation (Maths Stretch Goals, SS2), and the
held-out cohort's projected standard error at 150 games (docs/mde.md §4; D137, D143, D147).

**The components.** An observation's per-unit residual is x = y/d - r, r the ratio of totals.
The model behind the two-way variance is y = r·d + d·(u_player + v_game) + e with
Var(e) = σ²_e·d, so two observations sharing a player (a player sits once a game, so in
different games) have E[x x'] = σ²_u, two sharing a game (different players) σ²_v, and
E[d·x²] = d·(σ²_u + σ²_v) + σ²_e. The moment estimator takes the size-weighted averages of
x x' over the pairs sharing a player and over the pairs sharing a game (weights d·d'), and
σ²_e = mean(d·x²) - mean(d)·(σ²_u + σ²_v). Only player observations enter; RQ1's game-level
observations carry no player. Estimates can come out negative; they are reported as they are,
and rho uses them clipped at zero.

rho is the player's share of an average observation's variance, as in SS1:
rho = σ²_u / (σ²_u + σ²_v + σ²_e / d̄), d̄ the mean size.

**The projection.** The cohort's margin needs the two-way standard error of RQ1's gain in a
150-game cohort test set (D143). Each seat is sized d̄ and each game D = seats·d̄ + g̅ (g̅ the
mean game-level size, 0 for RQ2). A game's own variance, gamma, is measured directly on the
training split rather than built from the components: the mean over its games of the squared
total residual (Y_g - r·D_g)² less the players' parts σ²_u·Σ d², scaled to a game of size D.
It so includes the game-level observation, whose variance the player-level components do not
describe. With the cohort's realized games per player m_p scaled to 150 games (counts, not
outcomes; D147):

    V = [σ²_u · d̄² · Σ m_p² + 150 · gamma] / (150 · D)²,

and SE₁₅₀ = √V.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np

from fish_research.confirmatory.observations import Floats, Ints, Observations

GAMES: Final = 150
"""The reference size of the cohort test set (D137)."""
SEATS: Final = 6


@dataclass(frozen=True, slots=True)
class Components:
    """The variance components of one metric, per unit of size."""

    rate: float
    """r, the ratio of totals."""
    player: float
    """σ²_u."""
    game: float
    """σ²_v."""
    residual: float
    """σ²_e, per unit of size."""
    mean_size: float
    """d̄, the mean player observation's denominator."""
    mean_game_level_size: float
    """g̅, the mean game-level observation's denominator (0 if there are none)."""
    game_total: float = 0.0
    """gamma: the variance of a game's total residual beyond its players' parts, at the mean
    game's size, measured directly (it includes the game-level observation)."""

    @property
    def rho(self) -> float:
        """The player's share of an average observation's variance, components clipped at 0."""
        u, v, e = max(self.player, 0.0), max(self.game, 0.0), max(self.residual, 0.0)
        total = u + v + e / self.mean_size
        return u / total if total > 0 else 0.0


def _pairs(weighted: Floats, sizes: Floats, cluster: Ints, clusters: int) -> tuple[float, float]:
    """Σ over pairs i != k in the same cluster of d_i x_i d_k x_k, and of d_i d_k."""
    s1 = np.bincount(cluster, weighted, minlength=clusters)
    s2 = np.bincount(cluster, sizes, minlength=clusters)
    top = float((s1**2).sum() - (weighted**2).sum())
    bottom = float((s2**2).sum() - (sizes**2).sum())
    return top, bottom


def components(obs: Observations) -> Components:
    """The moment estimates of ``obs``'s variance components. Raises ValueError if no two
    observations share a player or no two share a game, or a size is not positive."""
    d, y = obs.d, obs.y
    if len(d) < 2 or np.any(d <= 0):
        raise ValueError("components need at least two player observations, each with size > 0")
    r = obs.total / obs.denominator
    x = y / d - r
    dx = d * x
    top_u, bottom_u = _pairs(dx, d, obs.player, obs.players)
    top_v, bottom_v = _pairs(dx, d, obs.game, obs.games)
    if bottom_u <= 0 or bottom_v <= 0:
        raise ValueError("no two observations share a player, or no two share a game")
    player, game = top_u / bottom_u, top_v / bottom_v
    residual = float(np.mean(d * x**2) - np.mean(d) * (player + game))
    level = float(np.mean(np.abs(obs.game_d))) if len(obs.game_d) else 0.0
    totals, sizes = obs.game_totals()
    squares = np.bincount(obs.game, d**2, minlength=obs.games)
    beyond = (totals - r * sizes) ** 2 - max(player, 0.0) * squares
    mean_size = float(np.mean(d))
    scale = (SEATS * mean_size + level) / float(np.mean(sizes))
    game_total = float(np.mean(beyond)) * scale**2
    return Components(r, player, game, residual, mean_size, level, game_total)


def project_se(components: Components, games_per_player: Sequence[int], games: int) -> float:
    """SE₁₅₀: the two-way standard error of the ratio in a 150-game cohort test set whose
    players play as often, relative to its size, as the cohort's ``games_per_player`` over its
    ``games`` games."""
    counts = np.asarray(games_per_player, dtype=np.float64)
    if games < 1 or len(counts) == 0 or np.any(counts < 1):
        raise ValueError("need at least one game and one player, each in at least one game")
    if counts.sum() > SEATS * games:
        raise ValueError("more seats than the games hold")
    scaled = counts * GAMES / games
    d = components.mean_size
    size = SEATS * d + components.mean_game_level_size
    u, v, e = (max(c, 0.0) for c in (components.player, components.game, components.residual))
    gamma = components.game_total if components.game_total > 0 else v * size**2 + e * size
    variance = (u * d**2 * float((scaled**2).sum()) + GAMES * gamma) / (GAMES * size) ** 2
    return float(np.sqrt(variance))


def games_per_player(obs: Observations) -> list[int]:
    """Each player's number of games in ``obs`` (counts only)."""
    return np.bincount(obs.player, minlength=obs.players).astype(int).tolist()
