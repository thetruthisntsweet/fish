# Minimum detectable effects (T4.2)

Research Questions §5.4: "A minimum detectable effect for each primary metric is computed from
the pilot (T4.2) and recorded before launch." Dr. Hany decided that this is enough, with no
target sample size (§6). This page records how they are computed, and, from the pilot, what
they are. The figures go in §3 before the study opens on 8 December 2026, and are not changed
afterwards. Recomputing them once B2 and B3 exist (§4) adds a section; it does not replace
this one.

## 1. What an MDE is here

The smallest true effect that the planned analysis would find with **80% power** in a
**two-sided test at 5%**: `MDE = (z(0.975) + z(0.80)) x SE = 2.80 x SE`, where SE is the
standard error of the primary metric over the games analysed. The SE is a **game-level
bootstrap** (10,000 resamples, seed 20261208), the same resampling the analysis uses (§5.4),
measured over the pilot's corpus games and scaled to `n` games by `sqrt(pilot games / n)`.
That scaling assumes the study's games vary as much as the pilot's.

Each MDE is given for two sizes:
- **150 games**, about one test set's primary-set games. RQ1's information gain is computed on
  each test set, the held-out cohort's and the in-population one (§5.1), each about 15% of
  the corpus. So this is the size that matters for RQ1's headline.
- **1,000 games**, the corpus's target, for comparison and for metrics computed over the whole
  corpus.

## 2. The proxies

The primary metrics need B2 (T5.3) and B3 (T5.5), which don't exist before launch. Each is
stood in for by a quantity computed from the same games. Only its spread from game to game is
used: its level means nothing for the real metric.

| Question | Primary metric | Proxy | Why it is a fair stand-in |
|---|---|---|---|
| RQ1 | information gain, B2 − B3 log loss, bits per card | Layer 1's log loss: every seat's belief after every event (T1.1 §1), each card it doesn't hold whose place isn't public, with the possible holders weighted equally (the floor model) | the same cards, decision points and pooling as the real metric. The real metric is a paired difference on those cards, which should vary less than one model's loss does, so this MDE is on the cautious side |
| RQ2 | mean leakage, bits per action | a hand-count policy (asks for a set in proportion to how many of its cards the asker holds), comparing the asker's true counts with the counts the public view expects (Layer 1's public deduction, possible holders weighted equally). People's asks only | the robustness model of §3.1 in its simplest form, on the same actions. Calls and choices are left out |
| RQ3 | cross-play gap, a difference of win rates | the pilot's share of finished games won by team 0 | the gap is a difference between two win rates. Its MDE is for two arms of `n` finished games each, at the pilot's win rate. Common seeds (§5.2) would only make it smaller |

`python -m fish_server.mde` computes all three on the pilot site, from the corpus records of
games started on or after `--since`, and prints the table in §3. It names no game or player.

## 3. From the pilot

From `python -m fish_server.mde --since 2026-12-01` in `fish-staging`'s Shell, on
7 December 2026, before the study opened ([runbooks/pilot.md](runbooks/pilot.md) §4 step 4).

Pilot games used: 17 corpus games, all finished, started from 1 December 2026 (Eastern).

| Primary metric | Proxy | Pilot value (SE) | MDE at 150 games | MDE at 1,000 games |
|---|---|---|---|---|
| RQ1 information gain | Layer 1 log loss | 1.4766 (0.0148) | 0.0140 bits/card | 0.0054 bits/card |
| RQ2 mean leakage | hand-count policy, asks | 0.2036 (0.0066) | 0.0062 bits/ask | 0.0024 bits/ask |
| RQ3 cross-play gap | win rate, team 0 | 0.529 (17 finished) | 0.161 | 0.063 |

Two-sided 5%, 80% power (z sum 2.802); game-level bootstrap, 10,000 resamples, seed 20261208.
RQ3: two arms of that many finished games each.

## 4. When B2 and B3 exist

T6.4 and T6.5 recompute each MDE with the real metric on the training split's games and add
them here as a new section, with the date. The figures in §3 stay as they were recorded before
launch. Since D141 and D142 the confirmatory tests are one-sided for H1a and H2a and two-sided
for H2c, with Holm across the three, and the held-out cohort's primary interval is the two-way
one. So the new section gives, for each, from the cohort's two-way standard error at the
realized number of eligible games: the MDE under its own test (2.49 standard errors one-sided,
2.80 two-sided, at 80% power), the MDE at Holm's strictest threshold, 0.05/3 (2.97 and 3.24),
and, from SS1's extension of the whole procedure, its simulated power for each hypothesis and
for supporting all three. These are normal approximations; the simulation is the authority.
The cohort's equivalence margin below does not follow them (D142).

Since D190 the cohort's tests need two standard errors that allow for players who affect each other to agree
([confirmatory.md](confirmatory.md) §10). Each has few degrees of freedom, so the multipliers 2.49 and 2.80 are far too
small. In simulation, averaged over 24 designs, an effect had to be 14 (H1a), 25 (H2a) and 26 (H2c) two-way standard errors
to be found 80% of the time. The new section gives the MDEs for that test too.

Since D160, H2a tests the choice gain on asks, not leakage ([leakage.md](leakage.md) §8). Its MDE is
computed here in the same way from the choice gain on the training split's games. Leakage keeps its
own MDE for H2c, and the number n of alternative hands still follows the 0.0062 of §3. One null
simulation with the two fitted models' own log ratios checks the size of H2a's test.

The training split's gains come from cross-fitting, and RQ1's leaves the deal out (D162;
[analysis-config.md](analysis-config.md) §5 and §6).

The game-level bootstrap treats games as independent, but the same people play many games.
SS1's simulation ([ss1.md](ss1.md), D135, D136) found that once players have lasting traits,
it understates the standard error of any claim about new players from games whose players
recur, the 1,000-game size included; claims about the players in the games, like the
in-population test set's, are not affected. So the recomputation gives each MDE twice: from
the game-level bootstrap, as here, and from the two-way standard error on players and games
(`fish_research.ss1.intervals`), with the player share of variance that SS2 measures on the
same games. The cohort's RQ1 MDE at 150 games from the two-way standard error, never below
±0.0140, becomes the cohort's equivalence margin (Research Questions §6, D137), recorded here
with its date before any test set is opened. As a formula (D143): δ_cohort = max(0.0140, 2.80 ×
SE₁₅₀), where SE₁₅₀ is the two-way standard error, projected to a 150-game cohort test set, of
RQ1's information gain computed with the real metric on the training split's games, with the ρ
that SS2 measures there; how SE₁₅₀ is projected, with SS2's moment estimates of the variance
components and the cohort's realized games per player, is D147 (`fish_research.ss2`). The
counts come from the frozen export by `scripts/cohort_counts.py FROZEN --json
docs/cohort-counts.json` (`fish_research.splits.cohort_counts`: the cohort test set's
primary-set games per player, counts only, no unlocking), committed with the margin. The
multiplier stays 2.80 and the reference size 150 games, whatever
the MDEs above or the t fallback give; the in-population set's margin stays ±0.0140.
