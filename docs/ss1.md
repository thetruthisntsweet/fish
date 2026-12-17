# SS1: is the game the right unit to resample?

Every interval in the paper is a game-level bootstrap (Research Questions §5.4): games are
resampled as if they were independent. But the same people play many games, so a player's
lasting habits make their games depend on each other. SS1 (Maths Stretch Goals; the plan is
the planning doc's "SS1 Simulation Plan" tab) simulates corpora in which players have lasting
traits, and measures how often each interval method covers the truth. This page records the
runs of 8 and 9 December 2026, an independent review of them, and what follows (D135, D136).
The comparison with real games waits for the training split after the freeze (week of
1 March), together with SS2.

Every coverage below is from 2,000 corpora, so its Monte Carlo standard error is about 0.5
points near 95% and 1 point near 70% (the full tables give it cell by cell).

## 1. What was simulated

`fish_research.ss1` (code), `scripts/ss1_simulate.py` (the run).

- **A corpus** has 300 players. 15% of them form the held-out cohort and play only with each
  other: 150 games, all of them the cohort test set. Everyone else plays 950 games, split by
  game 70/15/15 into train, validation and the in-population test set, and a separate
  1,000-game set for the MDE comparison. Players are seated in proportion to an activity
  weight exp(shape × z); the shape sets how heavy-tailed participation is.
- **An observation** is one player's events in one game, plus one game-level observation per
  game for RQ1. Each event's expected gain is drawn from its own kind (ask, call, after-call
  choice) and stage, so a player's gain follows their actual events. Each piece of RQ1's gain
  is credited to the player whose event caused it, and the denominator is shared out by
  exposures estimated by kind and stage on each corpus's own validation split, with r_val
  from the same split; the game-level observation takes the rest (the plan's item 2). The
  fallback shares, card-decisions only, apply when r_val's 95% interval includes zero. RQ2's
  observation is a player's actions and their leakage.
- **The truth** for the cohort and the 1,000-game set is the population ratio, for new players;
  for the in-population set it is the ratio with its own players' traits held fixed (decided
  8 December).
- **The methods**: the game bootstrap (planned); two-way cluster-robust errors on players and
  games (Cameron, Gelbach and Miller, 2011), with the shares each corpus's validation split
  chose, and V's negative-value fallback, the larger of V_player and V_game (decided
  8 December); and the pigeonhole bootstrap (Owen, 2007), players and games resampled
  independently and the ratio recomputed with the weights, using the fallback shares for RQ1
  (decided 9 December, §6).
- **Two calibrations of the gain by kind of event.** In the plausible one, kind factors
  (1.2, −0.5, 0.3), a call's expected gain is negative, as the plan expects, and asks carry
  101.4% of the expected gain. In the stress one, (0.6, 6.5, 6.5), calls and choices carry
  about half (asks 50.5%), at the same total gain and observation sizes, and players lean
  toward or away from asks (mix 1.0). The shift and mix checks run under both (§3.4).
- **The run**: 39 settings (`fish_research.ss1.run.grid`), 2,000 corpora each, 1,999
  resamples per bootstrap, root seed 20261208. The central grid is ρ ∈ {0, 0.02, 0.05, 0.1,
  0.2} by participation shape ∈ {0.5, 1.0, 1.5}, with a more extreme 2.5 beside it. The stress
  settings are informative participation, traits in only some kinds of event, a trait carried
  to the next seat (carry 0.1, 0.2 and 0.5), players who differ in their mix of events, the
  cohort's shift (proportional and asks-only, under both calibrations), and fresh players.
  ρ is the player share of an average observation's variance. Each test set's distinct players
  are recorded: about 44 in the cohort at shape 1.0 (34 at the extreme shape).

Rerun or extend it with `uv run python scripts/ss1_simulate.py --out <folder>`. A setting
already in the folder, with the same root, corpora, resamples, pigeonhole version and
definition, is read back, not rerun. The full tables are in [ss1-summary.md](ss1-summary.md),
written by that command.

## 2. The simulation's own checks (the plan's item 6)

