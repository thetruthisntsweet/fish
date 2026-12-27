# The confirmatory procedure, written out

Every formula, limit and special case of the tests of H1a, H2a and H2c in the held-out cohort, in the order they
run. The decisions are D141 to D143, D148, D150, D151, D160 and D174, and Research Questions §5.4 and §6 say why. This
page says **how**, fully enough to write the program again without seeing it. LG1 did that in R, and the two agree
([r-check.md](r-check.md)). The code is
`fish_research.confirmatory`. If the two disagree, that is a fault in one of them.

## 1. The table

One table for each hypothesis, with two kinds of row.

| Kind | Columns | Notes |
| --- | --- | --- |
| player row | y, d, player, game | one person in one game, also called a **seat** |
| game row | y, d, game | at most one a game; only H1a has them |

y is a total and d what it is divided by. Any d may be negative (H1a's shares can be). Every number must be
finite. A malformed table stops the analysis. Rows of 0 over 0 are left out first (§9).

Totals below run over **all** rows. W = Σ|d| and D = Σd.

## 2. The estimate

r = Σy / D. Each row's residual is e = y − r·d, so Σe = 0.

## 3. The variance

Rows are clustered three ways: by player, by game, and by seat (each player row alone). A game row belongs to
its game and to no player and no seat. For a cluster g of one clustering:

- s = Σe, its residual total;
- w = Σ|d|, and q = Σd / D, its share of the denominator;
- v = w − 2qw + q²W.

**Why v.** Suppose the errors are independent, with variance proportional to |d|. Then v is the variance of s,
where w would be the variance of the errors' own total. So s² is too small by v / w on average, and CR2 puts
that back:

> V_c = (1 / D²) · Σ_g (w / v) · s²,  V = V_player + V_game − V_seat

When every d is positive, q = w / W and the factor w / v is 1 / (1 − q).

- **A cluster with v ≤ 10⁻¹²·W** has no factor, and the test is not testable: "one cluster holds the whole
  denominator".
- **If V < 0**, the larger of V_player and V_game replaces it (the player's on a tie), and the result says so.

The standard error is √V.

## 4. The working correlation

The degrees of freedom allow for rows of the same player, and rows of the same game, being alike. How alike is
estimated from the residuals. Take the rows with d ≠ 0 and let u = e / √|d|. Then for players, over the player
rows among them,

> ρ_p = [Σ over pairs of different rows of one player of u·u′] / [(number of such pairs) · m],

with ordered pairs in both places, and m the mean of u² over **every** row with d ≠ 0, game rows included. ρ_g is
the same for games, with the game rows in their games.

- Each is then kept between 0 and 0.95. With no such pairs it is 0.
- If they add up to more than 0.95, both are scaled by the same factor so that they add up to 0.95.
- If m is 0, both are 0.

## 5. The degrees of freedom

Satterthwaite's method: choose the t distribution whose variance matches that of V under a working model.

**The model.** The errors have covariance Ω. With α = 1 − ρ_p − ρ_g, the entry for rows i and j is
√|d_i|·√|d_j| times the sum of: α if i = j; ρ_p if they are the same player's; ρ_g if they are in the same game.
A game row has no player, so its own variance is (α + ρ_g)·|d|.

**V as a quadratic form.** For each cluster g write its residual total as s = m′ε, with m_i = 1(i in g) − q, one
entry for each row. V is then ε′Qε / D² with

> Q = Σ over the three clusterings, and their clusters, of sign · (w / v) · m m′,

sign being +1, +1 and −1 for player, game and seat. If one part replaced V (§3), Q has that part alone.

> df = tr(QΩ)² / tr(QΩQΩ)

The estimated correlations change the degrees of freedom and nothing else: the factors of §3 stay as they were.
If df is not positive, the test is not testable. The code gets df from sums over clusters, without the matrices.

## 6. The answer

With z = r / √V, and T the t distribution on df degrees of freedom:

| | H1a, H2a (one-sided) | H2c (two-sided) |
| --- | --- | --- |
| p | P(T > z) | 2·P(T > \|z\|), at most 1 |
| lower bound, 95% | r − T₀.₉₅·√V | none |
| 95% interval | r ± T₀.₉₇₅·√V | the same |
| 90% interval | r ± T₀.₉₅·√V | the same |

**Not testable.** In this order: D = 0; fewer than two players; fewer than two games; a cluster with no factor
(§3); √V = 0; df not positive. Then p = 1, the hypothesis is never supported, and equivalence is never shown.

## 7. The family

**Holm.** Sort the three p-values from small to large. The adjusted values are the running largest of
min(1, 3p₍₁₎), min(1, 2p₍₂₎) and p₍₃₎.

**H2a's checks** (D160). Each hand-blind asker's upper bound must be below 0.01 bits, each hand-using asker's lower
bound above it, and the null simulation must hold its size. A bound that is not a number fails. If any fails, H2a
enters Holm with p = 1. Otherwise it enters with its own p, even if its estimate turns out too small below.

| Verdict | When, taking the first that applies |
| --- | --- |
| not testable | §6 |
| not interpretable | H2a, if a check failed |
| not supported | H2a, if r is not above 0 and above every hand-blind asker's upper bound |
| supported | the adjusted p is at most 0.05 |
| not supported | otherwise |

## 8. Equivalence and the bootstrap

**RQ1's equivalence in the cohort** (Research Questions §6). The margin is δ = max(0.0140, 2.80 · SE₁₅₀), recorded
before any test set is opened. It is shown only if both 90% intervals lie strictly inside (−δ, δ): the one in §6
and the bootstrap's. A test that is not testable shows none.

**In the in-population set** δ is 0.0140, and only the bootstrap's 90% interval there has to lie strictly inside.

**The game-level bootstrap** is reported beside each test and changes no verdict. Whole games are drawn with
replacement, 10,000 times, and the ratio is worked out for each draw. One-sided p = (1 + number of ratios ≤ 0) /
10,001. Two-sided, twice the smaller of that and the same with ≥ 0, at most 1. The intervals are percentiles. If
any draw has a zero denominator there is no bootstrap, and no equivalence. If it and §6 fall on different sides of
p = 0.05, before Holm, or if there is no bootstrap, that is reported as a concern.

## 9. A seat with nothing to count

**The rule (D174).** A row with y = 0 and d = 0 is not an observation, and is left out before anything else: §1 to §8
never see it. A player or game with no other row does not count. A game row with d = 0 and y not 0 stays, since a
game can have gain and no share left for it.

**Why it is needed.** A player who makes no ask in a game has y = 0 and d = 0 for H2a. Its seat has w = 0 and v = 0, so
§3 would give it no factor, and the whole test would come out as not testable with p = 1, however much other data
there was. The code did that until 26 December 2026. It was found while this page was being written.

- **It took one such row.** In 300 games between random players (B0), 18 had a seat that never asked. In 300
  between full-memory B1s none did.
- **H1a could have had it too**, from a seat whose share is exactly 0.
- **SS1's results stand.** Its simulated denominators are never 0, or its tests would have come out not testable.

**Left as it was: a player row with d = 0 and y not 0.** It should not occur, since a seat's bits come from the asks
or card-decisions that d counts. If one did, the test would come out as not testable, with the reason "one cluster
holds the whole denominator", which would be wrong. T6.6 should look for such rows before it runs the tests, and the R check beside it refuses them.
