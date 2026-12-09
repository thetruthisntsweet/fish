# SS1: is the game the right unit to resample?

Every interval in the paper is a game-level bootstrap (Research Questions §5.4): games are
resampled as if they were independent. But the same people play many games, so a player's
lasting habits make their games depend on each other. SS1 (Maths Stretch Goals; the plan is
the planning doc's "SS1 Simulation Plan" tab) simulates corpora in which players have lasting
traits, and measures how often each interval method covers the truth. This page records the
run of 8 December 2026 and what follows from it (D135). The comparison with real games waits
for the training split after the freeze (week of 1 March), together with SS2.

## 1. What was simulated

`fish_research.ss1` (code), `scripts/ss1_simulate.py` (the run).

- **A corpus** has 300 players. 15% of them form the held-out cohort and play only with each
  other: 150 games, all of them the cohort test set. Everyone else plays 950 games, split by
  game 70/15/15 into train, validation and the in-population test set, and a separate
  1,000-game set for the MDE comparison. Players are seated in proportion to an activity
  weight exp(shape × z); the shape sets how heavy-tailed participation is.
- **An observation** is one player's events in one game, plus one game-level observation per
  game for RQ1. Each piece of RQ1's gain is credited to the player whose event caused it, and
  the denominator is shared out by exposures estimated on the validation split, with the
  game-level observation taking the rest (the plan's item 2). RQ2's observation is a player's
  actions and their leakage.
- **The truth** for the cohort and the 1,000-game set is the population ratio, for new players;
  for the in-population set it is the ratio with its own players' traits held fixed (decided
  8 December).
- **The methods**: the game bootstrap (planned), two-way cluster-robust errors on players and
  games (Cameron, Gelbach and Miller, 2011), and the pigeonhole bootstrap (Owen, 2007). RQ1's
  crossed methods are run with both the estimated and the fallback shares; each corpus's
  validation split chooses which applies.
- **The run**: 34 settings (`fish_research.ss1.run.grid`), 2,000 corpora each, 1,999
  resamples per bootstrap, root seed 20261208. The central grid is ρ ∈ {0, 0.02, 0.05, 0.1,
  0.2} by participation shape ∈ {0.5, 1.0, 1.5}, with a more extreme 2.5 beside it. The stress
  settings are informative participation, traits in only some kinds of event, a trait carried
  to the next seat, players who differ in their mix of events, the cohort's shift
  (proportional and asks-only), and fresh players. ρ is the player share of an average
  observation's variance.

Rerun or extend it with `uv run python scripts/ss1_simulate.py --out <folder>`. A setting
already in the folder with the same root, corpora and resamples is read back, not rerun. The
full tables are in [ss1-summary.md](ss1-summary.md), written by that command.

## 2. The simulation's own checks (the plan's item 6)

| Check | Result |
|---|---|
| Game bootstrap coverage with no traits (ρ 0, shape 1.0), six cells | 94.2–95.7% |
| The same with fresh players, who never play twice (ρ 0.2) | 93.9–95.6% |
| Two-way variance over the game bootstrap's, ρ 0 | 0.97–1.00 |
| A 150-game test set's standard error over the pilot's (docs/mde.md §3) | 1.08 (RQ1), 1.06 (RQ2) |
| Cohort against in-population, game bootstrap, ρ 0.1 | 80.0% vs 94.3% (RQ1), 73.9% vs 95.2% (RQ2) |
| Two-way width, estimated over fallback shares, players with different event mixes | 0.996–1.000 |

Every check passes: the simulation reproduces the bootstrap's nominal coverage where it should,
and the scales are the pilot's.

## 3. Results

**The game bootstrap undercovers wherever the claim is about new players.** Coverage of its
95% interval, participation shape 1.0:

| Test set, question | ρ 0 | 0.02 | 0.05 | 0.1 | 0.2 |
|---|---|---|---|---|---|
| Cohort, RQ1 | 95.3% | 91.9% | 87.1% | 80.0% | 68.4% |
| Cohort, RQ2 | 94.8% | 90.3% | 83.8% | 73.9% | 59.9% |
| In-population, RQ1 | 94.3% | 94.3% | 94.2% | 94.3% | 94.6% |
| In-population, RQ2 | 95.2% | 95.2% | 95.1% | 95.2% | 95.0% |
| 1,000 games, RQ1 | 95.7% | 90.0% | 82.5% | 72.4% | 58.4% |
| 1,000 games, RQ2 | 94.2% | 88.5% | 79.0% | 68.0% | 53.8% |

Heavier participation makes it worse: at shape 1.5 and ρ 0.2 the cohort's coverage is 61.7%
(RQ1) and 53.4% (RQ2), and at the extreme shape 53.2% and 45.4%. The in-population set holds,
because its claim is about its own players, which is what the game bootstrap estimates.

**The two-way interval is close to nominal, and costs nothing when there are no traits.**
Shape 1.0, with the shares each corpus chose:

| | ρ 0 | 0.02 | 0.05 | 0.1 | 0.2 |
|---|---|---|---|---|---|
| Cohort, RQ1: coverage | 95.2% | 94.8% | 94.3% | 94.1% | 94.0% |
| Cohort, RQ1: mean width (game bootstrap's) | 0.0210 (0.0210) | 0.0235 (0.0211) | 0.0269 (0.0212) | 0.0320 (0.0213) | 0.0418 (0.0217) |
| Cohort, RQ2: coverage | 94.2% | 94.4% | 94.5% | 94.0% | 93.5% |
| 1,000 games, RQ1: coverage | 95.8% | 95.1% | 95.0% | 94.8% | 94.4% |
| 1,000 games, RQ2: coverage | 93.7% | 94.5% | 94.3% | 94.9% | 95.5% |

Its worst coverage over the expected shapes is 93.0% (cohort RQ1) and 92.0% (cohort RQ2), both
at shape 1.5 and ρ 0.2, and 92.8% and 93.7% for the 1,000-game set. At the extreme shape it
falls to 90.0–91.6%. On the in-population set, once players have traits (ρ ≥ 0.05), it
over-covers (95.6–99.9%), as expected for a target that holds traits fixed.
V never came out negative, in any cell, so the max(V_player, V_game) fallback was never used.

**The pigeonhole bootstrap is conservative.** With no traits it covers 98.3–99.5% and is about
28% wider than the game bootstrap (cohort RQ1: 0.0270 against 0.0210). Its advantage shows only
in the stress settings below.

**Stress settings** (cohort; game bootstrap / two-way / pigeonhole coverage):

| Setting | RQ1 | RQ2 |
|---|---|---|
| Trait rises with activity, κ 0.3, ρ 0.1 | 72.0 / 91.5 / 95.3% | 67.3 / 91.9 / 96.4% |
| Trait rises with activity, κ 0.6, ρ 0.1 | 69.5 / 87.6 / 91.8% | 65.8 / 90.2 / 94.5% |
| Trait in asks only, ρ 0.1 | 80.0 / 94.0 / 97.0% | 74.0 / 94.0 / 97.2% |
| Trait in calls and choices only, ρ 0.1 | 80.0 / 94.0 / 97.0% | 74.5 / 94.1 / 97.3% |
| Half a trait carried to the next seat, ρ 0.05 | 78.8 / 87.6 / 94.6% | 83.8 / 94.5 / 98.0% |
| Half a trait carried to the next seat, ρ 0.1 | 68.1 / 84.0 / 90.2% | 73.9 / 94.0 / 97.3% |

- **Carried traits** are the dependence the actor attribution leaves behind (the plan's item
  5). They cost RQ1's two-way interval real coverage; RQ2, whose leakage belongs to the actor
  alone, is unaffected.
- **The shares**: estimated and fallback shares give the same coverage and width everywhere.
  With the cohort's shift confined to asks, two-way coverage with the estimated shares differs
  from the proportional shift's by +0.05 ± 0.05 points on paired corpora, so the estimated
  exposures are safe (item 6's cascade: use the estimated shares). The fallback shares applied
  in 4.2% of corpora with no traits and up to 24.3% at the extreme shape, at no cost.

## 4. What follows (D135)

- **The decision rule** (8 December) applies: the game bootstrap's coverage is below 93% at
  ρ ≥ 0.05 for the held-out cohort, for RQ1 and for RQ2. So the paper reports the two-way
  interval beside the planned one for the cohort test set, for both questions. It already falls
  below 93% at ρ 0.02. For the in-population test set the planned interval stands alone. Dr.
  Hany agreed to this on 8 December, with the planned interval primary.
- **The MDEs at 1,000 games**: the 1,000-game set behaves like the cohort. It is not a test
  set, but docs/mde.md §4 recomputes the MDEs at 1,000 games, so that recomputation also gives
  each MDE from the two-way standard error, with the measured ρ (SS2).
- **Limits to state with the two-way interval**: it undercovers modestly (90–92%) when
  participation is more extreme than expected, and more (87.6–92.7% for RQ1) when the most
  active players also have the strongest traits, or (84–88%) when a gain carries another
  player's trait. SS2 measures ρ; the comparison with real games in March shows whether the
  two-way and game bootstrap intervals differ there as here.

## 5. Not used

The pigeonhole bootstrap's standard deviation of resampled ratios is not a usable standard
error with the estimated shares: reweighting players and games separately means a game's
shares no longer sum to its card-decisions, so a few resamples have a denominator near zero.
Its percentiles are unaffected, and the summary leaves that column blank.
