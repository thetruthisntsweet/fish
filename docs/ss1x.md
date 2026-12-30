# The SS1 extension: the whole confirmatory procedure, validated before any test set

D142 and D143 require the whole confirmatory procedure (`fish_research.confirmatory`) to be
validated on simulated corpora before any test set is opened, with acceptance criteria fixed
before it runs. This file is that record. §1–§3 were fixed on 16 December 2026, before the
selection batch ran. The results are in §4 to §8, and the procedure they settled on in §9.

## 1. What runs

Each replication generates a corpus from SS1's generator ([ss1.md](ss1.md) §8) and runs
`fish_research.confirmatory.procedure.analyse` on its cohort test set: H1a on RQ1's gain, H2a on
RQ2's leakage, H2c on the per-action differences between human and B2 leakage; the two-way
tests, Holm, and in the equivalence settings the game-level bootstrap (B = 10,000) and RQ1's
equivalence rule with the margin estimated in that replication from its training split
(`fish_research.ss2`, D147). No criterion uses the bootstrap except equivalence, so it runs only
there. Each replication is judged under both references, normal and t with G − 1 degrees of
freedom. 4,000 replications a setting; the stress settings may run fewer if the benchmark
justifies it (D143).

## 2. The grid (`fish_research.ss1x.grid`)

- **Cells**: participation shapes 0.5, 1.0 and 1.5 crossed with ρ 0, 0.02, 0.05, 0.1 and 0.2.
- **Expected settings, 195**: in each cell the complete null and the 6 partial nulls, the false
  nulls at 1× and 3× their MDE.
- **All-alternative, 15**: every hypothesis false at 1× its MDE, for power.
- **Equivalence, 135**: RQ1's cohort gain at θ = 0, ±0.5, ±0.9, ±1 and ±1.25 × δ*, with H2a and
  H2c true nulls.
- **Stress, 8, reported only**: at ρ 0.1 and shape 1.0, the complete null and the
  all-alternative, for participation shape 2.5, informative participation (κ 0.3), carryover
  (0.2) and a cohort with twice the training split's ρ (0.2). *(The informative pair's true
  effects are not the ones given here: §10.)*

**Effects.** H1a's is the cohort's gain per card-decision, H2a's the cohort's leakage per
action, H2c's the cohort's leakage less B2's. Each cell's MDEs (2.49 × the mean two-way standard
error for H1a and H2a, 2.80 × for H2c) and its population margin δ* = max(0.0140, 2.80 × the
SD of the cohort's RQ1 ratio) come from 500 complete-null corpora per cell from the calibration
root ([ss1x-calibration.json](ss1x-calibration.json), written 16 December 2026 by
`scripts/ss1x_calibrate.py`). At ρ 0 the cohort's RQ1 MDE is 0.0141, beside the pilot's 0.0140
(mde.md §3).

**Seeds.** Each batch's root is the first 8 bytes, big-endian, of SHA-256 of
`fish-ss1x-calibration`, `fish-ss1x-selection` or `fish-ss1x-validation`: derived, not chosen.

## 3. The acceptance criteria (`fish_research.ss1x.criteria`)

Over a setting's R replications, with the allowance 0.05 + 2·√(0.05·0.95/R) (0.0569 at
R = 4,000):

1. **Type I error**: for each true null, the share with unadjusted p ≤ 0.05 is within the
   allowance;
2. **Family-wise error**: the share in which Holm supports any true null is within it;
3. **Coverage**: for each hypothesis, the 95% two-way interval covers the truth in at least 93%;
4. **False equivalence** (equivalence settings): the share declaring equivalence when
   |θ| ≥ δ̂ is within the allowance.

Every expected and equivalence setting must meet every criterion that applies; the
all-alternative and stress settings are reported. An untestable replication counts as not
rejecting and not covering.

