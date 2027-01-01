"""Other ways of getting a main test's standard error, for players who affect the scores of the
others at their table (SS1 Shared Tables Plan, 4; D183). Since D186 the procedure uses the
``"model"`` one (``model_test``; docs/confirmatory.md, 10). The plan's rule chose it.

``twoway`` relates two scores if they share the player who acted or the game. If a player's habits
also show in the scores of the people they sit with, two games that share that player are related
in all their scores. The three ways here allow for that. Each needs the **rosters**: who sat in
each game, whether or not they have a score.

**One form.** The estimate is r = Σy / D, D = Σd, with residuals e = y - r·d = M·ε, where
M = I - d·1'/D. Every way's variance is a quadratic form, V = e'Qe / D²:

- ``"members"``. A player's cluster is every score of every game they sat in. With R_g a game's
  residual total and S_p the sum of R_g over player p's games, ΣS_p² - 5·ΣR_g² counts each game with
  itself once (it is in six players' clusters, so five are taken off) and each two games once for
  every player they share. Each S_p² and each R_g² is first divided by the share of it that is left
  after centring if scores are independent, as the registered way does for its clusters, so the
  whole is unbiased then. (One factor for the whole sum was tried first. With so few players the
  sum's expectation is negative, so the factor turned every sign round: D184.) If someone sat in
  every game, nothing is left of their cluster, and the registered way stands in.
  Two games that share several players are counted several times, so it leans to the large side.
- ``"leave-out"``. The jackknife of the same clusters: Σ_p (r₋p - r)² - 5·Σ_g (r₋g - r)², r₋p the
  estimate without any game player p sat in, r₋g without game g. As r₋p - r = -S_p / (D - D_p), it
  is the form above with each cluster weighed up for its share of the whole. If someone sat in
  every game there is no r₋p, and the registered way stands in.
- ``"model"``. Scores have a random part for the player who acted (u), one for what each player
  adds to the others (w, a fifth of it from each of the other five), which may go together, one for
  the game and noise:

      Ω = s_u·AA' + s_uw·(AB' + BA') + s_w·BB' + s_g·(dd' within games) + s_e·diag|d|,

  A the scores' own players times d, B the others at the table times d / 5. The five sizes solve the
  five equations E[e'K e] = e'K e, K running over the five matrices, and V = 1'Ω1 / D². It is
  unbiased whenever the scores have that form, whatever the sizes, with no small-sample factor.

**Degrees of freedom.** Satterthwaite's for each form, tr(QW)² / tr(QWQW), W = MΩM' with the
model's sizes as estimated, made possible ones first (no negative variance, no correlation beyond
±1). So the three share a working model, as Imbens and Kolesár's estimated one serves ``twoway``.

**If V is not above 0** or cannot be worked out, the registered way's result stands in, and the
result says so. Verdicts, sides and intervals are as in ``twoway``.
"""

from collections.abc import Hashable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, Literal, get_args

import numpy as np
from scipy import stats

from fish_research.confirmatory.family import SIDES, Hypothesis
from fish_research.confirmatory.observations import (
    Floats,
    Ints,
    Observations,
    ObservationsError,
)
from fish_research.confirmatory.twoway import Result

type Way = Literal["registered", "members", "leave-out", "model"]
WAYS: Final[tuple[Way, ...]] = get_args(Way.__value__)
SEATS: Final = 6
OTHERS: Final = SEATS - 1


@dataclass(frozen=True, slots=True)
class Tables:
    """One metric's scores laid out by table. Column 6, if there is one, is the game-level
    observation, which no player carries. A seat without a score is 0 over 0."""

    y: Floats
    """Totals, shape (games, 6 or 7)."""
    d: Floats
    """Denominators, the same shape."""
    roster: Ints
    """The six players of each game, shape (games, 6), numbered from 0."""

    def __post_init__(self) -> None:
        games = len(self.roster)
        if self.roster.shape != (games, SEATS) or self.y.shape != self.d.shape:
            raise ValueError("a roster has six seats, and y and d have one shape")
        if self.y.shape not in ((games, SEATS), (games, SEATS + 1)):
            raise ValueError("a game has six seats and at most one game-level observation")
        if not (np.isfinite(self.y).all() and np.isfinite(self.d).all()):
            raise ValueError("scores must be finite")
        if (np.diff(np.sort(self.roster, axis=1), axis=1) == 0).any():
            raise ValueError("a player sits once at a table")


@dataclass(frozen=True, slots=True)
class Form:
    """A symmetric matrix over all scores: ``u @ c @ u'`` plus one block per game. ``u`` has
    shape (games, seats, columns), ``blocks`` (games, seats, seats)."""

    u: Floats
    c: Floats
    blocks: Floats


