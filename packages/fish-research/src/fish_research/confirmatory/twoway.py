"""The cohort's primary procedure (Research Questions §5.4; D141, D142, D143).

The estimate is the ratio of totals r = Σy / Σd. Its variance is the two-way cluster-robust
one (Cameron, Gelbach and Miller, 2011), from the delta-method scores z = (y - r·d) / Σd:

    V = V_player + V_game - V_seat,

each the sum of squared score totals within its clusters times C / (C - 1), C its number of
clusters with observations. A game-level observation enters V_game only. If V is negative,
max(V_player, V_game) replaces it, and the result says so (D142). It is
``fish_research.ss1.intervals.two_way`` with clusters counted as D143 requires.

The reference is the normal distribution, or, if the SS1 extension finds it anti-conservative,
t with G - 1 degrees of freedom, G the smaller of the numbers of players and games with
observations, in every interval, bound and test (D142). With q(p) its p-quantile and
se = √V:

- ``one_sided`` (H1a, H2a): z = r / se, p = 1 - F(z); the one-sided 95% lower bound
  r - q(0.95)·se;
- ``two_sided`` (H2c, on the per-action differences): p = 2(1 - F(|z|));

and both report the two-sided 95% interval r ± q(0.975)·se and the 90% interval
r ± q(0.95)·se that RQ §6's equivalence rule uses.

Small-sample options. The confirmatory procedure runs option 1 of the SS1 extension's
comparison, CR2 with the t reference on Bell-McCaffrey degrees of freedom (D148;
``procedure.two_way_test``). This module's defaults stay CR1 with G - 1 degrees of freedom,
D142's references, so earlier results reproduce:

- ``variance="CR2"``: the bias-reduced variance (Bell and McCaffrey, 2002; Pustejovsky and
  Tipton, 2018) in place of the C/(C - 1) factors. The working model is independent errors with
  variance proportional to |d|. Under it, the residual total of a cluster g,
  s_g = Σ_g (y - r·d), has variance v_g = W_g - 2·q_g·W_g + q_g²·W, where W_g = Σ_g |d|,
  W = Σ |d| and q_g = Σ_g d / Σ d, against W_g for the errors themselves; so CR2 scales each
  squared total by W_g / v_g. With every d ≥ 0 this is 1 / (1 - h_g), h_g = W_g / W, which
  is CR2 for the ratio estimator as a weighted mean. A cluster that holds the whole
  denominator (v_g = 0) leaves the test not testable.
- ``dof="bell-mccaffrey"``: Satterthwaite degrees of freedom for V under the same working model
  (Bell and McCaffrey, 2002; Imbens and Kolesár, 2016): with V = ε'Qε / D², df = tr(QΩ)² /
  tr(QΩQΩ), Ω = diag(|d|), computed in closed form from cluster sums (``_satterthwaite``).
  The three parts enter with their signs; if V falls back to one part, df is that part's.
- ``dof="imbens-kolesar"`` (option 3, D150): Satterthwaite degrees of freedom as above, but
  under Imbens and Kolesar's working model with correlation within players and within games,
  each estimated from the test's own standardised residuals e / √|d| by a moment estimator
  (``_working_correlation``), kept to [0, 0.95] with their sum at most 0.95. At estimated
  correlations of zero it is ``"bell-mccaffrey"``. Only the degrees of freedom change; the
  variance is whichever ``variance`` says.
- ``dof="effective"``: G* - 1, G* the smaller of the effective numbers of players and games,
  (Σ W_g)² / Σ W_g² (Carter, Schnepel and Steigerwald, 2017, with no within-cluster
  correlation in the working model). Not testable if G* - 1 is not positive.

The degrees-of-freedom option matters only with the t reference.

A test is not testable, enters Holm with p = 1, is never supported and never yields
equivalence, when its denominator is zero, its standard error is zero, or a single player or
a single game has observations (D143). Malformed data raises (``ObservationsError``).
"""

from dataclasses import dataclass
from typing import Final, Literal

import numpy as np
from scipy import stats

from fish_research.confirmatory.observations import Floats, Ints, Observations

type Reference = Literal["normal", "t"]
type Sides = Literal["one", "two"]
type Variance = Literal["CR1", "CR2"]
type Dof = Literal["clusters", "bell-mccaffrey", "effective", "imbens-kolesar"]

