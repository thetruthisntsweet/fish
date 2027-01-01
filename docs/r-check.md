# The main tests, checked in R (LG1)

H1a, H2a and H2c rest on about 1,000 lines of Python written for this project. This page reports what happened when
the same numbers were worked out again in R. The procedure itself is in [confirmatory.md](confirmatory.md).

**R agrees with the Python everywhere the two were compared.** The largest difference in any number is 7
parts in 10¹³, and all 2,460 verdicts are the same. Writing the procedure out for R found one fault, which D174 mended before any
real data was analysed.

**It covers the two-way test.** Since 31 December 2026 the main tests take their standard error from a model that allows
for players who affect each other (D186, [confirmatory.md](confirmatory.md) §10). The two-way test stands in when that
model gives no variance. The model's part has no R version yet, and needs one before T6.6.

## 1. What was compared

| Part | Against | Cases |
| --- | --- | --- |
| The variance and degrees of freedom, clustered one way | [dfadjust](https://CRAN.R-project.org/package=dfadjust), an R package by Michal Kolesár, one of the method's authors | 200 random tables, by player and by game: 400 answers |
| The whole two-way test | `two_way.R`, a second program written from confirmatory.md | 808 tests: H1a, H2a and H2c in 200 of SS1's cohorts, and 208 small tables |
| P-values, intervals, Holm, verdicts, equivalence | `decisions.R`, also from the page, with R's own `pt`, `qt` and `p.adjust` | 820 families of three tests |

Half of SS1's cohorts come from its hardest cell (participation shape 1.5, ρ 0.2). The small tables reach
the odd corners: denominators below zero, game rows, a variance below zero, correlations at their limits, and tests
that cannot be done.

## 2. The largest differences

The limits were fixed before the first comparison: 10⁻⁸ for the estimate and its variance, 10⁻⁶ for the rest.
Differences are relative. An interval's ends are in units of its half-width.

| Number | One way | Two ways | Limit |
| --- | --- | --- | --- |
| Estimate | 1.2 × 10⁻¹⁴ | 7.2 × 10⁻¹³ | 10⁻⁸ |
| Standard error | 2.5 × 10⁻¹⁵ | 2.8 × 10⁻¹⁵ | 10⁻⁸ |
| Correlations | 3.9 × 10⁻¹⁴ | 1.8 × 10⁻¹⁴ | 10⁻⁶ |
| Degrees of freedom | 1.3 × 10⁻¹⁵ | 1.2 × 10⁻¹⁴ | 10⁻⁶ |
| P-value, before and after Holm | | 7.0 × 10⁻¹⁴ | 10⁻⁶ |
| Ends of the intervals | | 3.8 × 10⁻¹⁴ | 10⁻⁶ |

The reason a test could not be done, and whether RQ1's equivalence was shown, were the same every time too.

## 3. What it found

- **A fault in the Python** (D174). One player with no asks in a game made the whole of H2a "not testable". Such
  rows are now left out ([confirmatory.md](confirmatory.md) §9). R did not find it: writing every special case down did.
- **Gaps in our own tests.** 52 mistakes were planted in the Python. R's answers now catch all of them. Four had got
  past the tests we had: both 0.95 limits on the correlations, the degrees of freedom when a variance below zero is
  replaced, and calling H2a "not interpretable" when it is not testable.
- **A fault in dfadjust.** It stops with an error on a regression with one regressor, which is our case.
  `one_way.R` mends that in a copy, and checks the copy against the package as published.
- **One crash left alone.** Our bootstrap stops with an error on a table with game rows and no player rows. A real test
  set always has players.

## 4. What it does not show

- **The two-way test has no outside referee.** No package does it. `two_way.R` and `decisions.R` were written
  from the page, but by the same assistant that wrote the Python. A reader who knows R could go through them in an
  hour. dfadjust is independent, one way at a time.
- **dfadjust could not follow** where a denominator is negative, where a row has a game and no player, or where a
  correlation is over 0.95. Only the second program covers those.
- **It checks the sums, not the method.** Whether this is the right test was SS1's question ([ss1x.md](ss1x.md)).
- **It checks nothing before the tables**, so a mistake in B3 or in scoring would pass through both.
- **The bootstrap was not redone.** R was given its intervals. "Degrees of freedom not positive" is the one way a test
  can stop that no table reached.

## 5. Beside the real analysis

T6.6 calls `save` in `scripts/r_beside.py` with its three tables and its report. Then one command runs R on them
and compares:

```
uv run python scripts/r_beside.py FOLDER
```

It ends with "R and Python agree", or stops with an error. Under D143 a software fault stops the analysis until its
cause is found, and a disagreement counts as one. R never replaces the registered result. `save` also refuses a player
row with a total over nothing, which should never occur.

It takes seconds, and needs R 4.3 or later with nothing added. The tables say how each person played, so FOLDER stays
outside the repository, with the backups. To try it on a simulated cohort:

```
uv run python scripts/r_beside.py /tmp/r-example --example
```

The commands for the comparisons on this page are in [languages/r](../languages/r/README.md). `test_r_check.py` holds
the Python to R's stored answers in every full check, without needing R.