def _flat(u: Floats) -> Floats:
    return u.reshape(-1, u.shape[-1])


def value(form: Form, e: Floats) -> float:
    """e'Qe."""
    along = _flat(form.u).T @ e.ravel()
    within = np.einsum("gi,gij,gj->", e, form.blocks, e)
    return float(along @ form.c @ along + within)


def trace(q: Form, w: Form) -> float:
    """tr(QW)."""
    cross = _flat(q.u).T @ _flat(w.u)
    total = float(((q.c @ cross) * (cross @ w.c)).sum())
    total += float(((q.u @ q.c) * (w.blocks @ q.u)).sum())
    total += float(((w.u @ w.c) * (q.blocks @ w.u)).sum())
    return total + float((q.blocks * w.blocks).sum())


def trace_squared(q: Form, w: Form) -> float:
    """tr(QWQW), through QW = L·R' + (a block per game)."""
    both = q.blocks @ w.blocks
    cross = _flat(q.u).T @ _flat(w.u)
    left = np.concatenate([q.u @ q.c, (q.blocks @ w.u) @ w.c], axis=2)
    right = np.concatenate([w.u @ (w.c @ cross.T) + w.blocks @ q.u, w.u], axis=2)
    small = _flat(right).T @ _flat(left)
    middle = float((right * (both @ left)).sum())
    square = float((both * both.transpose(0, 2, 1)).sum())
    return float((small * small.T).sum()) + 2 * middle + square


# ---------------------------------------------------------------- the pieces of one metric


@dataclass(frozen=True, slots=True)
class _Pieces:
    d: Floats
    weight: Floats
    """|d|."""
    total: float
    own: Floats
    """A: d where the score is the player's own, shape (games, seats, players)."""
    other: Floats
    """B: d / 5 where the player is another at the table."""
    member: Floats
    """1 for every score of a game the player sat in."""


def _residuals(t: Tables) -> Floats:
    return t.y - t.y.sum() / t.d.sum() * t.d


def _pieces(t: Tables) -> _Pieces:
    games, seats = t.d.shape
    # Players who are in no game would only add columns of 0.
    names, roster = np.unique(t.roster, return_inverse=True)
    roster = roster.reshape(games, SEATS)
    total = float(t.d.sum())
    sits = np.zeros((games, len(names)))
    np.put_along_axis(sits, roster, 1.0, axis=1)
    self_ = np.zeros((games, seats, len(names)))
    game, seat = np.meshgrid(np.arange(games), np.arange(SEATS), indexing="ij")
    self_[game, seat, roster] = 1.0
    member = np.repeat(sits[:, None, :], seats, axis=1)
    other = (member - self_) * t.d[:, :, None] / OTHERS
    other[:, SEATS:, :] = 0.0
    return _Pieces(
        d=t.d, weight=np.abs(t.d), total=total, own=self_ * t.d[:, :, None], other=other,
        member=member,
    )  # fmt: skip