REFERENCES: Final[tuple[Reference, ...]] = ("normal", "t")
VARIANCES: Final[tuple[Variance, ...]] = ("CR1", "CR2")
DOFS: Final[tuple[Dof, ...]] = ("clusters", "bell-mccaffrey", "effective", "imbens-kolesar")
RHO_CAP: Final = 0.95
"""The working model's correlations sum to at most this (``_working_correlation``)."""


@dataclass(frozen=True, slots=True)
class Parts:
    """The parts of the two-way variance, each with its small-sample factor."""

    player: float
    game: float
    seat: float

    @property
    def total(self) -> float:
        return self.player + self.game - self.seat


@dataclass(frozen=True, slots=True)
class Result:
    """One test's estimate, standard error, p-value, bound and intervals."""

    sides: Sides
    reference: Reference
    estimate: float
    testable: bool
    reason: str | None
    """Why it is not testable, if it is not."""
    se: float
    p: float
    """1 when not testable (D143)."""
    lower: float
    """One-sided 95% lower bound (one-sided tests only; NaN otherwise or if not testable)."""
    interval95: tuple[float, float]
    interval90: tuple[float, float]
    df: float | None
    """Degrees of freedom of the t reference."""
    fallback: bool
    """V came out negative and max(V_player, V_game) replaced it."""
    players: int
    games: int
    variance: Variance = "CR1"
    dof: Dof = "clusters"


def _clustered(scores: Floats, cluster: Ints, clusters: int) -> float:
    if clusters < 2:
        return 0.0
    sums = np.bincount(cluster, scores, minlength=clusters)
    return clusters / (clusters - 1) * float((sums**2).sum())


@dataclass(frozen=True, slots=True)
class _Rows:
    """Every observation as a row: residual e = y - r·d, d, and each row's player, game and
    seat (-1 where a game-level row has none)."""

    e: Floats
    d: Floats
    player: Ints
    game: Ints
    seat: Ints
    sizes: tuple[int, int, int]
    """Numbers of players, games and seats."""


def _rows(obs: Observations) -> _Rows:
    r = obs.total / obs.denominator
    seats = len(obs.y)
    levels = len(obs.game_y)
    none = np.full(levels, -1, dtype=np.int64)
    return _Rows(
        e=np.concatenate([obs.y - r * obs.d, obs.game_y - r * obs.game_d]),
        d=np.concatenate([obs.d, obs.game_d]),
        player=np.concatenate([obs.player, none]),
        game=np.concatenate([obs.game, obs.game_level_game]),
        seat=np.concatenate([np.arange(seats, dtype=np.int64), none]),
        sizes=(obs.players, obs.games, seats),
    )


def _sum(values: Floats, cluster: Ints, clusters: int) -> Floats:
    """Per-cluster sums of ``values`` over rows with a cluster (cluster >= 0)."""
    inside = cluster >= 0
    return np.bincount(cluster[inside], values[inside], minlength=clusters)


@dataclass(frozen=True, slots=True)
class _Component:
    """One clustering's per-cluster sums: residual totals s, |d| sums W_g, signed shares q_g
    of the denominator, and CR2's factors W_g / v_g (NaN where v_g = 0)."""

    s: Floats
    w: Floats
    q: Floats
    factor: Floats


def _components(rows: _Rows) -> list[_Component]:
    weight = np.abs(rows.d)
    total_w, total_d = float(weight.sum()), float(rows.d.sum())
    out = []
    for cluster, clusters in zip((rows.player, rows.game, rows.seat), rows.sizes, strict=True):
        w = _sum(weight, cluster, clusters)
        q = _sum(rows.d, cluster, clusters) / total_d
        v = w - 2 * q * w + q**2 * total_w
        factor = np.divide(w, v, out=np.full(clusters, np.nan), where=v > 1e-12 * total_w)
        out.append(_Component(_sum(rows.e, cluster, clusters), w, q, factor))
    return out


