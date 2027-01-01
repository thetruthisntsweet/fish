"""The confirmatory analysis (Research Questions §5.4, §6; D141 to D143, D160, D186).

- ``observations``: one metric's observations in one test set, with their player and game
  clusters.
- ``twoway``: the two-way test, which stands in when the model gives no variance: the ratio of
  totals, the two-way variance and its tests, bounds and intervals, with the degenerate-case rules.
- ``shared``: the standard error that the cohort's tests rest on since D186, which allows for
  players who affect the scores of the others at their table.
- ``bootstrap``: the game-level bootstrap beside it, primary for the in-population set.
- ``family``: H1a, H2a and H2c with Holm's correction, a verdict each, and bootstrap
  disagreements reported as concerns.
- ``equivalence``: RQ1's equivalence rule with D143's margin formula.
- ``procedure``: the whole procedure in one call, and SS1's test sets as observations.
"""