| Check | Result |
|---|---|
| Game bootstrap coverage with no traits (ρ 0, shape 1.0), six cells | 94.2–95.7% |
| The same with fresh players, who never play twice (ρ 0.2) | 93.9–95.6% |
| Two-way variance over the game bootstrap's, ρ 0 | 0.97–1.00 |
| A 150-game test set's standard error over the pilot's (docs/mde.md §3) | 1.08 (RQ1), 1.06 (RQ2) |
| Cohort against in-population, game bootstrap, ρ 0.1 | 80.0% vs 94.3% (RQ1), 73.9% vs 95.2% (RQ2) |
| Scores centred with no traits, estimated shares (500 noisy corpora, five settings) | slope −0.016 to −0.007, each within 1.8 standard errors of zero |
| The two-way formula against a hand calculation | tests, including four players, three games and eight seats, so each part's own cluster count is checked |
| The stress calibration's shift is not nearly proportional (a test) | truths 12.4% apart |
| The 9 December rerun reproduces the 8 December fallback and RQ2 pigeonhole cells (comparing the two runs' summaries) | 204 of 204 identical |

The scores-centred slope is a cohort player's summed RQ1 score against the number of games
they play, as a fraction of an observation's mean gain; zero is centred, and it holds with the
cohort's shift, proportional or confined to asks, under both calibrations. The five slopes are
all slightly negative, and they are not independent: the settings share their corpora, and
the three plausible ones give identical values. Two of these checks
are weaker than they look: the pilot's standard error is calibrated in by the simulation's
noise scale, so that ratio checks the units rather than the method; and the hand-made examples
check the formula, not the actor attribution, which the simulation does not perform (§7).

## 3. Results

### 3.1 The game bootstrap undercovers wherever the claim is about new players

Coverage of its 95% interval, participation shape 1.0:

| Test set, question | ρ 0 | 0.02 | 0.05 | 0.1 | 0.2 |
|---|---|---|---|---|---|
| Cohort, RQ1 | 95.3% | 91.9% | 87.1% | 80.0% | 68.4% |
| Cohort, RQ2 | 94.8% | 90.3% | 83.8% | 73.9% | 59.9% |
| In-population, RQ1 | 94.3% | 94.3% | 94.2% | 94.3% | 94.6% |
| In-population, RQ2 | 95.2% | 95.2% | 95.1% | 95.2% | 95.0% |
| 1,000 games, RQ1 | 95.7% | 90.0% | 82.5% | 72.4% | 58.4% |
| 1,000 games, RQ2 | 94.2% | 88.5% | 79.0% | 68.0% | 53.8% |

Heavier participation makes it worse: at shape 1.5 and ρ 0.2 the cohort's coverage is 61.7%
(RQ1) and 53.4% (RQ2), and at the extreme shape 53.2% and 45.4%. The cohort's 150 games are
150 samples of games but only about 44 of people, and the game bootstrap sees only the first.
The 1,000-game set is worse still, because more games shrink the game noise but not the player
noise. The in-population set holds, because its claim is about its own players, which is what
the game bootstrap estimates.

### 3.2 The two crossed intervals

Cohort, shape 1.0, coverage (mean width):

| | ρ 0 | 0.02 | 0.05 | 0.1 | 0.2 |
|---|---|---|---|---|---|
| RQ1, game bootstrap | 95.3% (0.0210) | 91.9% (0.0211) | 87.1% (0.0212) | 80.0% (0.0213) | 68.4% (0.0217) |
| RQ1, two-way | 95.2% (0.0210) | 94.8% (0.0235) | 94.3% (0.0269) | 94.1% (0.0320) | 94.0% (0.0418) |
| RQ1, pigeonhole | 98.6% (0.0271) | 98.3% (0.0291) | 97.8% (0.0319) | 97.2% (0.0364) | 96.7% (0.0453) |
| RQ2, two-way | 94.2% (0.0091) | 94.4% (0.0106) | 94.5% (0.0127) | 94.0% (0.0157) | 93.5% (0.0213) |
| RQ2, pigeonhole | 99.2% (0.0128) | 98.7% (0.0140) | 98.0% (0.0157) | 97.3% (0.0183) | 96.6% (0.0233) |

The worst coverage over the expected shapes at ρ ≥ 0.05, with the extreme shape beside it:

| | Game bootstrap | Two-way | Pigeonhole |
|---|---|---|---|
| Cohort, RQ1 | 61.7% (53.2%) | 93.0% (91.6%) | 95.7% (94.5%) |
| Cohort, RQ2 | 53.4% (45.4%) | 92.0% (90.0%) | 95.1% (93.9%) |
| 1,000 games, RQ1 | 43.9% (29.1%) | 92.8% (90.0%) | 94.7% (92.0%) |
| 1,000 games, RQ2 | 41.3% (25.8%) | 94.0% (91.1%) | 95.6% (93.8%) |

- **The two-way interval** is close to nominal over the expected shapes and costs nothing when
  there are no traits: its width is the game bootstrap's at ρ 0. It runs short, 92.0–93.0% for
  the cohort at shape 1.5 and ρ 0.2 and 90–92% at the extreme shape, as cluster-robust errors
  do with about 44 clusters. V never came out negative, in any cell.
- **The pigeonhole bootstrap** holds about 95% where the two-way interval runs short, at the
  price of width: with no traits it covers 98.5–99.5% and is 28–43% wider than the two-way
  interval over the expected shapes; at shape 1.5 and ρ 0.2 it is 7% wider for cohort RQ1
  (0.0501 against 0.0470).
- On the in-population set both over-cover once players have traits (two-way up to 99.9%,
  pigeonhole up to 100.0%), as expected for a target that holds traits fixed; the game
  bootstrap is the right interval there.

### 3.3 Stress settings, and where coverage is lost

Cohort, coverage of game bootstrap / two-way / pigeonhole:

| Setting | RQ1 | RQ2 |
|---|---|---|
| Trait rises with activity, κ 0.3, ρ 0.1 | 72.0 / 91.5 / 95.5% | 67.3 / 91.9 / 96.4% |
| Trait rises with activity, κ 0.6, ρ 0.1 | 69.5 / 87.6 / 92.1% | 65.8 / 90.2 / 94.5% |
| Trait in asks only, ρ 0.1 | 80.0 / 94.0 / 97.2% | 74.0 / 94.0 / 97.2% |
| Trait in calls and choices only, ρ 0.1 | 80.0 / 94.0 / 97.2% | 74.5 / 94.1 / 97.3% |
| Carry 0.1, ρ 0.1 | 77.5 / 92.5 / 96.5% | 73.9 / 94.0 / 97.3% |
| Carry 0.2, ρ 0.1 | 74.9 / 90.8 / 95.5% | 73.9 / 94.0 / 97.3% |
| Carry 0.5, ρ 0.1 | 68.1 / 84.0 / 90.0% | 73.9 / 94.0 / 97.3% |

- **Carried traits**, a share of the previous seat's trait in each RQ1 observation, are the
  dependence the actor attribution leaves behind (the plan's item 5). The two-way interval
  falls from 92.5% to 84.0% as the carry grows from 0.1 to 0.5, and the pigeonhole bootstrap
  from 96.5% to 90.0%; the 1,000-game set's two-way interval goes 93.0%, 90.8%, 83.0%. RQ2,
  whose leakage belongs to the actor alone, is unaffected. The carry values are stress values:
  how much a gain carries in real play is not known before the freeze.
- **Traits in only some kinds of event** give the same results as traits in all of them
  (80.0 / 94.0 / 97.2% either way), because a player's trait is one number that shows in the
  chosen kinds; the plan's "distinctive asker with ordinary calls" is not simulated (§7).
- **Coverage is lost to the standard error, not to bias.** The bias is small everywhere: at
  most 4% of the RMSE for RQ1, and 9.5% at worst, κ 0.6, ρ 0.1, for the 1,000-game set's RQ2
  (−0.00024 against an RMSE of 0.00252, 4 Monte Carlo errors from zero, so real but too small
  to move coverage much). How the standard error fails differs between settings. In the
  central grid it is right on average but noisy: cohort RQ1's two-way RMS SE is 0.985 of the
  RMSE at shape 1.5, ρ 0.2, and coverage is lost in the corpora whose standard error comes out
  small by chance, as it is with about 42–44 clusters. Under informative participation and
  carried traits it is too small on average: 0.86 of the RMSE at κ 0.6, ρ 0.1, and 0.75 at
  carry 0.5, ρ 0.1 (the pigeonhole bootstrap's 0.97 and 0.85), because the two-way formula
  does not model that dependence. The split by standard error shows the same: in the quarter
  of corpora with the smallest standard errors, cohort RQ1's two-way interval covers 87.8%
  against 94.8% in the rest at shape 1.5, ρ 0.2, and 74.2% against 92.1% at κ 0.6; but even
  with no traits and well-calibrated errors (the stress mix setting, ρ 0, RMS SE 1.02 of the
  RMSE) it covers 92.0% against 96.3%, so part of any such gap is the noise in an estimated
  standard error.

### 3.4 The shares

- **A shift by kind of event**, with the cohort's gain a third above the validation split's in
  asks only, against the same shift in every kind (item 6):
  - *Plausible calibration*: the two cohort truths are 0.3% apart (0.02667 and 0.02676),
    because asks carry about all of the gain. A shift confined to asks is nearly proportional
    here, and the comparison cannot tell the shares apart: two-way coverage moves +0.05 ±
    0.05 points with the estimated shares and not at all with the fallback ones.
  - *Stress calibration*: the truths are 12.4% apart. With the estimated shares, two-way
    coverage goes from 95.2% to 95.0%, −0.25 ± 0.15 points on paired corpora: within the rule
    (lower by more than twice its standard error would be −0.30), so the estimated shares are
    used, though not by a wide margin. The fallback shares fail the rule: their coverage drops
    0.70 ± 0.19 points against their own proportional run, from 97.7% to 97.0%. The cascade
    does not reach them, since the estimated shares pass. The pigeonhole bootstrap, which
    uses the fallback shares and is not part of the rule, fails the same check: it drops
    0.25 ± 0.11 points, from 99.4% to 99.2%. Both failures run under the fallback artefact
    below, which may contribute to them. The fallback shares applied in 6.7% of corpora in
    both runs.
- **Players who differ in their mix of events**: in the plausible calibration (mix 0.5) the
  estimated and fallback shares give the same width (two-way 0.996–1.000, pigeonhole
  1.000–1.002). In the stress calibration (mix 1.0) the fallback shares err wide, as the plan
  expected: the two-way interval is 12% wider for the cohort and 21% for the 1,000-game set,
  covering 97.1% and 98.2%, and the pigeonhole bootstrap is 8% and 15% wider.
- **The fallback shares, corpus by corpus.** They apply in 4.2% of corpora with no traits, up
  to 24.3% at the extreme shape and ρ 0.2. The corpora that choose them are not typical ones:
  for the 1,000-game set, the chosen two-way interval covers 85.2% in them against 91.5% in the
  rest at the extreme shape and ρ 0.2 (88.4% against 95.2% at shape 1.0), and for the cohort
  the reverse (97.1% against 93.6% at shape 1.0, ρ 0.2). In the plausible calibration the
  estimated shares cover about the same in those corpora (85.8% and 88.8%), so the difference
  is in the corpora, not the share method; presumably r_val is near zero where the game-level
  statistic is unusual, though the tables do not show the mechanism. In the plausible
  calibration overall coverage is the same with either kind of share; in the stress
  calibration the fallback shares cover more (the mix bullet above).
- **An artefact of the simulation in the fallback shares.** The fallback gives every
  card-decision to the players, while the simulated game-level observation carries some of the
  gain (12.5% in the plausible calibration, by a noise-free run outside the summary). So the fallback's player scores drift down with
  every game: by 0.12 of an observation's gain per game in the plausible calibration and 0.07
  in the stress one, against about zero with the estimated shares. In real games the
  game-level observation, the opening gain, is close to zero, so this drift should not occur
  there. Its effect on the reported widths is negligible in the plausible calibration (cohort
  RQ1's two-way width 0.02112 against 0.02111 at shape 0.5, ρ 0). In the stress calibration
  the fallback's extra width, and its failed shift check, combine the real effect of players'
  different event mixes with this artefact; every stress setting has the same mix, so the run
  cannot separate them.

## 4. What follows (D135, D136)

- **The decision rule** (8 December) applies: the game bootstrap's coverage is below 93% at
  ρ ≥ 0.05 for the held-out cohort, for RQ1 and for RQ2 (for both, already at ρ 0.02). So, as Dr. Hany
  agreed on 8 December, the paper reports the two-way interval beside the planned one for the
  cohort test set, for both questions, with the planned interval primary. For the
  in-population test set the planned interval stands alone.
- **The pigeonhole bootstrap, for information.** It holds about 95% where the two-way interval
  runs short (§3.2), at 28–43% more width with no traits, and, using the fallback shares, it
  fails the stress shift check (§3.4). Reporting it instead of the two-way
  interval would reopen a rule agreed before the results, on the strength of the results; this
  page does not propose it. It is recorded so that Dr. Hany can see the alternative.
- **The MDEs at 1,000 games**: the 1,000-game set is not a test set, but its claim, like the
  cohort's, is about new players, and it behaves like the cohort, and worse. So docs/mde.md
  §4's recomputation also gives each MDE from the two-way standard error, with the measured ρ
  (SS2).
- **Limits to state with the two-way interval**: it undercovers when participation is more
  extreme than expected, when the most active players also have the strongest traits, and
  when a gain carries another player's trait (§3.3); in the last two its standard error is
  too small on average, not only noisy. SS2 measures ρ; the comparison with real
  games in March shows whether the intervals differ there as here.

## 5. Questions for Dr. Hany, and what was decided

1. **The cohort's equivalence rule.** Research Questions §6 says a near-zero RQ1 gain is
   reported as smaller than ±0.0140 bits per card if both of the cohort's 90% intervals lie
   inside it. That margin is the MDE at 150 games, 2.80 game-level standard errors. Even with
   independent games, a true gain of exactly zero passes such a test only about 75% of the
   time at the pilot's standard error, because the interval's own half-width uses up 1.645 of
   the 2.80; the simulated standard error is 1.08 times the pilot's, so the game-level interval
   alone passes 66.7% of the time at ρ 0. With lasting traits the two-way interval widens and
   the rule fails more often. The share of corpora in which a true gain of zero passes, cohort
   RQ1, shape 1.0 (shape 1.5 in brackets):

   | ρ | 0 | 0.02 | 0.05 | 0.1 | 0.2 |
   |---|---|---|---|---|---|
   | Game-level interval alone | 66.7% | 60.4% | 55.0% | 46.2% | 35.7% |
   | With the two-way interval | 65.2% (65.0%) | 49.8% (44.8%) | 31.2% (23.8%) | 11.1% (7.2%) | 0.8% (0.4%) |
   | With the pigeonhole interval, for information | 36.6% | 23.2% | 10.0% | 2.1% | 0.0% |

   The table measures power: how often a true zero is declared equivalent. The game-level
   interval alone loses power as ρ grows because the estimate spreads; its larger fault, which
   this table does not measure, is that it is too narrow, so with a true gain near the margin
   it would declare equivalence too often. The two-way
   interval is exact from its standard error; the bootstraps' 90% intervals are taken as normal
   from their resampled standard deviations. The in-population set's rule uses the game-level
   interval alone. **Decided 9 December (D137), under Dr. Hany's delegation:** the cohort's
   margin is 2.80 times its two-way standard error at 150 games, from docs/mde.md §4's
   recomputation with SS2's ρ, never below ±0.0140, recorded before any test set is opened.
   A true gain of zero then passes about two times in three at any ρ; the in-population set
   keeps ±0.0140.
2. **A rule for the pigeonhole bootstrap's cancelled resamples**, only if it is ever used
   (§6). Every pigeonhole interval records the share of its resamples whose denominator
   cancels. In the central grid no corpus had more than 2.5% of its resamples cancelled; in the
   stress calibration 10 cohort corpora in 2,000 did, and all 10 covered the truth (against
   99.2% for the cell as a whole, so this says little). A proposed rule, if wanted: an interval
   with more than 2.5% of its resamples cancelled is not reported and the two-way interval
   stands, since enough cancelled resamples can move a percentile. The simulation gives no sign
   that such intervals undercover.

## 6. The pigeonhole bootstrap's denominators

The pigeonhole bootstrap weights each player observation by (player draws) × (game draws) and
each game-level observation by its game's draws alone, so a resample's shares no longer sum to
its games' card-decisions. With the estimated shares, a player's share can be far above its
game's card-decisions, with a negative game-level remainder bringing the game back, and when
r_val is near zero a resample's denominator can cancel and give an absurd ratio. In the
8 December run a few cells' spread of resampled ratios was a thousand times the usual, though
their percentiles, and so their coverage and width, were barely affected. Two remedies
were tried on 9 December:

- **Resampling the delta-method scores**, r + Σ (w − 1) z: no denominator, but it loses the
  ratio's nonlinearity. In a run of 9 December it covered up to 4.6 points less than the
  reweighted ratio at the same width, RQ2 included (whose denominators never cancel), and was
  dropped. A check on 300 corpora at the extreme shape showed why: when a few heavy players
  pull the estimate away from the truth, the reweighted ratio's interval moves back toward the
  truth (correlation +0.41) and the scores' moves away (−0.58). Neither that run's summary nor
  the check is kept in the repository; the code is in the git history.
- **The fallback shares, card-decision counts, in the reweighted ratio**: the same coverage as
  the estimated shares where both were run (cohort RQ1, shape 1.5, ρ 0.2: 95.7% against 95.6%
  in the 8 December run, in docs/ss1-summary.md's git history) and no blow-up in the central
  grid. This is what RQ1's pigeonhole bootstrap uses.

Every pigeonhole interval now records the share of its resamples whose denominator cancels:
Σ w·d over Σ w·|d|, the share of its mass that survives the signs, below half the observed
corpus's. A resample that only drops heavy players makes the denominator smaller without
cancelling it and is not counted, so for RQ2, whose denominators are counts, it reads zero by
construction. With the fallback shares it reads zero across the central grid except at shapes
1.5 and 2.5, where at most 0.05% and 0.2% of one corpus's resamples cancel. In the stress
calibration it reads 0.059% on average, with 10 corpora over 2.5% and one at 28.6%: with a
strong lean toward asks and heavy participation, one player can hold most of the cohort's
shares, and a resample that leaves them out is left mostly with the negative remainders. Real
play is unlikely to look like this, since a player's asks are bounded by their turns.

## 7. What the simulation does not cover

- **Traits that differ by kind of event** for the same player (a distinctive asker with
  ordinary calls, and the reverse), which the plan's item 5 asks for. Each player has one
  trait, shown in the chosen kinds of event.
- **The game-level share of variance**, fixed at 0.2 of an average observation's, and the
  noise, which item 5's sweep would vary; only ρ and participation are swept.
- **The actor attribution itself and multi-actor votes.** The simulation draws each
  observation's total directly and has no events to attribute; the votes after a wrong call,
  split among the voters (decided 8 December), are not simulated. The attribution's exactness
  is a property of the real-data code, tested there.
- **r_val's interval**, which decides between the estimated and the fallback shares, uses a
  game-level standard error, the kind this study finds too small when players recur, so the
  fallback may apply less often than it should.
- **The real data's r_val and share method** are recorded from the validation split after the
  freeze, before the test sets are opened.
- **The fallback artefact** (§3.4): the simulated game-level observation carries some gain
  where a real game's carries about none.

## 8. The extension's generator (D142, D143)

The SS1 extension runs the whole confirmatory procedure (`fish_research.confirmatory`) on
corpora from this generator, so each confirmatory hypothesis's effect can be set on its own.
Every default leaves a corpus bit for bit as before; the tests compare digests taken before
the change.

- **H1a**: the cohort's gain per card-decision, through `cohort_shift` (-1 makes it zero; the
  true shares then fall back to the unshifted expected gain over μ).
- **H2a**: `cohort_leak`, the cohort's leakage per action (default `leak`).
- **H2c**: `b2_leak`, B2's expected leakage per action at the same decision points. Each player
  observation gets B2's leakage over the same actions, drawn from a new stream appended after
  the others: the same game effect as the human's, since B2 plays from the same positions, no
  trait, and noise `b2_noise` (default 0.5) times the human's. H2c's observations are the
  per-action differences, human less B2, and its truth is the cohort's RQ2 truth less `b2_leak`.
- **A cohort with its own player share**: `cohort_rho` sets the cohort players' traits from the
  same draws at that share, the other players' unchanged. D142's stress setting gives the
  cohort twice the training split's ρ.

The other stress settings (participation shape 2.5, informative participation, carryover)
were already here.