def _equations(p: _Pieces) -> tuple[Floats, Floats]:
    """The model's five equations, which depend on who sat where and the denominators alone: the
    matrix T with T_ij = E[e'K_i e] per unit of size j, and what each unit adds to the variance of
    the total, 1'K_j 1. The matrix of a game's scores is never written out: its columns are d
    within one game each."""
    players = p.own.shape[2]
    f = _flat(np.concatenate([p.own, p.other], axis=2))
    d, w, total = p.d.ravel(), p.weight.ravel(), p.total
    at_game, square = p.d.sum(axis=1), (p.d**2).sum(axis=1)
    sums, along = f.sum(axis=0), f.T @ d
    # X'MZ for the players' columns (rows a, b), the games' (g), and across. M is not symmetric.
    low = f.T @ f - np.outer(along, sums) / total
    by_game = np.einsum("gi,gic->gc", p.d, np.concatenate([p.own, p.other], axis=2))
    low_game = by_game.T - np.outer(along, at_game) / total
    game_low = by_game - np.outer(square, sums) / total
    a, b = slice(0, players), slice(players, 2 * players)
    # Each matrix as pairs X·Y'; tr(XY' M WZ' M') = the sum of (Y'MW) times (X'MZ).
    kernels = [[(a, a)], [(a, b), (b, a)], [(b, b)]]
    t = np.zeros((5, 5))
    down = f - along / total  # M'F
    level = f - np.outer(d, sums) / total  # MF
    for i, left in enumerate(kernels):
        for j, right in enumerate(kernels):
            t[i, j] = sum(float((low[y, w_] * low[x, z]).sum()) for x, y in left for w_, z in right)
        t[i, 3] = sum(float((low_game[y] * low_game[x]).sum()) for x, y in left)
        t[3, i] = sum(float((game_low[:, w_] * game_low[:, z]).sum()) for w_, z in left)
        t[i, 4] = sum(float((w[:, None] * down[:, x] * down[:, y]).sum()) for x, y in left)
        t[4, i] = sum(float((w[:, None] * level[:, x] * level[:, y]).sum()) for x, y in left)
    # A game's columns with each other: square on the diagonal, less square·at_game'/total.
    t[3, 3] = (
        (square**2).sum() - 2 * (square**2 * at_game).sum() / total
        + (square**2).sum() * (at_game**2).sum() / total**2
    )  # fmt: skip
    share = square / total
    weighed = (p.weight * p.d).sum(axis=1)
    heavy = (p.weight * p.d**2).sum(axis=1)
    t[3, 4] = heavy.sum() - 2 * (share * weighed).sum() + w.sum() * (share**2).sum()
    t[4, 3] = (
        heavy.sum() - 2 * (at_game * heavy).sum() / total
        + heavy.sum() * (at_game**2).sum() / total**2
    )  # fmt: skip
    t[4, 4] = (w**2 * (1 - 2 * d / total)).sum() + (w * d**2).sum() * w.sum() / total**2
    adds = np.array([
        sums[a] @ sums[a], 2 * sums[a] @ sums[b], sums[b] @ sums[b],
        at_game @ at_game, w.sum(),
    ])  # fmt: skip
    return t, adds


def _left(p: _Pieces, e: Floats) -> Floats:
    """The equations' left sides, e'K_i e."""
    own, other = _flat(p.own).T @ e.ravel(), _flat(p.other).T @ e.ravel()
    game = (p.d * e).sum(axis=1)
    return np.array([
        own @ own, 2 * own @ other, other @ other, game @ game, (p.weight * e**2).sum(),
    ])  # fmt: skip


def sizes(t: Tables) -> Floats:
    """The model's five sizes as the equations give them: own, both, others, game, noise."""
    p = _pieces(t)
    return np.linalg.solve(_equations(p)[0], _left(p, _residuals(t)))


def possible(size: Floats) -> Floats:
    """The nearest sizes that some scores could have: no negative variance, and the players'
    two parts correlated by no more than 1 either way."""
    pair = np.array([[size[0], size[1]], [size[1], size[2]]])
    values, vectors = np.linalg.eigh(pair)
    pair = (vectors * np.maximum(values, 0.0)) @ vectors.T
    return np.array([pair[0, 0], pair[0, 1], pair[1, 1], max(size[3], 0.0), max(size[4], 0.0)])


def _of_sizes(p: _Pieces, size: Floats) -> Form:
    """Σ_i size_i·K_i."""
    eye = np.eye(p.own.shape[2])
    pair = np.array([[size[0], size[1]], [size[1], size[2]]])
    blocks = size[3] * p.d[:, :, None] * p.d[:, None, :]
    at = np.arange(p.d.shape[1])
    blocks[:, at, at] += size[4] * p.weight
    return Form(
        np.concatenate([p.own, p.other], axis=2), np.kron(pair, eye).astype(np.float64), blocks
    )


def _centred(p: _Pieces, form: Form) -> Form:
    """MΩM', M = I - d·1'/D: the residuals' covariance for scores with covariance Ω."""
    d, total = p.d, p.total
    ones = np.ones(d.shape[1])
    down = form.blocks @ ones  # the blocks' row sums
    u = form.u - d[:, :, None] * form.u.sum(axis=(0, 1)) / total
    corner = np.array([[down.sum() / total**2, -1 / total], [-1 / total, 0.0]])
    c = np.zeros((u.shape[2] + 2, u.shape[2] + 2))
    c[:-2, :-2] = form.c
    c[-2:, -2:] = corner
    return Form(np.concatenate([u, d[:, :, None], down[:, :, None]], axis=2), c, form.blocks)


