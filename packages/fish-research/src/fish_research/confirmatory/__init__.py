"""The confirmatory analysis (Research Questions §5.4, §6; D141 to D143, D160, D190, D191).

- ``observations``: one metric's observations in one test set, with their player and game
  clusters.
- ``twoway``: the two-way test: the ratio of totals, the two-way variance and its tests, bounds and
  intervals, with the degenerate-case rules. Since D190 it is reported beside.
- ``shared``: standard errors that allow for players who affect the scores of the others at their
  table.
- ``agreed``: the cohort's tests since D190: two of those standard errors have to agree.
- ``evenings``: how much of a score's variance the evening has in the training games, and the
  condition on it without which nothing is confirmed (D191).
- ``influence``: an attempt to measure how much players affect each other. Not used (D189).
- ``bootstrap``: the game-level bootstrap beside it, primary for the in-population set.
- ``family``: H1a, H2a and H2c with Holm's correction, a verdict each, and bootstrap
  disagreements reported as concerns.
- ``equivalence``: RQ1's equivalence rule with D143's margin formula.
- ``procedure``: the whole procedure in one call, and SS1's test sets as observations.
"""
