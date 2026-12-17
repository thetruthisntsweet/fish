"""The confirmatory analysis (Research Questions §5.4, §6; D141 to D143).

- ``observations``: one metric's observations in one test set, with their player and game
  clusters.
- ``twoway``: the cohort's primary procedure: the ratio of totals, the two-way variance and its
  tests, bounds and intervals, with the degenerate-case rules.
- ``bootstrap``: the game-level bootstrap beside it, primary for the in-population set.
- ``family``: H1a, H2a and H2c with Holm's correction, a verdict each, and bootstrap
  disagreements reported as concerns.
- ``family``: H1a, H2a and H2c with Holm's correction, their verdicts and the report.
- ``family``: Holm across H1a, H2a and H2c, and each one's verdict.
- ``equivalence``: RQ1's equivalence rule with D143's margin formula.
- ``procedure``: the whole procedure in one call, and SS1's test sets as observations.
"""
