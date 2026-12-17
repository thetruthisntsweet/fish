# The SS1 extension: the whole confirmatory procedure, validated before any test set

D142 and D143 require the whole confirmatory procedure (`fish_research.confirmatory`) to be
validated on simulated corpora before any test set is opened, with acceptance criteria fixed
before it runs. This file is that record. §1–§3 were fixed on 16 December 2026, before the
selection batch ran; the results go in §4 and §5.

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
  (0.2) and a cohort with twice the training split's ρ (0.2).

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
about 100 ms: about 25 core-hours a batch, so roughly 2.5 to 3 hours on ten cores.


Not yet run.

## 5. Validation batch

Not yet run.

## 6. Small-sample options under comparison

Selection batch 1 (commit 501eaff; §4 will record it) found both references anti-conservative
when player participation is uneven. Dr. Hany asked for two remedies to be compared on
exploratory seeds before he decides.
Both are options of `fish_research.confirmatory.twoway`; its defaults remain the procedure D143
froze, and nothing else uses the options until a decision adopts one.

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
    caffeinate -i uv run python scripts/ss1x_run.py explore --out ~/FishSS1x

Its results inform Dr. Hany's choice; they select nothing. A change to the procedure is
followed by new selection and validation batches on fresh roots.