**The reference rule.** On the selection batch the normal reference is adopted if it meets every
criterion, otherwise t with G − 1 degrees of freedom if it does, otherwise the rule returns to
Dr. Hany (D142). On the validation batch, with fresh seeds, the adopted reference must meet every
criterion again, or the rule returns to Dr. Hany.

## 3a. Running a batch (`fish_research.ss1x.run`, `scripts/ss1x_run.py`)

Replication k of a setting is corpus k from the batch's root, so corpora are paired across
settings. Each replication records, under both references, every hypothesis's p-value,
testability, Holm support and whether its 95% interval covers the cohort's truth; in an
equivalence setting it also records the projected margin and whether RQ1's cohort equivalence
was declared. The game bootstrap's seed comes from the batch root, the setting and k.

Replications run in chunks of 200 across every core, and each chunk is written as one `.npz`
file once it is complete, so a run can be stopped and started again without losing work.
`--report` judges what is on disk and prints the outcome of the reference rule, power in the
all-alternative settings and the stress measures.

`scripts/ss1x_benchmark.py` times a replication and projects one batch. In the workspace an
expected replication took about 40 ms and an equivalence replication (with the bootstrap)
about 100 ms: about 25 core-hours a batch, so roughly 2.5 to 3 hours on ten cores. On the
M5 (ten cores) the selection batch's benchmark measured 20.5 core-hours, about 2.1 hours.

Keep the Mac awake for the whole run with `caffeinate -dims` (display, idle, disk and system
sleep; `-s` holds only on mains power), with the lid open.

## 4. Selection batch

**Selection batch 1** (commit 501eaff; 4,000 replications in each of 353 settings, run on
the M5). Every chunk was present and the results were judged again from the raw files.

**Outcome: returns to Dr. Hany.** Neither reference passes. Normal fails 601 criteria in 263
settings (all 15 cells); t fails 284 in 176 settings (10 cells). The failures are Type I and
family-wise error above 0.0569 and coverage below 0.93. They grow with the participation
shape and with rho and are worst for H2c. No setting fails false equivalence.

Corpora are paired across a cell's settings, and H2c's null draws are identical across them,
so t's 160 H2c failures are about ten independent outcomes, one per cell. With t, H2c already
fails at rho = 0 once the shape is 1.0 or more (0.0575 at 1.0 and 0.0608 at 1.5), and reaches
0.0720 at 1.5 / 0.2. Each cell's worst values are in `docs/ss1x-selection-1-worst.json`.

The cause is variance underestimation, not bias. Under the null, z = estimate / SE is centred
(|mean| ≤ 0.07) with SD 1.05 to 1.16. H2c's variance comes almost entirely from about 44
player clusters of very unequal size: about 16 effective clusters at shape 1.5. This is the
known few-clusters behaviour of cluster-robust variance (MacKinnon and Webb, 2017; Carter,
Schnepel and Steigerwald, 2017). H1a and H2a are protected at low rho by about 150 balanced
game clusters. An independent review found no defect: stored replications regenerate exactly,
and the criteria, truths and clustering are right.

That review also simulated 300 corpora from the validation root, so the next selection and
validation batches use new roots (`selection-2`, `validation-2`).

## 5. Validation batch

Never run: selection batch 1 failed (§4), so there was nothing to validate. The validation batches
that followed are in §7 and §8, and the outcome is in §9.

## 6. Small-sample options under comparison

Selection batch 1 (§4) found both references anti-conservative when player participation is
uneven. Dr. Hany asked for two remedies to be compared on exploratory seeds before he decided.
Both are options of `fish_research.confirmatory.twoway`. Dr. Hany adopted option 1 (D148): the
confirmatory procedure runs it, while `twoway`'s defaults stay D142's so earlier results
reproduce.