def _quadratic(p: _Pieces, way: Way, equations: Floats, adds: Floats) -> Form:
    """Q of e'Qe / D² for one of the three ways."""
    games, seats = p.d.shape
    eye = np.eye(p.member.shape[2])
    if way == "model":
        return _of_sizes(p, np.linalg.solve(equations.T, adds))
    if way == "leave-out":
        at_game = p.d.sum(axis=1)
        at_player = (p.member[:, 0, :] * at_game[:, None]).sum(axis=0)
        without = p.total - at_player
        # 0 but for rounding if someone sat in every game: there is no estimate without them.
        without = np.where(np.abs(without) > 1e-9 * abs(p.total), without, 0.0)
        by_player = p.total / without
        by_game = (p.total / (p.total - at_game)) ** 2
        blocks = -OTHERS * by_game[:, None, None] * np.ones((games, seats, seats))
        return Form(p.member * by_player, eye, blocks)
    if way == "members":
        independent = _summed(_centred(p, _of_sizes(p, np.array([0.0, 0.0, 0.0, 0.0, 1.0]))))
        sits, at_game = p.member[:, 0, :], p.weight.sum(axis=1)
        whole, left = sits.T @ at_game, ((independent @ sits) * sits).sum(axis=0)
        by_player = np.where(left > 1e-9 * whole, whole / left, np.inf)
        by_game = at_game / np.diag(independent)
        blocks = -OTHERS * by_game[:, None, None] * np.ones((games, seats, seats))
        return Form(p.member * np.sqrt(by_player), eye, blocks)
    raise ValueError(f"{way!r} is not one of the ways worked out here")


def _between(form: Form) -> Floats:
    """For a form that treats all of a game's scores alike: its matrix over games, G with
    e'Qe = R'GR, R the games' residual totals."""
    found = form.u[:, 0, :] @ form.c @ form.u[:, 0, :].T
    return found + np.diag(form.blocks[:, 0, 0])


def _summed(w: Form) -> Floats:
    """The covariance of the games' totals under the covariance ``w`` of the scores."""
    u = w.u.sum(axis=1)
    return u @ w.c @ u.T + np.diag(w.blocks.sum(axis=(1, 2)))


@dataclass(frozen=True, slots=True)
class Repair:
    """What a way gives for an estimate."""

    se: float
    df: float


class Layout:
    """Everything the ways need that depends on who sat where and the denominators alone, so that
    several metrics on the same seats (H2a and H2c in SS1) share it. With ``many`` the model's
    tr(QWQW) is worked out once for all sizes, as the quadratic form it is in the five of them:
    more work for a few metrics and much less for many."""

    def __init__(self, t: Tables, *, many: bool = False) -> None:
        self.d, self.roster = t.d, t.roster
        self.pieces = p = _pieces(t)
        self.equations, self.adds = _equations(p)
        self.forms: dict[Way, Form] = {}
        with np.errstate(divide="ignore", invalid="ignore"):
            for way in ("members", "leave-out", "model"):
                try:
                    form = _quadratic(p, way, self.equations, self.adds)
                except np.linalg.LinAlgError:
                    continue
                if np.isfinite(form.u).all() and np.isfinite(form.blocks).all():
                    self.forms[way] = form
        self.between = {
            way: _between(self.forms[way]) for way in ("members", "leave-out") if way in self.forms
        }
        self.square = self._squares() if many and "model" in self.forms else None

    def _squares(self) -> Floats:
        """H with tr(QWQW) = size'H size for the model's Q."""
        q, p = self.forms["model"], self.pieces
        # Each part at a size that adds as much as the others, so that no sum drowns a term.
        unit = np.diag(1.0 / self.adds)

        def of(size: Floats) -> float:
            return trace_squared(q, _centred(p, _of_sizes(p, size)))

        alone = np.array([of(unit[i]) for i in range(5)])
        h = np.diag(alone)
        for i in range(5):
            for j in range(i):
                h[i, j] = h[j, i] = (of(unit[i] + unit[j]) - alone[i] - alone[j]) / 2
        return h * np.outer(self.adds, self.adds)

    def _traces(self, way: Way, size: Floats, w: Form, games: Floats) -> tuple[float, float]:
        """tr(QW) and tr(QWQW) for ``way``, W the residuals' covariance at ``size``, ``games``
        that of the games' totals."""
        if way in self.between:
            both = self.between[way] @ games
            return float(np.trace(both)), float((both * both.T).sum())
        # The model's variance is unbiased, so its expectation is what the sizes add.
        first = float(self.adds @ size)
        if self.square is not None:
            return first, float(size @ self.square @ size)
        return first, trace_squared(self.forms[way], w)

    def repairs(self, t: Tables, ways: Sequence[Way]) -> dict[Way, Repair | None]:
        """Each way's standard error and degrees of freedom for the scores ``t``; None for a way
        without a usable variance. Not for ``"registered"``."""
        if t.d is not self.d and not np.array_equal(t.d, self.d):
            raise ValueError("these scores have other denominators")
        if not np.array_equal(t.roster, self.roster):
            raise ValueError("these scores have other rosters")
        found: dict[Way, Repair | None] = dict.fromkeys(ways)
        if "model" not in self.forms:
            return found
        p, worked, e = self.pieces, None, _residuals(t)
        for way in ways:
            form = self.forms.get(way)
            if form is None:
                continue
            if worked is None:
                size = possible(np.linalg.solve(self.equations, _left(p, e)))
                w = _centred(p, _of_sizes(p, size))
                worked = size, w, _summed(w)
            v = value(form, e) / p.total**2
            first, square = self._traces(way, *worked)
            df = first**2 / square if square > 0 else float("nan")
            if np.isfinite(v) and v > 0 and np.isfinite(df) and df > 0:
                found[way] = Repair(float(np.sqrt(v)), float(df))
        return found

    def tests(
        self, t: Tables, h: Hypothesis, registered: Result, ways: tuple[Way, ...] = WAYS
    ) -> dict[Way, Result]:
        """Hypothesis ``h`` under each of ``ways``. ``registered`` is
        ``procedure.two_way_test``'s result, used as it is, and in place of a way whose variance
        is not above 0."""
        others: list[Way] = []
        if registered.testable:
            others = [way for way in ways if way != "registered"]
        made = self.repairs(t, others)
        found: dict[Way, Result] = {}
        for way in ways:
            repair = made.get(way)
            if way not in made:
                found[way] = registered
            elif repair is None:
                found[way] = _stand_in(registered)
            else:
                found[way] = _result(registered, h, repair.se, repair.df)
        return found