def parts(obs: Observations, variance: Variance = "CR1") -> Parts:
    """The two-way variance's parts for ``obs``. Its denominator must not be zero. With CR2, a
    part is NaN if a cluster holds the whole denominator."""
    if variance not in VARIANCES:
        raise ValueError(f"variance is one of {VARIANCES}, got {variance!r}")
    total = obs.denominator
    if variance == "CR2":
        player, game, seat = (
            float((c.factor * c.s**2).sum()) / total**2 for c in _components(_rows(obs))
        )
        return Parts(player=player, game=game, seat=seat)
    r = obs.total / total
    z = (obs.y - r * obs.d) / total
    z_level = (obs.game_y - r * obs.game_d) / total
    by_game = np.bincount(obs.game, z, minlength=obs.games) + np.bincount(
        obs.game_level_game, z_level, minlength=obs.games
    )
    seats = len(z)
    return Parts(
        player=_clustered(z, obs.player, obs.players),
        game=_clustered(by_game, np.arange(obs.games), obs.games),
        seat=seats / (seats - 1) * float((z**2).sum()) if seats > 1 else 0.0,
    )


def _satterthwaite(
    rows: _Rows, signs: tuple[int, int, int], variance: Variance,
    rho: tuple[float, float] = (0.0, 0.0),
) -> float:  # fmt: skip
    """tr(QΩ)² / tr(QΩQΩ) for V = Σ_c sign_c Σ_g k_g (s_g)², s_g = m_g'ε with
    m_g = 1_g - q_g·1 (the residual totals as linear maps of the errors), k_g the variance's
    factor, Ω = diag(|d|). With a = (c, g) and u_a = sign_c·k_a, the Gram entries are
    G_ab = O_ab + R_ab, O_ab = Σ_{i in a and b} |d_i|, R_ab = -W_a q_b - q_a W_b + W q_a q_b,
    so tr(QΩ) = Σ_a u_a G_aa and tr(QΩQΩ) = Σ_ab u_a u_b G_ab², summed below through each
    row's clusters (a row lies in at most one cluster of each clustering).

    With ``rho`` = (rho_p, rho_g) the working covariance is Imbens and Kolesar's, with
    correlation within players and within games: Ω = alpha·diag(|d|) + L L', with
    alpha = 1 - rho_p - rho_g,
    and L a column √rho_p·√|d|·1_p per player and √rho_g·√|d|·1_g per game. Then the Gram is
    H = alpha·G + B B' with B = M'L, and tr(QΩ) = alpha Σ_a u_a G_aa + Σ_a u_a |b_a|²,
    tr(QΩQΩ) = alpha² Σ_ab u_a u_b G_ab² + 2alpha Σ_k x_k' G x_k + |B' diag(u) B|²_F, x_k = u ∘ B_k.
    Game-level rows lie in no player, so their working variance is (alpha + rho_g)·|d|, a little
    below |d|; this is the working model, not a model of the data."""
    weight = np.abs(rows.d)
    total_w = float(weight.sum())
    comps = _components(rows)
    clusterings = (rows.player, rows.game, rows.seat)
    us, ws, qs = [], [], []
    for comp, sign, clusters in zip(comps, signs, rows.sizes, strict=True):
        if variance == "CR2":
            k = comp.factor
        else:
            k = np.full(clusters, clusters / (clusters - 1) if clusters > 1 else 0.0)
        us.append(sign * k)
        ws.append(comp.w)
        qs.append(comp.q)

    def per_row(values: list[Floats]) -> list[Floats]:
        """For each clustering, the row's cluster's value (0 for rows outside it)."""
        out = []
        for cluster, v in zip(clusterings, values, strict=True):
            inside = cluster >= 0
            row = np.zeros(len(rows.d))
            row[inside] = v[cluster[inside]]
            out.append(row)
        return out

    u_row = per_row(us)
    trace = sum(float((u * (w - 2 * q * w + q**2 * total_w)).sum())
                for u, w, q in zip(us, ws, qs, strict=True))  # fmt: skip
    # Σ u_a u_b O_ab²: diagonal pairs (W_a²) and each row's pairs across clusterings.
    oo = sum(float((u**2 * w**2).sum()) for u, w in zip(us, ws, strict=True))
    for x in range(3):
        for y in range(x + 1, 3):
            oo += 2 * float((u_row[x] * u_row[y] * weight**2).sum())
    # Σ u_a u_b O_ab R_ab, through per-row sums A_i(f) = Σ_{a ∋ i} u_a f_a.
    a_w = sum(per_row([u * w for u, w in zip(us, ws, strict=True)]))
    a_q = sum(per_row([u * q for u, q in zip(us, qs, strict=True)]))
    o_r = float((weight * (-2 * a_w * a_q + total_w * a_q**2)).sum())
    # Σ u_a u_b R_ab², from moments M(f, g) = Σ_a u_a f_a g_a.

    def moment(f: list[Floats], g: list[Floats]) -> float:
        return sum(float((u * a * b).sum()) for u, a, b in zip(us, f, g, strict=True))

    m_ww, m_qq, m_wq = moment(ws, ws), moment(qs, qs), moment(ws, qs)
    r_r = 2 * m_ww * m_qq + 2 * m_wq**2 + total_w**2 * m_qq**2 - 4 * total_w * m_wq * m_qq
    square = oo + 2 * o_r + r_r
    rho_p, rho_g = rho
    if rho_p > 0 or rho_g > 0:
        alpha = 1.0 - rho_p - rho_g
        root = np.sqrt(weight)
        n_players, n_games, _ = rows.sizes
        on_player, on_game = rows.player >= 0, rows.game >= 0
        totals = np.concatenate([
            np.sqrt(rho_p) * _sum(root, rows.player, n_players),
            np.sqrt(rho_g) * _sum(root, rows.game, n_games),
        ])  # fmt: skip
        # B: one block of rows per clustering, columns the players then the games.
        blocks = []
        width = n_players + n_games
        for cluster, clusters, q in zip(clusterings, rows.sizes, qs, strict=True):
            both_p = (cluster >= 0) & on_player
            both_g = (cluster >= 0) & on_game
            flat = np.concatenate(
                [
                    cluster[both_p] * width + rows.player[both_p],
                    cluster[both_g] * width + n_players + rows.game[both_g],
                ]
            )
            values = np.concatenate([np.sqrt(rho_p) * root[both_p],
                                     np.sqrt(rho_g) * root[both_g]])  # fmt: skip
            z = np.bincount(flat, values, minlength=clusters * width).reshape(clusters, width)
            blocks.append(z - np.outer(q, totals))
        b = np.vstack(blocks)
        u = np.concatenate(us)
        trace = alpha * trace + float((u * (b**2).sum(axis=1)).sum())
        x = u[:, None] * b
        starts = np.cumsum([0, *rows.sizes])
        per_row_x = np.zeros((len(rows.d), b.shape[1]))
        for c, cluster in enumerate(clusterings):
            inside = cluster >= 0
            per_row_x[inside] += x[starts[c] + cluster[inside]]
        w_all, q_all = np.concatenate(ws), np.concatenate(qs)
        xw, xq = w_all @ x, q_all @ x
        middle = float((weight[:, None] * per_row_x**2).sum() - 2 * (xw * xq).sum()
                       + total_w * (xq**2).sum())  # fmt: skip
        third = float((((b.T * u) @ b) ** 2).sum())
        square = alpha**2 * square + 2 * alpha * middle + third
    return trace**2 / square if square > 0 else float("nan")