- **Option 1:** `variance="CR2", dof="bell-mccaffrey"`. CR2 scales each cluster's squared
  residual total by W_g / v_g, where v_g is that total's variance under a working model of
  independent errors with variance proportional to |d| (RQ1's shares can be negative). With
  every d ≥ 0 this is the familiar 1 / (1 - h_g). The t reference then takes Satterthwaite
  degrees of freedom for the signed sum of the three parts under the same working model.
- **Option 2:** `dof="effective"`, with the CR1 variance unchanged. The t reference takes
  G* - 1 degrees of freedom, where G* is the smaller of the effective numbers of players and
  games, (Σ W_g)² / Σ W_g², and W_g is a cluster's Σ |d|.

Both closed forms are checked against dense-matrix computations in
`tests/test_confirmatory_small_sample.py`.

The exploratory batch (`explore`, its own root) runs the whole grid at 4,000 replications
and records four variants from the same corpora and bootstraps: the D142 pair (normal and t,
CR1, G - 1 degrees of freedom) as the baseline, option 1 and option 2. Each is judged by the
criteria of §3. The report gives each criterion's worst value per cell of the grid. Corpora are
paired across a cell's settings, so the cell is the unit to read, not a count of failing
settings. The selection and validation batches keep running the D142 pair only, so their
results are unchanged.

    uv run python scripts/ss1x_benchmark.py explore
    caffeinate -dims uv run python scripts/ss1x_run.py explore --out ~/FishSS1x

Its results inform Dr. Hany's choice; they select nothing. A change to the procedure is
followed by new selection and validation batches on fresh roots.

### 6.1 Results

**Exploratory batch** (commit aa2f654; 4,000 replications in each of 353 settings, run on
the M5; every chunk present, judged again from the raw files). Each cell's worst values are in
`docs/ss1x-explore-worst.json`.

| | normal | t | option 1 | option 2 |
|---|---|---|---|---|
| Cells failing (of 15) | 15 | 12 | 6 | 10 |
| Worst H2c Type I error | 0.0973 | 0.0885 | 0.0640 | 0.0703 |
| Worst family-wise error | 0.0973 | 0.0885 | 0.0640 | 0.0703 |
| Lowest coverage | 0.9028 | 0.9115 | 0.9360 | 0.9297 |
| Worst false equivalence | 0.0395 | 0.0372 | 0.0367 | 0.0362 |
| Power, all three supported (mean) | 0.547 | 0.522 | 0.488 | 0.498 |
| Power at 1.5 / 0.2 | 0.539 | 0.516 | 0.460 | 0.477 |

- **Option 1** fails in six cells. H2c's Type I error is 0.060 to 0.064 at shape 1.5 with
  rho ≥ 0.02. H1a's is 0.0580 at 1.0 / 0.2 and 0.0605 at 1.5 / 0.2. Family-wise error is
  0.0585 at 0.5 / 0.1 and 0.0580 at 1.0 / 0.2. Every coverage criterion and every
  false-equivalence criterion passes. At rho = 0 it is slightly conservative (0.045 to 0.048).
- **Option 2** fails in ten cells. It is worse than option 1 on every judged error criterion:
  H2a reaches 0.0620 and H1a 0.0592 at 1.5 / 0.2, and H2c's coverage falls to 0.9297 there.
  Its power is about one point higher.
- **Stress settings** (reported, not judged): at shape 2.5, family-wise error is 0.092 with t,
  0.053 with option 1 and 0.057 with option 2. With informative participation 0.3, no variant
  controls it (0.22 to 0.25): that setting breaks the design, not the variance. *(Wrong: its
  "null" had true effects above 0. §10 corrects this figure here and in §7.1, §8.1 and §8.2.)*
- **This root ran high.** Corpora are paired across every cell, so rejections are correlated
  between cells (about 0.7), and a root's luck is shared by the whole grid. This root rejects
  more often than the selection root in 38 of 45 complete-null comparisons (baseline t for H2c
  at 1.5 / 0.2: 0.0885 here, 0.0720 there; z about 2.7). Nothing is fixed per root in the
  judged settings, so this is one unlucky draw, not many independent signals.
- **A second root.** An independent review ran the options on the selection root's complete
  nulls at shape 1.5 (4,000 replications each). Option 1's H2c and family-wise failures did
  not recur: at 1.5 / 0.05, H2c 0.0498 and family-wise 0.0418; at 1.5 / 0.2, H2c 0.0518
  and family-wise 0.0445. H1a at 1.5 / 0.2 was 0.0580 on that root too, which looks like a
  real, slight excess. Option 2's H2c stayed at 0.056 to 0.060 at shape 1.5.
- **Chance failures.** The limit is about two standard errors above 0.05, and the table takes
  the worst of several correlated criteria over 15 cells. Even a test whose true rate is
  exactly 0.05 would be expected to fail in one to three cells.

## 7. D148's pooled batches

Dr. Hany adopted option 1 (D148). Selection batch 2 and then validation batch 2 confirm it.
Each pools two fresh roots (`selection-2/1` and `selection-2/2`, `validation-2/1` and
`validation-2/2`), 4,000 replications from each, so 8,000 per setting in every setting, stress
included. They run option 1 alone (`fish_research.ss1x.run.D148`).

**The limit.** Every error check (each true null's Type I error, each setting's family-wise
error and each false-equivalence rate) is judged against one limit, derived before either batch
runs so that an exactly valid test passes every check together with probability 0.95
(`fish_research.ss1x.limit`, `docs/ss1x-limit.json`). The derivation:

1. It takes the exploratory batch's option-1 p-values (§6) and replaces them by their ranks
   within each check. Each check then rejects exactly 5% of replications while keeping its
   dependence on the others; option 1's own rates are removed.
2. It draws 2,000 bootstrap batches of 8,000 replications and takes the 95th percentile of the
   largest standardised excess over the 930 checks (268 distinct, since paired corpora repeat
   them).

The result is z* = 3.08, so **L = 0.0575** (460 of 8,000). Bonferroni over the same 930 checks
would give 0.0594. Other bootstrap seeds move L by one step of 1/8,000 at most (0.05738).
Coverage keeps its fixed 0.93.

**The rule.** Option 1 is confirmed if it fails no criterion in selection batch 2 and then in
validation batch 2. Otherwise the question returns to Dr. Hany. Run validation batch 2 only after
selection batch 2 passes.

    uv run python scripts/ss1x_benchmark.py selection-2
    caffeinate -dims uv run python scripts/ss1x_run.py selection-2 --out ~/FishSS1x

One pooled batch is about twice the exploratory batch: about 4 hours on the M5.

### 7.1 Selection batch 2

**Selection batch 2** (commit 9a9333a; 8,000 replications in each of 353 settings from roots
`selection-2/1` and `selection-2/2`, run on the M5; every chunk present, judged again from
the raw files). Each cell's worst values are in `docs/ss1x-selection-2-worst.json`.

**Outcome: returns to Dr. Hany.** Option 1 fails 29 criteria in 25 settings, all in three
cells at participation shape 1.5. Every other cell passes every criterion. Every coverage is at
least 0.937 and every false-equivalence rate at most 0.035.

| Cell (shape / rho) | Failing criterion | Worst value | Limit |
|---|---|---|---|
| 1.5 / 0.05 | Type I error of H2c; family-wise error | 0.0581 | 0.0575 |
| 1.5 / 0.1 | family-wise error | 0.0587 | 0.0575 |
| 1.5 / 0.2 | Type I error of H1a | 0.0595 | 0.0575 |
| 1.5 / 0.2 | family-wise error | 0.0635 | 0.0575 |

- **H1a at 1.5 / 0.2 is a real, small excess.** Its rate is 0.058 and 0.061 on this batch's two
  roots, 0.0605 on the exploratory root and 0.058 on the selection root. The roots agree
  (homogeneity p = 0.91), and pooled over all four the rate is 950 / 16,000 = 0.0594
  (95% CI 0.056 to 0.063).
- **The family-wise failures at 1.5 / 0.2 follow from it.** Where one hypothesis is false at
  3x its MDE, Holm rejects it first and tests the two true nulls at 0.025. The family-wise error
  is then the chance that either rejects at 0.025: H1a rejects at 0.0330 there (1.32x nominal)
  and H2c at 0.0311, so 0.0635. With an exact H1a it would be about 0.055.
- **H2c at 1.5 / 0.05 is marginal.** Its rate is 465 of 8,000 against a limit of 460. Across
  four roots it is 0.0575, 0.0587, 0.0640 and 0.0498 (pooled 0.0575, 95% CI 0.054 to 0.061),
  so a small excess is more likely than none.
- **1.0 / 0.2 is borderline.** Nine of its checks (H1a's Type I error and one family-wise error)
  sit exactly on the limit, 460 of 8,000, and pass because the rule is "rate > L". Other
  bootstrap seeds would have set L one step lower.
- **Verification.** An independent review recomputed every figure from the raw files,
  regenerated four stored replications exactly (both roots, including an equivalence setting),
  confirmed the roots are fresh and distinct, and found the limit's derivation sound.

Power for all three hypotheses together ranges from 0.43 to 0.52 across the cells. In the
stress settings, family-wise error is 0.054 at shape 2.5 and 0.058 with carryover. With
informative participation it is 0.22, as for every variant (§6.1).

### 7.2 Validation batch 2

Dr. Hany accepted option 1 with its excess disclosed (D149). Validation batch 2 uses the same
limit, 0.0575, and names the five shape-1.5 cells in advance as known to be marginal: their
criteria are measured and reported but not judged. Option 1 is confirmed if it fails no
criterion in the other ten cells; otherwise the question returns to Dr. Hany. H1a's Type I
error of about 0.059 at shape 1.5, rho 0.2 is reported as a limitation of the procedure under
highly uneven participation.

    caffeinate -dims uv run python scripts/ss1x_run.py validation-2 --out ~/FishSS1x

### 7.3 Validation batch 2

**Validation batch 2** (commit bf70e0a; 8,000 replications in each of 353 settings from roots
`validation-2/1` and `validation-2/2`, run on the M5; every chunk present, judged again from
the raw files). Each cell's worst values are in `docs/ss1x-validation-2-worst.json`.

**Outcome: returns to Dr. Hany.** Outside the five reported-only cells, option 1 fails H2c's
Type I error (and the family-wise error it drives) in the three shape-1.0 cells with rho of at
least 0.05: 0.0590, 0.0607 and 0.0612 against 0.0575. H2c's draws are identical across a cell's
settings, so these are three outcomes, not 51. In the reported-only shape-1.5 cells H2c reaches
0.0661 and H1a 0.0584. Every coverage is at least 0.934, every false-equivalence rate at most
0.032, and power for all three hypotheses together is 0.42 to 0.52.

**Pooled over every option-1 root.** Five independent roots (explore, selection-2/1 and /2,
validation-2/1 and /2) give 20,000 complete-null replications per cell:

| Shape | rho = 0 | rho > 0, H2c | rho = 0.2, H1a |
|---|---|---|---|
| 0.5 | 0.051 | 0.053 | 0.051 |
| 1.0 | 0.050 | 0.055 to 0.057 | 0.057 |
| 1.5 | 0.050 | 0.058 to 0.061 | 0.059 |

Option 1 is exact when players' observations are independent (rho = 0) at every shape, and its
excess grows with the within-player correlation. Its Bell-McCaffrey degrees of freedom come from
a working model of independent errors, so they do not change with rho: an independent review
found a median of about 20 at both rho 0 and 0.1 at shape 1.0. With the true correlation in the
working model they fall to about 11 and H2c's rate to 0.042, an over-correction. Roughly 20 to
30% fewer degrees of freedom would remove the excess. Selection batch 2 passed shape 1.0 partly
by luck: at the pooled rates, one 8,000-replication check exceeds 0.0575 with probability 0.12
to 0.38, and a root tends to pass or fail a shape's cells together. The independent review
recomputed every figure from the raw files and regenerated four stored replications exactly.

## 8. Option 3 (D150)

Option 1's excess grows with the within-player correlation, because its Bell-McCaffrey degrees
of freedom assume independent errors (§7.3). Option 3 keeps CR2 and takes Imbens and Kolesár's
degrees of freedom instead, whose working model has correlation within players and within
games, each estimated from the test's own residuals (`dof="imbens-kolesar"`). The closed form
is checked against dense-matrix computations in `tests/test_confirmatory_small_sample.py`.
On 800 spent-seed replications it moved H2c's rate from 0.0525 to 0.044 at 1.0 / 0.1 and from
0.056 to 0.036 at 1.5 / 0.2, and kept rho = 0 at about 0.05: it removes the excess and, at
high rho, over-corrects, which costs power. A test takes about 6 ms, against 1 ms for option 1.

It is tested once (D150): an exploratory batch comparing options 1 and 3, a limit recalibrated
from option 3's p-values, then selection batch 3 and validation batch 3, pooling two fresh roots
each and judging every cell. Whatever they show, the procedure changes no further: option 3 if
it passes both, otherwise whichever option has the lower pooled excess, disclosed.

**The exploratory batch** (`explore-2`, its own root) runs the whole grid at 4,000
replications with options 1 and 3 from the same corpora. Its report compares them per cell. Its
option-3 p-values then give option 3's limit, by D148's method (`scripts/ss1x_limit.py
--batch explore-2 --variant "option 3" --file ss1x-limit-3.json`), committed as
`docs/ss1x-limit-3.json` before selection batch 3 runs. Selection batch 3 and validation batch 3
(`selection-3`, `validation-3`) pool two fresh roots each, run option 3 alone and judge every
cell against that limit.

    uv run python scripts/ss1x_benchmark.py explore-2
    caffeinate -dims uv run python scripts/ss1x_run.py explore-2 --out ~/FishSS1x

### 8.1 Second exploratory batch

**Exploratory batch 2** (commit babc521; 4,000 replications in each of 353 settings, options
1 and 3 from the same corpora, run on the M5; every chunk present, judged again from the raw
files). Each cell's worst values are in `docs/ss1x-explore-2-worst.json`.

| | option 1 | option 3 |
|---|---|---|
| Settings failing (against 0.0569) | 48 | 32 |
| Cells failing (of 15) | 3 | 2 |
| Worst H1a Type I error | 0.0593 (1.5 / 0.2) | 0.0533 |
| Worst H2c Type I error | 0.0578 (1.5 / 0.2) | 0.0550 |
| Worst H2a Type I error | 0.0553 | 0.0588 (1.5 / 0) |
| Lowest coverage | 0.940 | 0.9415 |
| Power, all three supported (mean; lowest cell) | 0.494; 0.446 | 0.479; 0.379 |

- **Option 3 removes option 1's excess** for H1a and H2c at high rho, where option 1 failed
  again on this root (1.0 / 0.2, 1.5 / 0.1 and 1.5 / 0.2).
- **It is a little liberal for H2a without player correlation.** Leakage has a strong game
  component, and option 3 estimates a within-game correlation of about 0.2 even at rho = 0. In
  its working model that raises H2a's degrees of freedom (median 46 against option 1's 14 at
  1.5 / 0). H2a's rate rises with it: 0.0570 at 0.5 / 0 and 0.0588 at 1.5 / 0 here, its two failing cells, though
  only 0.045 on 1,500 spent-seed replications at 1.5 / 0. This root also ran high for H2a under
  option 1.
- **Its power cost is about 1.5 points on average**, more where rho is high (lowest cell 0.379
  against 0.446).
- **In the stress settings** option 3's family-wise error is 0.040 at shape 2.5, 0.053 with
  carryover and 0.037 with doubled rho; with informative participation it is 0.21, as for every
  variant.

Option 3 is tested as specified (D150), so this changes nothing before the pooled batches.

**Option 3's limit** (`docs/ss1x-limit-3.json`), by D148's method from this batch's option-3
p-values: z* = 2.98 over 930 checks (265 distinct), so **L = 0.05725** (458 of 8,000), against
0.0594 for Bonferroni. Other bootstrap seeds give 0.05725 to 0.0575.

    git rev-parse HEAD > ~/FishSS1x/selection-3-commit.txt
    caffeinate -dims uv run python scripts/ss1x_run.py selection-3 --out ~/FishSS1x

### 8.2 Selection batch 3

**Selection batch 3** (commit 98bf3c3; 8,000 replications in each of 353 settings from roots
`selection-3/1` and `selection-3/2`, option 3 alone, run on the M5; every chunk present,
judged again from the raw files). Each cell's worst values are in
`docs/ss1x-selection-3-worst.json`.

**Outcome: option 3 passes.** It fails no criterion in any of the 15 cells against its limit
of 0.05725. Its worst Type I errors are 0.0534 for H1a (0.5 / 0.2), 0.0521 for H2a (1.5 / 0)
and 0.0514 for H2c (0.5 / 0), and its worst family-wise error 0.0534. Every coverage is at
least 0.944 and every false-equivalence rate at most 0.035. Power for all three hypotheses
together averages 0.463 over the all-alternative settings (0.367 to 0.523). In the stress
settings its family-wise error is 0.041 at shape 2.5, 0.048 with carryover and 0.035 with
doubled rho; with informative participation it is 0.196.

Validation batch 3 follows on fresh roots under the same limit (D150).

    git rev-parse HEAD > ~/FishSS1x/validation-3-commit.txt
    caffeinate -dims uv run python scripts/ss1x_run.py validation-3 --out ~/FishSS1x

### 8.3 Validation batch 3

**Validation batch 3** (commit 889be83; 8,000 replications in each of 353 settings from roots
`validation-3/1` and `validation-3/2`, option 3 alone, run on the M5; every chunk present,
judged again from the raw files). Each cell's worst values are in
`docs/ss1x-validation-3-worst.json`.

**Outcome: returns under D150's rule.** Option 3 fails in one cell: H1a's Type I error at
shape 1.5, rho 0.02 is 0.05775 (462 of 8,000) against 0.05725 (458), in eight settings, and one
family-wise error with it. Every other criterion passes: the other Type I errors are at most
0.052, every coverage is at least 0.9445 and every false-equivalence rate at most 0.038. Power
for all three hypotheses together averages 0.460 (0.366 to 0.517).

## 9. Outcome of the SS1 extension

D150's stopping rule decides between options 1 and 3 by pooled excess, the largest
complete-null Type I error over 0.05 across every cell and hypothesis, pooling all of an
option's independent roots (`docs/ss1x-pooled-excess.json`):

| | Roots | Replications per cell | Worst pooled rate | Pooled excess |
|---|---|---|---|---|
| Option 1 | 6 | 24,000 | H2c at 1.5 / 0.2: 0.0600 (95% CI 0.057 to 0.063) | 0.0100 |
| Option 3 | 5 | 20,000 | H2a at 1.5 / 0: 0.0534 (95% CI 0.050 to 0.057) | 0.0034 |

**The procedure is option 3** (D151): CR2 with the t reference on Imbens-Kolesár degrees of
freedom whose working model has within-player and within-game correlation estimated from each
test's residuals (`fish_research.confirmatory.procedure`). Its remaining excess is disclosed as
a limitation: across five independent roots, no cell's complete-null Type I error exceeds
0.0534. H1a at 1.5 / 0.02, the cell validation batch 3 failed, pools to 0.0533 (95% CI 0.050
to 0.057). Option 3 costs about 1.5 points of power for all three hypotheses together against
option 1, more where rho is high. Coverage of every hypothesis held at 0.93 or more in every
batch, and false equivalence stayed under 0.04.

An independent review recomputed every figure from the raw files and regenerated stored
replications exactly. The choice holds under every other reading of the rule it tried (option 1
on five roots or on exploratory batch 2 alone, option 3 on its pooled batches alone, every
setting's true nulls rather than complete nulls only): option 1's excess is 0.0092 to 0.0106
and option 3's 0.0034 to 0.0038. Averaged over the complete-null cells, option 3 rejects 0.0492
of the time and option 1 0.0515. The roots agree on H1a at 1.5 / 0.02 (p about 0.2), and the
largest of 45 rates at 20,000 replications would reach about 0.0534 by chance alone, so option
3's residual excess is small and may be zero.

The SS1 extension is closed. The procedure changes no further (D150).

## 10. Two mistakes, found by a review after the extension closed (D182)

A review of the statistics on 29 December 2026 found both. Neither changes the procedure of §9, its limit or
its pooled excess, which come from the complete nulls of the fifteen cells.

**1. The informative "complete null" was not one.** In that setting a player's trait goes with how often they
play (κ 0.3). The statistic weighs people by how much they play, so their traits do not average 0 in it. The
true effects were 0.0077 bits per card for H1a and 0.0041 bits per action for H2a and H2c. Those are about two
fifths of the effects the test finds with 80% power. A test that finds a real effect is not in error.

Run again on the simulated groups of selection batch 3 (8,000 replications, option 3):

| | As recorded | Centred, so that every true effect is 0 |
|---|---|---|
| True effects: H1a, H2a, H2c | 0.0077, 0.0041, 0.0041 | 0, 0, 0 |
| Rejected: H1a, H2a, H2c | 0.220, 0.233, 0.149 | 0.046, 0.040, 0.051 |
| Any of the three supported | 0.196 | **0.038** |
| Coverage of the 95% intervals | 0.944, 0.949, 0.950 | 0.945, 0.949, 0.950 |

- **The test holds under this much informative participation.** What §6.1, §7.1, §8.1 and §8.2 give as its
  family-wise error there (0.196 to 0.25) is mostly power.
- **Coverage had said so.** It was always counted against the true effects, and it was 94% to 95%.
- **Another matter stays as it was:** who plays most moves the estimate itself. The statistic describes games as
  they were played, and not an average person (docs/selection.md). Stronger links between trait and play
  still make the interval cover too little ([ss1.md](ss1.md) §3).
- With every effect at 1× its MDE, all three hypotheses are supported in 0.446 of 4,000 replications.

The grid keeps the two settings, so that the batches reproduce, and marks them as not centred.
`centred_informative` holds the right ones. A test now works out every setting's true effects and compares them
with the ones it claims, which is the check this mistake got past.

**2. Negative effects were left out of the one-sided nulls.** H1a and H2a claim an effect above 0, so an effect
below 0 is null too. 60 of the 353 settings have one, all of H1a and all in the equivalence part, and their
family-wise error counted H2a and H2c alone. `true_nulls` now counts H1a there. The limits were derived before
the batches ran, over the 930 checks of the first list, and keep it (`zero_effects`).

The stored results of every batch were judged again from the raw files, all 60 settings under every variant that ran:

| Batch, option 3 | H1a rejected, at most | Worst family-wise error in the 60, before and after | Newly over the limit |
|---|---|---|---|
| exploratory batch 2 | 0.0020 | 0.0345, 0.0345 | 0 |
| selection batch 3 | 0.0021 | 0.0328, 0.0329 | 0 |
| validation batch 3 | 0.0024 | 0.0325, 0.0326 | 0 |

The other batches and variants move as little: by at most 0.00025, with nothing newly over a limit. A test for a gain
hardly ever finds one when the true effect is a loss. So each batch's outcome stands. For options 1, 2 and 3 the
worst values per cell in the JSON files stand too: every cell's worst is above anything in these 60 settings.
