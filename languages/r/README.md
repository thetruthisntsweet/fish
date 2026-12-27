# The confirmatory tests, checked in R

Part of goal LG1. The tests of H1a, H2a and H2c are written in Python in `fish_research.confirmatory`. This works
out the same numbers in R and compares them. Nothing in the project needs R to run.

`one_way.R` takes the variance and degrees of freedom one clustering at a time, by players and then by games, from
[dfadjust](https://CRAN.R-project.org/package=dfadjust), the package of Michal Kolesár, one of the method's
authors.

`two_way.R` works out the whole two-way test, up to the degrees of freedom. No package does that, so it is a second
program, written from [docs/confirmatory.md](../../docs/confirmatory.md) and not from the Python. It builds every
matrix in full and takes the traces as they are defined, where the Python uses sums over clusters. It needs base R
only.

`decisions.R` goes on from there to the p-values, bounds and intervals, Holm's correction, the verdicts and RQ1's
equivalence, with R's own `pt`, `qt` and `p.adjust`. It is given the bootstraps' intervals, since another program
would draw other games.

What came of it is in [docs/r-check.md](../../docs/r-check.md). `scripts/r_beside.py` runs the last two programs beside
the real analysis.

## Run it

R 4.3 or later. In R, once: `install.packages("dfadjust")`. Then, from the top of the repository:

```
uv run python scripts/r_cases.py --out /tmp/r-check
Rscript languages/r/one_way.R /tmp/r-check
uv run python scripts/r_compare.py /tmp/r-check

uv run python scripts/r_two_way.py write /tmp/r-check
Rscript languages/r/two_way.R /tmp/r-check
uv run python scripts/r_two_way.py compare /tmp/r-check

uv run python scripts/r_decisions.py write /tmp/r-check
Rscript languages/r/decisions.R /tmp/r-check
uv run python scripts/r_decisions.py compare /tmp/r-check
```

The first three take under a minute. The fifth takes about 17 minutes, nearly all of it on 200 of SS1's simulated
cohorts; `--ss1 2` on the fourth makes it seconds. The last three take under a minute, and need the three before
them. The last command of each group prints the largest difference in each column, and fails if one is over the
limit fixed in LG1's plan.

**The answers kept for the tests.** `test_r_check.py` holds the Python to R's answers for twelve small tables,
without needing R. They were made with dfadjust 1.1.0.9000 (commit a8e6e96) and R 4.3.3, by the same commands with
`--small --cases 24` on the first, and copied to `packages/fish-research/tests/vectors` as `r_cases.csv` and
`r_one_way.csv`. `r_two_way_cases.csv` and `r_two_way.csv` there are from `write --small` and `two_way.R`,
and `r_families.csv` and `r_decisions.csv` from `r_decisions.py write --random 40` and `decisions.R` on the same
folder.

## A fault in the package

dfadjust stops with "incorrect number of dimensions" when a regression has one regressor, as ours has. One
expression turns a one-column matrix into a vector. `one_way.R` mends it in a copy. For every table it also runs
the package as published, with a second regressor that touches one added row and changes nothing else, and checks
that the standard error and the degrees of freedom without correlation come out the same.