def _working_correlation(rows: _Rows) -> tuple[float, float]:
    """Moment estimates of the working model's correlations within players and within games,
    from the standardised residuals e / √|d| (rows with d = 0 have no working variance and are
    left out): the mean cross-product over pairs of rows sharing a player (or a game) over the
    mean square. Each is kept to [0, RHO_CAP] and their sum to at most RHO_CAP."""
    keep = rows.d != 0
    r = np.zeros(len(rows.d))
    r[keep] = rows.e[keep] / np.sqrt(np.abs(rows.d[keep]))
    scale = float((r[keep] ** 2).mean()) if keep.any() else 0.0
    if scale <= 0:
        return 0.0, 0.0
    found = []
    for cluster, clusters in zip((rows.player, rows.game), rows.sizes[:2], strict=True):
        inside = keep & (cluster >= 0)
        sums = np.bincount(cluster[inside], r[inside], minlength=clusters)
        squares = np.bincount(cluster[inside], r[inside] ** 2, minlength=clusters)
        counts = np.bincount(cluster[inside], minlength=clusters).astype(float)
        pairs = float((counts * (counts - 1)).sum())
        cross = float((sums**2 - squares).sum())
        found.append(min(max(cross / (scale * pairs), 0.0), RHO_CAP) if pairs > 0 else 0.0)
    total = sum(found)
    if total > RHO_CAP:
        found = [f * RHO_CAP / total for f in found]
    return found[0], found[1]