type Rosters = Mapping[Hashable, Sequence[Hashable]]
"""The six people who sat in each game, scores or not, by the names the observations use."""


def tables(obs: Observations, rosters: Rosters) -> Tables:
    """``obs`` laid out by table. A game without a roster of six different people, a score of
    someone who is not on it, or two scores of one person in one game is a fault."""
    people: dict[Hashable, int] = {name: i for i, name in enumerate(obs.player_ids)}
    roster = np.zeros((obs.games, SEATS), dtype=np.int64)
    for g, name in enumerate(obs.game_ids):
        seats = rosters.get(name)
        if seats is None or len(seats) != SEATS or len(set(seats)) != SEATS:
            raise ObservationsError(f"game {name} needs a roster of {SEATS} different people")
        roster[g] = [people.setdefault(seat, len(people)) for seat in seats]
    width = SEATS + bool(len(obs.game_y))
    y, d = np.zeros((obs.games, width)), np.zeros((obs.games, width))
    filled: set[tuple[int, int]] = set()
    for g, player, total, share in zip(obs.game, obs.player, obs.y, obs.d, strict=True):
        at = np.flatnonzero(roster[g] == player)
        if len(at) != 1 or (int(g), int(player)) in filled:
            raise ObservationsError(
                f"game {obs.game_ids[g]}: each score needs a seat of its own on the roster"
            )
        filled.add((int(g), int(player)))
        y[g, at[0]], d[g, at[0]] = total, share
    y[obs.game_level_game, SEATS:] = obs.game_y[:, None]
    d[obs.game_level_game, SEATS:] = obs.game_d[:, None]
    return Tables(y, d, roster)


def model_test(obs: Observations, rosters: Rosters, h: Hypothesis, registered: Result) -> Result:
    """Hypothesis ``h``'s test with the model's standard error and degrees of freedom (D186).
    ``registered`` is ``procedure.two_way_test``'s result: it stands in if the model's variance is
    not above 0 (``fallback`` is then true), and it says when a test cannot be done."""
    t = tables(obs, rosters)
    if not registered.testable:
        return registered
    return Layout(t).tests(t, h, registered, ("model",))["model"]


def _stand_in(r: Result) -> Result:
    return Result(r.sides, r.reference, r.estimate, r.testable, r.reason, r.se, r.p, r.lower,
                  r.interval95, r.interval90, r.df, True, r.players, r.games, r.variance,
                  r.dof)  # fmt: skip


def _result(registered: Result, h: Hypothesis, se: float, df: float) -> Result:
    r, one = registered.estimate, SIDES[h] == "one"
    q95, q975 = (float(x) for x in stats.t.ppf((0.95, 0.975), df))
    z = r / se
    p = float(stats.t.sf(z, df)) if one else float(min(1.0, 2 * stats.t.sf(abs(z), df)))
    lower = r - q95 * se if one else float("nan")
    return Result(registered.sides, "t", r, True, None, se, p, lower,
                  (r - q975 * se, r + q975 * se), (r - q95 * se, r + q95 * se), df, False,
                  registered.players, registered.games, registered.variance,
                  registered.dof)  # fmt: skip