def _effective(rows: _Rows) -> float:
    """min(G*_player, G*_game), G* = (Σ W_g)² / Σ W_g²."""
    weight = np.abs(rows.d)
    found = []
    for cluster, clusters in zip((rows.player, rows.game), rows.sizes[:2], strict=True):
        w = _sum(weight, cluster, clusters)
        found.append(float(w.sum() ** 2 / (w**2).sum()) if (w**2).sum() > 0 else 0.0)
    return min(found)


def _untestable(
    obs: Observations, sides: Sides, reference: Reference, reason: str,
    variance: Variance = "CR1", dof: Dof = "clusters",
) -> Result:  # fmt: skip
    nan = float("nan")
    estimate = obs.total / obs.denominator if obs.denominator != 0 else nan
    return Result(sides, reference, estimate, False, reason, nan, 1.0, nan, (nan, nan),
                  (nan, nan), None, False, obs.players, obs.games, variance, dof)  # fmt: skip


def _test(
    obs: Observations, sides: Sides, reference: Reference,
    variance: Variance = "CR1", dof: Dof = "clusters",
) -> Result:  # fmt: skip
    if reference not in REFERENCES:
        raise ValueError(f"reference is one of {REFERENCES}, got {reference!r}")
    if variance not in VARIANCES:
        raise ValueError(f"variance is one of {VARIANCES}, got {variance!r}")
    if dof not in DOFS:
        raise ValueError(f"dof is one of {DOFS}, got {dof!r}")
    if obs.denominator == 0:
        return _untestable(obs, sides, reference, "the denominator is zero", variance, dof)
    if obs.players < 2:
        return _untestable(obs, sides, reference, "a single player has observations", variance,
                           dof)  # fmt: skip
    if obs.games < 2:
        return _untestable(obs, sides, reference, "a single game has observations", variance,
                           dof)  # fmt: skip
    p_ = parts(obs, variance)
    if np.isnan(p_.total):
        return _untestable(obs, sides, reference, "one cluster holds the whole denominator",
                           variance, dof)  # fmt: skip
    v, fallback = p_.total, False
    signs = (1, 1, -1)
    if v < 0:
        if p_.player >= p_.game:
            v, signs = p_.player, (1, 0, 0)
        else:
            v, signs = p_.game, (0, 1, 0)
        fallback = True
    se = float(np.sqrt(max(v, 0.0)))
    if se == 0:
        return _untestable(obs, sides, reference, "the standard error is zero", variance, dof)
    r = obs.total / obs.denominator
    df: float | None = None
    if reference == "t":
        if dof == "clusters":
            df = min(obs.players, obs.games) - 1
        elif dof == "effective":
            df = _effective(_rows(obs)) - 1
        elif dof == "imbens-kolesar":
            rows = _rows(obs)
            df = _satterthwaite(rows, signs, variance, _working_correlation(rows))
        else:
            df = _satterthwaite(_rows(obs), signs, variance)
        if not df > 0:
            return _untestable(obs, sides, reference, "the degrees of freedom are not positive",
                               variance, dof)  # fmt: skip
    dist = stats.t(df) if df is not None else stats.norm()
    q95, q975 = float(dist.ppf(0.95)), float(dist.ppf(0.975))
    z = r / se
    if sides == "one":
        p, lower = float(dist.sf(z)), r - q95 * se
    else:
        p, lower = float(min(1.0, 2 * dist.sf(abs(z)))), float("nan")
    return Result(sides, reference, r, True, None, se, p, lower, (r - q975 * se, r + q975 * se),
                  (r - q95 * se, r + q95 * se), df, fallback, obs.players, obs.games, variance,
                  dof)  # fmt: skip


def one_sided(
    obs: Observations, reference: Reference = "normal", *,
    variance: Variance = "CR1", dof: Dof = "clusters",
) -> Result:  # fmt: skip
    """H1a or H2a: that the metric exceeds zero."""
    return _test(obs, "one", reference, variance, dof)


def two_sided(
    obs: Observations, reference: Reference = "normal", *,
    variance: Variance = "CR1", dof: Dof = "clusters",
) -> Result:  # fmt: skip
    """H2c: that the mean per-action difference is not zero."""
    return _test(obs, "two", reference, variance, dof)
