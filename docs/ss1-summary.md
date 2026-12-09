# SS1: coverage of the three interval methods

## The decision rule (8 December)

Game bootstrap coverage below 93% at any rho >= 0.05, over the expected participation shapes (0.5, 1.0, 1.5); the extreme shape (2.5) beside it.

| Test set / question | Worst coverage | Setting | Extreme shape | Two-way beside it? |
|---|---|---|---|---|
| cohort/rq1 | 61.7% | central/p1.5/rho0.2 | 53.2% | yes |
| cohort/rq2 | 53.4% | central/p1.5/rho0.2 | 45.4% | yes |
| in_population/rq1 | 94.2% | central/p1.0/rho0.05 | 94.5% | no |
| in_population/rq2 | 94.8% | central/p1.5/rho0.2 | 95.0% | no |
| thousand/rq1 | 43.9% | central/p1.5/rho0.2 | 29.1% | yes |
| thousand/rq2 | 41.3% | central/p1.5/rho0.2 | 25.8% | yes |

## A shift by kind of event (item 6)

Cohort, RQ1, two-way coverage with the shift confined to asks minus with a proportional shift, on paired corpora.

| Shares | Difference | SE | Lower by more than 2 SE? |
|---|---|---|---|
| estimated | +0.05 pts | 0.05 pts | no |
| fallback | +0.00 pts | 0.00 pts | no |

Use: **estimated**.

## Checks of the simulation (item 6)

```
rho0_game_bootstrap: {'cohort/rq1/game_bootstrap': 0.9535, 'cohort/rq2/game_bootstrap': 0.9475, 'in_population/rq1/game_bootstrap': 0.943, 'in_population/rq2/game_bootstrap': 0.952, 'thousand/rq1/game_bootstrap': 0.9565, 'thousand/rq2/game_bootstrap': 0.942}
rho0_variance_ratio: {'cohort/rq1': 0.9993992964270296, 'cohort/rq2': 0.9727293026818375, 'in_population/rq1': 1.002305312777076, 'in_population/rq2': 0.9991137903018937, 'thousand/rq1': 1.0030053380320019, 'thousand/rq2': 0.9939502987661951}
pilot_se_ratio: {'rq1': 1.0776497541454129, 'rq2': 1.063205643213359}
fresh_game_bootstrap: {'cohort/rq1/game_bootstrap': 0.951, 'cohort/rq2/game_bootstrap': 0.949, 'in_population/rq1/game_bootstrap': 0.9515, 'in_population/rq2/game_bootstrap': 0.956, 'thousand/rq1/game_bootstrap': 0.946, 'thousand/rq2/game_bootstrap': 0.939}
cohort_worse_than_in_population: {'rq1': (0.8, 0.9435), 'rq2': (0.739, 0.9515)}
mix_width_estimated_over_fallback: {'cohort': 0.9964921758000199, 'in_population': 0.9999124293184253, 'thousand': 1.0000631873008041}
```

## Coverage by setting

MC SE is the Monte Carlo standard error of the coverage, in points. RMS SE is the root mean square of each interval's standard error. It is left blank for the pigeonhole bootstrap: reweighting players and games separately means a game's shares no longer sum to its card-decisions, so a few resamples have a denominator near zero and a huge ratio. Its percentiles, and so its coverage and width, are not affected.

### central/p0.5/rho0.0

2000 corpora; fallback shares in 4.2%; distinct players: cohort 45, in_population 235, thousand 255.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 95.3% | 0.5 | 0.02101 | 0.00538 |  |
| cohort/rq1/two_way:estimated | 95.2% | 0.5 | 0.02111 | 0.00540 | 0.0% |
| cohort/rq1/two_way:fallback | 95.3% | 0.5 | 0.02112 | 0.00540 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 98.8% | 0.2 | 0.02697 |  |  |
| cohort/rq1/pigeonhole:fallback | 98.6% | 0.3 | 0.02703 |  |  |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00919 | 0.00235 |  |
| cohort/rq2/two_way | 94.1% | 0.5 | 0.00915 | 0.00234 | 0.0% |
| cohort/rq2/pigeonhole | 99.5% | 0.2 | 0.01288 |  |  |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02153 | 0.00552 |  |
| in_population/rq1/two_way:estimated | 94.5% | 0.5 | 0.02163 | 0.00553 | 0.0% |
| in_population/rq1/two_way:fallback | 94.5% | 0.5 | 0.02163 | 0.00553 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 98.9% | 0.2 | 0.02778 |  |  |
| in_population/rq1/pigeonhole:fallback | 98.9% | 0.2 | 0.02784 |  |  |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00939 | 0.00241 |  |
| in_population/rq2/two_way | 95.0% | 0.5 | 0.00943 | 0.00241 | 0.0% |
| in_population/rq2/pigeonhole | 99.4% | 0.2 | 0.01327 |  |  |
| thousand/rq1/game_bootstrap | 95.7% | 0.5 | 0.00817 | 0.00209 |  |
| thousand/rq1/two_way:estimated | 95.8% | 0.4 | 0.00820 | 0.00209 | 0.0% |
| thousand/rq1/two_way:fallback | 95.8% | 0.5 | 0.00820 | 0.00209 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 99.2% | 0.2 | 0.01055 |  |  |
| thousand/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.01054 |  |  |
| thousand/rq2/game_bootstrap | 94.2% | 0.5 | 0.00357 | 0.00091 |  |
| thousand/rq2/two_way | 94.2% | 0.5 | 0.00358 | 0.00091 | 0.0% |
| thousand/rq2/pigeonhole | 99.4% | 0.2 | 0.00505 |  |  |
| cohort/rq1/two_way:chosen | 95.2% | 0.5 | 0.02110 | 0.00540 |  |
| cohort/rq1/pigeonhole:chosen | 98.8% | 0.2 | 0.02697 |  |  |
| in_population/rq1/two_way:chosen | 94.5% | 0.5 | 0.02163 | 0.00553 |  |
| in_population/rq1/pigeonhole:chosen | 98.9% | 0.2 | 0.02778 |  |  |
| thousand/rq1/two_way:chosen | 95.8% | 0.4 | 0.00820 | 0.00209 |  |
| thousand/rq1/pigeonhole:chosen | 99.2% | 0.2 | 0.01055 |  |  |

### central/p0.5/rho0.02

2000 corpora; fallback shares in 5.0%; distinct players: cohort 45, in_population 235, thousand 255.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 92.7% | 0.6 | 0.02107 | 0.00540 |  |
| cohort/rq1/two_way:estimated | 94.8% | 0.5 | 0.02279 | 0.00583 | 0.0% |
| cohort/rq1/two_way:fallback | 95.0% | 0.5 | 0.02280 | 0.00584 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 98.5% | 0.3 | 0.02835 |  |  |
| cohort/rq1/pigeonhole:fallback | 98.2% | 0.3 | 0.02841 |  |  |
| cohort/rq2/game_bootstrap | 91.8% | 0.6 | 0.00923 | 0.00236 |  |
| cohort/rq2/two_way | 94.5% | 0.5 | 0.01024 | 0.00262 | 0.0% |
| cohort/rq2/pigeonhole | 99.0% | 0.2 | 0.01371 |  |  |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02161 | 0.00554 |  |
| in_population/rq1/two_way:estimated | 95.0% | 0.5 | 0.02201 | 0.00563 | 0.0% |
| in_population/rq1/two_way:fallback | 95.0% | 0.5 | 0.02202 | 0.00563 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 98.9% | 0.2 | 0.02820 |  |  |
| in_population/rq1/pigeonhole:fallback | 98.9% | 0.2 | 0.02825 |  |  |
| in_population/rq2/game_bootstrap | 95.3% | 0.5 | 0.00944 | 0.00242 |  |
| in_population/rq2/two_way | 95.7% | 0.5 | 0.00968 | 0.00247 | 0.0% |
| in_population/rq2/pigeonhole | 99.3% | 0.2 | 0.01352 |  |  |
| thousand/rq1/game_bootstrap | 93.0% | 0.6 | 0.00820 | 0.00210 |  |
| thousand/rq1/two_way:estimated | 95.6% | 0.5 | 0.00901 | 0.00230 | 0.0% |
| thousand/rq1/two_way:fallback | 95.6% | 0.5 | 0.00901 | 0.00230 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 99.0% | 0.2 | 0.01122 |  |  |
| thousand/rq1/pigeonhole:fallback | 99.0% | 0.2 | 0.01122 |  |  |
| thousand/rq2/game_bootstrap | 91.4% | 0.6 | 0.00359 | 0.00092 |  |
| thousand/rq2/two_way | 95.0% | 0.5 | 0.00410 | 0.00105 | 0.0% |
| thousand/rq2/pigeonhole | 98.9% | 0.2 | 0.00545 |  |  |
| cohort/rq1/two_way:chosen | 94.8% | 0.5 | 0.02278 | 0.00583 |  |
| cohort/rq1/pigeonhole:chosen | 98.5% | 0.3 | 0.02835 |  |  |
| in_population/rq1/two_way:chosen | 95.0% | 0.5 | 0.02201 | 0.00563 |  |
| in_population/rq1/pigeonhole:chosen | 98.9% | 0.2 | 0.02820 |  |  |
| thousand/rq1/two_way:chosen | 95.5% | 0.5 | 0.00900 | 0.00230 |  |
| thousand/rq1/pigeonhole:chosen | 99.0% | 0.2 | 0.01122 |  |  |

### central/p0.5/rho0.05

2000 corpora; fallback shares in 5.9%; distinct players: cohort 45, in_population 235, thousand 255.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 89.8% | 0.7 | 0.02117 | 0.00543 |  |
| cohort/rq1/two_way:estimated | 94.5% | 0.5 | 0.02523 | 0.00646 | 0.0% |
| cohort/rq1/two_way:fallback | 94.6% | 0.5 | 0.02524 | 0.00646 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 98.2% | 0.3 | 0.03043 |  |  |
| cohort/rq1/pigeonhole:fallback | 98.0% | 0.3 | 0.03049 |  |  |
| cohort/rq2/game_bootstrap | 87.7% | 0.7 | 0.00929 | 0.00238 |  |
| cohort/rq2/two_way | 94.7% | 0.5 | 0.01176 | 0.00302 | 0.0% |
| cohort/rq2/pigeonhole | 98.4% | 0.3 | 0.01494 |  |  |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02173 | 0.00557 |  |
| in_population/rq1/two_way:estimated | 95.6% | 0.5 | 0.02261 | 0.00578 | 0.0% |
| in_population/rq1/two_way:fallback | 95.6% | 0.5 | 0.02261 | 0.00578 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.1% | 0.2 | 0.02883 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.02890 |  |  |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00952 | 0.00244 |  |
| in_population/rq2/two_way | 96.2% | 0.4 | 0.01006 | 0.00257 | 0.0% |
| in_population/rq2/pigeonhole | 99.4% | 0.2 | 0.01390 |  |  |
| thousand/rq1/game_bootstrap | 88.7% | 0.7 | 0.00824 | 0.00211 |  |
| thousand/rq1/two_way:estimated | 95.0% | 0.5 | 0.01015 | 0.00259 | 0.0% |
| thousand/rq1/two_way:fallback | 95.0% | 0.5 | 0.01016 | 0.00259 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 98.4% | 0.3 | 0.01221 |  |  |
| thousand/rq1/pigeonhole:fallback | 98.6% | 0.3 | 0.01221 |  |  |
| thousand/rq2/game_bootstrap | 86.1% | 0.8 | 0.00362 | 0.00093 |  |
| thousand/rq2/two_way | 95.0% | 0.5 | 0.00481 | 0.00123 | 0.0% |
| thousand/rq2/pigeonhole | 98.6% | 0.3 | 0.00603 |  |  |
| cohort/rq1/two_way:chosen | 94.5% | 0.5 | 0.02522 | 0.00646 |  |
| cohort/rq1/pigeonhole:chosen | 98.2% | 0.3 | 0.03042 |  |  |
| in_population/rq1/two_way:chosen | 95.6% | 0.5 | 0.02261 | 0.00578 |  |
| in_population/rq1/pigeonhole:chosen | 99.1% | 0.2 | 0.02884 |  |  |
| thousand/rq1/two_way:chosen | 95.0% | 0.5 | 0.01015 | 0.00259 |  |
| thousand/rq1/pigeonhole:chosen | 98.4% | 0.3 | 0.01221 |  |  |

### central/p0.5/rho0.1

2000 corpora; fallback shares in 6.8%; distinct players: cohort 45, in_population 235, thousand 255.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 84.5% | 0.8 | 0.02135 | 0.00547 |  |
| cohort/rq1/two_way:estimated | 95.0% | 0.5 | 0.02912 | 0.00747 | 0.0% |
| cohort/rq1/two_way:fallback | 95.0% | 0.5 | 0.02913 | 0.00747 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 97.5% | 0.3 | 0.03387 |  |  |
| cohort/rq1/pigeonhole:fallback | 97.5% | 0.4 | 0.03392 |  |  |
| cohort/rq2/game_bootstrap | 80.7% | 0.9 | 0.00941 | 0.00241 |  |
| cohort/rq2/two_way | 94.5% | 0.5 | 0.01411 | 0.00362 | 0.0% |
| cohort/rq2/pigeonhole | 97.5% | 0.4 | 0.01693 |  |  |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02194 | 0.00562 |  |
| in_population/rq1/two_way:estimated | 96.2% | 0.4 | 0.02364 | 0.00604 | 0.0% |
| in_population/rq1/two_way:fallback | 96.1% | 0.4 | 0.02365 | 0.00604 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.3% | 0.2 | 0.02996 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.3% | 0.2 | 0.03002 |  |  |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00965 | 0.00247 |  |
| in_population/rq2/two_way | 97.1% | 0.4 | 0.01072 | 0.00274 | 0.0% |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01456 |  |  |
| thousand/rq1/game_bootstrap | 82.1% | 0.9 | 0.00832 | 0.00213 |  |
| thousand/rq1/two_way:estimated | 95.0% | 0.5 | 0.01196 | 0.00305 | 0.0% |
| thousand/rq1/two_way:fallback | 95.0% | 0.5 | 0.01196 | 0.00305 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 98.0% | 0.3 | 0.01383 |  |  |
| thousand/rq1/pigeonhole:fallback | 97.7% | 0.3 | 0.01383 |  |  |
| thousand/rq2/game_bootstrap | 79.5% | 0.9 | 0.00367 | 0.00094 |  |
| thousand/rq2/two_way | 95.0% | 0.5 | 0.00588 | 0.00150 | 0.0% |
| thousand/rq2/pigeonhole | 97.9% | 0.3 | 0.00697 |  |  |
| cohort/rq1/two_way:chosen | 95.0% | 0.5 | 0.02911 | 0.00747 |  |
| cohort/rq1/pigeonhole:chosen | 97.5% | 0.3 | 0.03387 |  |  |
| in_population/rq1/two_way:chosen | 96.2% | 0.4 | 0.02364 | 0.00604 |  |
| in_population/rq1/pigeonhole:chosen | 99.3% | 0.2 | 0.02997 |  |  |
| thousand/rq1/two_way:chosen | 95.0% | 0.5 | 0.01195 | 0.00305 |  |
| thousand/rq1/pigeonhole:chosen | 97.9% | 0.3 | 0.01383 |  |  |

### central/p0.5/rho0.2

2000 corpora; fallback shares in 9.2%; distinct players: cohort 45, in_population 235, thousand 255.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 75.9% | 1.0 | 0.02178 | 0.00558 |  |
| cohort/rq1/two_way:estimated | 94.8% | 0.5 | 0.03674 | 0.00944 | 0.0% |
| cohort/rq1/two_way:fallback | 94.8% | 0.5 | 0.03673 | 0.00944 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 97.0% | 0.4 | 0.04088 |  |  |
| cohort/rq1/pigeonhole:fallback | 96.9% | 0.4 | 0.04090 |  |  |
| cohort/rq2/game_bootstrap | 68.8% | 1.0 | 0.00967 | 0.00248 |  |
| cohort/rq2/two_way | 94.2% | 0.5 | 0.01853 | 0.00477 | 0.0% |
| cohort/rq2/pigeonhole | 96.8% | 0.4 | 0.02089 |  |  |
| in_population/rq1/game_bootstrap | 94.7% | 0.5 | 0.02244 | 0.00575 |  |
| in_population/rq1/two_way:estimated | 97.3% | 0.4 | 0.02593 | 0.00663 | 0.0% |
| in_population/rq1/two_way:fallback | 97.3% | 0.4 | 0.02593 | 0.00663 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.6% | 0.1 | 0.03247 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.6% | 0.1 | 0.03253 |  |  |
| in_population/rq2/game_bootstrap | 95.1% | 0.5 | 0.00997 | 0.00255 |  |
| in_population/rq2/two_way | 98.2% | 0.3 | 0.01214 | 0.00310 | 0.0% |
| in_population/rq2/pigeonhole | 99.8% | 0.1 | 0.01603 |  |  |
| thousand/rq1/game_bootstrap | 71.4% | 1.0 | 0.00851 | 0.00218 |  |
| thousand/rq1/two_way:estimated | 94.9% | 0.5 | 0.01542 | 0.00394 | 0.0% |
| thousand/rq1/two_way:fallback | 94.9% | 0.5 | 0.01542 | 0.00394 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 96.8% | 0.4 | 0.01707 |  |  |
| thousand/rq1/pigeonhole:fallback | 96.9% | 0.4 | 0.01707 |  |  |
| thousand/rq2/game_bootstrap | 67.3% | 1.0 | 0.00379 | 0.00097 |  |
| thousand/rq2/two_way | 94.9% | 0.5 | 0.00787 | 0.00201 | 0.0% |
| thousand/rq2/pigeonhole | 97.0% | 0.4 | 0.00879 |  |  |
| cohort/rq1/two_way:chosen | 94.8% | 0.5 | 0.03673 | 0.00944 |  |
| cohort/rq1/pigeonhole:chosen | 97.0% | 0.4 | 0.04087 |  |  |
| in_population/rq1/two_way:chosen | 97.3% | 0.4 | 0.02593 | 0.00663 |  |
| in_population/rq1/pigeonhole:chosen | 99.6% | 0.1 | 0.03247 |  |  |
| thousand/rq1/two_way:chosen | 94.9% | 0.5 | 0.01541 | 0.00394 |  |
| thousand/rq1/pigeonhole:chosen | 96.7% | 0.4 | 0.01707 |  |  |

### central/p1.0/rho0.0

2000 corpora; fallback shares in 4.2%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 95.3% | 0.5 | 0.02101 | 0.00538 |  |
| cohort/rq1/two_way:estimated | 95.2% | 0.5 | 0.02103 | 0.00538 | 0.0% |
| cohort/rq1/two_way:fallback | 95.0% | 0.5 | 0.02106 | 0.00539 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 98.6% | 0.3 | 0.02698 |  |  |
| cohort/rq1/pigeonhole:fallback | 98.6% | 0.3 | 0.02710 |  |  |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00919 | 0.00235 |  |
| cohort/rq2/two_way | 94.2% | 0.5 | 0.00906 | 0.00232 | 0.0% |
| cohort/rq2/pigeonhole | 99.2% | 0.2 | 0.01283 |  |  |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02153 | 0.00552 |  |
| in_population/rq1/two_way:estimated | 94.5% | 0.5 | 0.02160 | 0.00552 | 0.0% |
| in_population/rq1/two_way:fallback | 94.3% | 0.5 | 0.02160 | 0.00553 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 98.8% | 0.2 | 0.02781 |  |  |
| in_population/rq1/pigeonhole:fallback | 98.5% | 0.3 | 0.02785 |  |  |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00939 | 0.00241 |  |
| in_population/rq2/two_way | 95.0% | 0.5 | 0.00940 | 0.00240 | 0.0% |
| in_population/rq2/pigeonhole | 99.2% | 0.2 | 0.01326 |  |  |
| thousand/rq1/game_bootstrap | 95.7% | 0.5 | 0.00817 | 0.00209 |  |
| thousand/rq1/two_way:estimated | 95.8% | 0.4 | 0.00820 | 0.00209 | 0.0% |
| thousand/rq1/two_way:fallback | 95.9% | 0.4 | 0.00821 | 0.00210 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 99.1% | 0.2 | 0.01055 |  |  |
| thousand/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.01057 |  |  |
| thousand/rq2/game_bootstrap | 94.2% | 0.5 | 0.00357 | 0.00091 |  |
| thousand/rq2/two_way | 93.7% | 0.5 | 0.00357 | 0.00091 | 0.0% |
| thousand/rq2/pigeonhole | 99.5% | 0.2 | 0.00505 |  |  |
| cohort/rq1/two_way:chosen | 95.2% | 0.5 | 0.02102 | 0.00538 |  |
| cohort/rq1/pigeonhole:chosen | 98.6% | 0.3 | 0.02697 |  |  |
| in_population/rq1/two_way:chosen | 94.4% | 0.5 | 0.02160 | 0.00552 |  |
| in_population/rq1/pigeonhole:chosen | 98.8% | 0.2 | 0.02780 |  |  |
| thousand/rq1/two_way:chosen | 95.8% | 0.5 | 0.00819 | 0.00209 |  |
| thousand/rq1/pigeonhole:chosen | 99.1% | 0.2 | 0.01054 |  |  |

### central/p1.0/rho0.02

2000 corpora; fallback shares in 5.1%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 91.9% | 0.6 | 0.02106 | 0.00540 |  |
| cohort/rq1/two_way:estimated | 94.8% | 0.5 | 0.02350 | 0.00602 | 0.0% |
| cohort/rq1/two_way:fallback | 94.8% | 0.5 | 0.02352 | 0.00603 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 98.2% | 0.3 | 0.02897 |  |  |
| cohort/rq1/pigeonhole:fallback | 98.3% | 0.3 | 0.02908 |  |  |
| cohort/rq2/game_bootstrap | 90.3% | 0.7 | 0.00922 | 0.00236 |  |
| cohort/rq2/two_way | 94.4% | 0.5 | 0.01063 | 0.00273 | 0.0% |
| cohort/rq2/pigeonhole | 98.7% | 0.3 | 0.01402 |  |  |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02161 | 0.00554 |  |
| in_population/rq1/two_way:estimated | 94.8% | 0.5 | 0.02224 | 0.00569 | 0.0% |
| in_population/rq1/two_way:fallback | 94.8% | 0.5 | 0.02225 | 0.00569 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 98.8% | 0.2 | 0.02841 |  |  |
| in_population/rq1/pigeonhole:fallback | 98.8% | 0.2 | 0.02845 |  |  |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00944 | 0.00242 |  |
| in_population/rq2/two_way | 95.9% | 0.4 | 0.00984 | 0.00252 | 0.0% |
| in_population/rq2/pigeonhole | 99.2% | 0.2 | 0.01364 |  |  |
| thousand/rq1/game_bootstrap | 90.0% | 0.7 | 0.00819 | 0.00210 |  |
| thousand/rq1/two_way:estimated | 95.2% | 0.5 | 0.00962 | 0.00246 | 0.0% |
| thousand/rq1/two_way:fallback | 95.2% | 0.5 | 0.00963 | 0.00246 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 98.6% | 0.3 | 0.01172 |  |  |
| thousand/rq1/pigeonhole:fallback | 98.7% | 0.3 | 0.01174 |  |  |
| thousand/rq2/game_bootstrap | 88.5% | 0.7 | 0.00359 | 0.00092 |  |
| thousand/rq2/two_way | 94.5% | 0.5 | 0.00449 | 0.00115 | 0.0% |
| thousand/rq2/pigeonhole | 98.7% | 0.3 | 0.00575 |  |  |
| cohort/rq1/two_way:chosen | 94.8% | 0.5 | 0.02349 | 0.00602 |  |
| cohort/rq1/pigeonhole:chosen | 98.2% | 0.3 | 0.02897 |  |  |
| in_population/rq1/two_way:chosen | 94.8% | 0.5 | 0.02224 | 0.00569 |  |
| in_population/rq1/pigeonhole:chosen | 98.8% | 0.2 | 0.02841 |  |  |
| thousand/rq1/two_way:chosen | 95.1% | 0.5 | 0.00962 | 0.00246 |  |
| thousand/rq1/pigeonhole:chosen | 98.6% | 0.3 | 0.01171 |  |  |

### central/p1.0/rho0.05

2000 corpora; fallback shares in 6.6%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 87.1% | 0.7 | 0.02115 | 0.00542 |  |
| cohort/rq1/two_way:estimated | 94.3% | 0.5 | 0.02687 | 0.00691 | 0.0% |
| cohort/rq1/two_way:fallback | 94.3% | 0.5 | 0.02687 | 0.00691 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 97.5% | 0.3 | 0.03182 |  |  |
| cohort/rq1/pigeonhole:fallback | 97.8% | 0.3 | 0.03190 |  |  |
| cohort/rq2/game_bootstrap | 83.8% | 0.8 | 0.00928 | 0.00238 |  |
| cohort/rq2/two_way | 94.5% | 0.5 | 0.01269 | 0.00327 | 0.0% |
| cohort/rq2/pigeonhole | 98.0% | 0.3 | 0.01567 |  |  |
| in_population/rq1/game_bootstrap | 94.2% | 0.5 | 0.02172 | 0.00556 |  |
| in_population/rq1/two_way:estimated | 96.0% | 0.4 | 0.02322 | 0.00594 | 0.0% |
| in_population/rq1/two_way:fallback | 96.0% | 0.4 | 0.02323 | 0.00594 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.1% | 0.2 | 0.02936 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.02938 |  |  |
| in_population/rq2/game_bootstrap | 95.1% | 0.5 | 0.00951 | 0.00244 |  |
| in_population/rq2/two_way | 96.8% | 0.4 | 0.01047 | 0.00268 | 0.0% |
| in_population/rq2/pigeonhole | 99.3% | 0.2 | 0.01421 |  |  |
| thousand/rq1/game_bootstrap | 82.5% | 0.8 | 0.00824 | 0.00211 |  |
| thousand/rq1/two_way:estimated | 95.0% | 0.5 | 0.01151 | 0.00295 | 0.0% |
| thousand/rq1/two_way:fallback | 94.8% | 0.5 | 0.01152 | 0.00295 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 97.8% | 0.3 | 0.01334 |  |  |
| thousand/rq1/pigeonhole:fallback | 97.8% | 0.3 | 0.01336 |  |  |
| thousand/rq2/game_bootstrap | 79.0% | 0.9 | 0.00362 | 0.00093 |  |
| thousand/rq2/two_way | 94.3% | 0.5 | 0.00564 | 0.00145 | 0.0% |
| thousand/rq2/pigeonhole | 98.0% | 0.3 | 0.00671 |  |  |
| cohort/rq1/two_way:chosen | 94.3% | 0.5 | 0.02686 | 0.00690 |  |
| cohort/rq1/pigeonhole:chosen | 97.5% | 0.3 | 0.03181 |  |  |
| in_population/rq1/two_way:chosen | 96.0% | 0.4 | 0.02322 | 0.00594 |  |
| in_population/rq1/pigeonhole:chosen | 99.1% | 0.2 | 0.02935 |  |  |
| thousand/rq1/two_way:chosen | 95.0% | 0.5 | 0.01151 | 0.00295 |  |
| thousand/rq1/pigeonhole:chosen | 97.8% | 0.3 | 0.01334 |  |  |

### central/p1.0/rho0.1

2000 corpora; fallback shares in 8.1%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 80.0% | 0.9 | 0.02131 | 0.00546 |  |
| cohort/rq1/two_way:estimated | 94.1% | 0.5 | 0.03205 | 0.00827 | 0.0% |
| cohort/rq1/two_way:fallback | 94.0% | 0.5 | 0.03202 | 0.00826 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 97.0% | 0.4 | 0.03638 |  |  |
| cohort/rq1/pigeonhole:fallback | 97.2% | 0.4 | 0.03644 |  |  |
| cohort/rq2/game_bootstrap | 73.9% | 1.0 | 0.00939 | 0.00240 |  |
| cohort/rq2/two_way | 94.0% | 0.5 | 0.01574 | 0.00408 | 0.0% |
| cohort/rq2/pigeonhole | 97.3% | 0.4 | 0.01827 |  |  |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02193 | 0.00562 |  |
| in_population/rq1/two_way:estimated | 96.5% | 0.4 | 0.02489 | 0.00637 | 0.0% |
| in_population/rq1/two_way:fallback | 96.6% | 0.4 | 0.02490 | 0.00637 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.6% | 0.1 | 0.03099 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.4% | 0.2 | 0.03100 |  |  |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00964 | 0.00247 |  |
| in_population/rq2/two_way | 97.7% | 0.3 | 0.01154 | 0.00296 | 0.0% |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01516 |  |  |
| thousand/rq1/game_bootstrap | 72.4% | 1.0 | 0.00832 | 0.00213 |  |
| thousand/rq1/two_way:estimated | 94.8% | 0.5 | 0.01431 | 0.00368 | 0.0% |
| thousand/rq1/two_way:fallback | 94.9% | 0.5 | 0.01431 | 0.00368 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 97.0% | 0.4 | 0.01586 |  |  |
| thousand/rq1/pigeonhole:fallback | 96.9% | 0.4 | 0.01588 |  |  |
| thousand/rq2/game_bootstrap | 68.0% | 1.0 | 0.00367 | 0.00094 |  |
| thousand/rq2/two_way | 94.9% | 0.5 | 0.00727 | 0.00188 | 0.0% |
| thousand/rq2/pigeonhole | 97.3% | 0.4 | 0.00815 |  |  |
| cohort/rq1/two_way:chosen | 94.1% | 0.5 | 0.03203 | 0.00827 |  |
| cohort/rq1/pigeonhole:chosen | 97.0% | 0.4 | 0.03632 |  |  |
| in_population/rq1/two_way:chosen | 96.5% | 0.4 | 0.02489 | 0.00637 |  |
| in_population/rq1/pigeonhole:chosen | 99.6% | 0.1 | 0.03097 |  |  |
| thousand/rq1/two_way:chosen | 94.8% | 0.5 | 0.01430 | 0.00368 |  |
| thousand/rq1/pigeonhole:chosen | 96.9% | 0.4 | 0.01585 |  |  |

### central/p1.0/rho0.2

2000 corpora; fallback shares in 12.1%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 68.4% | 1.0 | 0.02171 | 0.00556 |  |
| cohort/rq1/two_way:estimated | 94.0% | 0.5 | 0.04180 | 0.01085 | 0.0% |
| cohort/rq1/two_way:fallback | 94.0% | 0.5 | 0.04172 | 0.01083 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 96.4% | 0.4 | 0.04529 |  |  |
| cohort/rq1/pigeonhole:fallback | 96.7% | 0.4 | 0.04532 |  |  |
| cohort/rq2/game_bootstrap | 59.9% | 1.1 | 0.00963 | 0.00247 |  |
| cohort/rq2/two_way | 93.5% | 0.6 | 0.02127 | 0.00553 | 0.0% |
| cohort/rq2/pigeonhole | 96.6% | 0.4 | 0.02325 |  |  |
| in_population/rq1/game_bootstrap | 94.6% | 0.5 | 0.02241 | 0.00574 |  |
| in_population/rq1/two_way:estimated | 98.2% | 0.3 | 0.02846 | 0.00729 | 0.0% |
| in_population/rq1/two_way:fallback | 98.2% | 0.3 | 0.02846 | 0.00729 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.8% | 0.1 | 0.03453 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.7% | 0.1 | 0.03453 |  |  |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00996 | 0.00255 |  |
| in_population/rq2/two_way | 98.8% | 0.2 | 0.01372 | 0.00352 | 0.0% |
| in_population/rq2/pigeonhole | 99.9% | 0.1 | 0.01722 |  |  |
| thousand/rq1/game_bootstrap | 58.4% | 1.1 | 0.00850 | 0.00218 |  |
| thousand/rq1/two_way:estimated | 94.5% | 0.5 | 0.01938 | 0.00500 | 0.0% |
| thousand/rq1/two_way:fallback | 94.3% | 0.5 | 0.01938 | 0.00500 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 96.0% | 0.4 | 0.02064 |  |  |
| thousand/rq1/pigeonhole:fallback | 95.9% | 0.4 | 0.02065 |  |  |
| thousand/rq2/game_bootstrap | 53.8% | 1.1 | 0.00379 | 0.00097 |  |
| thousand/rq2/two_way | 95.5% | 0.5 | 0.01014 | 0.00262 | 0.0% |
| thousand/rq2/pigeonhole | 96.7% | 0.4 | 0.01082 |  |  |
| cohort/rq1/two_way:chosen | 94.0% | 0.5 | 0.04177 | 0.01084 |  |
| cohort/rq1/pigeonhole:chosen | 96.4% | 0.4 | 0.04523 |  |  |
| in_population/rq1/two_way:chosen | 98.2% | 0.3 | 0.02845 | 0.00729 |  |
| in_population/rq1/pigeonhole:chosen | 99.8% | 0.1 | 0.03450 |  |  |
| thousand/rq1/two_way:chosen | 94.4% | 0.5 | 0.01938 | 0.00500 |  |
| thousand/rq1/pigeonhole:chosen | 96.0% | 0.4 | 0.02063 |  |  |

### central/p1.5/rho0.0

2000 corpora; fallback shares in 4.2%; distinct players: cohort 42, in_population 163, thousand 235.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 95.3% | 0.5 | 0.02101 | 0.00538 |  |
| cohort/rq1/two_way:estimated | 94.8% | 0.5 | 0.02086 | 0.00534 | 0.0% |
| cohort/rq1/two_way:fallback | 95.1% | 0.5 | 0.02090 | 0.00535 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 98.3% | 0.3 | 0.02696 |  |  |
| cohort/rq1/pigeonhole:fallback | 98.5% | 0.3 | 0.02718 |  |  |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00919 | 0.00235 |  |
| cohort/rq2/two_way | 93.5% | 0.5 | 0.00897 | 0.00230 | 0.0% |
| cohort/rq2/pigeonhole | 99.2% | 0.2 | 0.01282 |  |  |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02153 | 0.00552 |  |
| in_population/rq1/two_way:estimated | 94.2% | 0.5 | 0.02155 | 0.00551 | 0.0% |
| in_population/rq1/two_way:fallback | 94.2% | 0.5 | 0.02156 | 0.00551 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 98.8% | 0.2 | 0.02781 |  |  |
| in_population/rq1/pigeonhole:fallback | 98.8% | 0.2 | 0.02787 |  |  |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00939 | 0.00241 |  |
| in_population/rq2/two_way | 94.8% | 0.5 | 0.00936 | 0.00239 | 0.0% |
| in_population/rq2/pigeonhole | 99.4% | 0.2 | 0.01325 |  |  |
| thousand/rq1/game_bootstrap | 95.7% | 0.5 | 0.00817 | 0.00209 |  |
| thousand/rq1/two_way:estimated | 95.7% | 0.5 | 0.00822 | 0.00210 | 0.0% |
| thousand/rq1/two_way:fallback | 95.9% | 0.4 | 0.00824 | 0.00210 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 99.2% | 0.2 | 0.01059 |  |  |
| thousand/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.01062 |  |  |
| thousand/rq2/game_bootstrap | 94.2% | 0.5 | 0.00357 | 0.00091 |  |
| thousand/rq2/two_way | 94.0% | 0.5 | 0.00355 | 0.00091 | 0.0% |
| thousand/rq2/pigeonhole | 99.2% | 0.2 | 0.00504 |  |  |
| cohort/rq1/two_way:chosen | 94.8% | 0.5 | 0.02084 | 0.00534 |  |
| cohort/rq1/pigeonhole:chosen | 98.3% | 0.3 | 0.02693 |  |  |
| in_population/rq1/two_way:chosen | 94.2% | 0.5 | 0.02154 | 0.00551 |  |
| in_population/rq1/pigeonhole:chosen | 98.8% | 0.2 | 0.02780 |  |  |
| thousand/rq1/two_way:chosen | 95.7% | 0.5 | 0.00820 | 0.00210 |  |
| thousand/rq1/pigeonhole:chosen | 99.2% | 0.2 | 0.01057 |  |  |

### central/p1.5/rho0.02

2000 corpora; fallback shares in 5.9%; distinct players: cohort 42, in_population 163, thousand 235.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 90.6% | 0.7 | 0.02106 | 0.00540 |  |
| cohort/rq1/two_way:estimated | 94.3% | 0.5 | 0.02424 | 0.00623 | 0.0% |
| cohort/rq1/two_way:fallback | 94.3% | 0.5 | 0.02426 | 0.00623 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 97.8% | 0.3 | 0.02965 |  |  |
| cohort/rq1/pigeonhole:fallback | 98.0% | 0.3 | 0.02985 |  |  |
| cohort/rq2/game_bootstrap | 88.5% | 0.7 | 0.00922 | 0.00236 |  |
| cohort/rq2/two_way | 93.7% | 0.5 | 0.01108 | 0.00286 | 0.0% |
| cohort/rq2/pigeonhole | 98.5% | 0.3 | 0.01440 |  |  |
| in_population/rq1/game_bootstrap | 94.2% | 0.5 | 0.02160 | 0.00553 |  |
| in_population/rq1/two_way:estimated | 95.1% | 0.5 | 0.02275 | 0.00582 | 0.0% |
| in_population/rq1/two_way:fallback | 95.1% | 0.5 | 0.02277 | 0.00583 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 98.8% | 0.2 | 0.02882 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.0% | 0.2 | 0.02891 |  |  |
| in_population/rq2/game_bootstrap | 95.1% | 0.5 | 0.00944 | 0.00242 |  |
| in_population/rq2/two_way | 96.2% | 0.4 | 0.01018 | 0.00261 | 0.0% |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01388 |  |  |
| thousand/rq1/game_bootstrap | 84.3% | 0.8 | 0.00820 | 0.00210 |  |
| thousand/rq1/two_way:estimated | 94.8% | 0.5 | 0.01085 | 0.00280 | 0.0% |
| thousand/rq1/two_way:fallback | 94.8% | 0.5 | 0.01088 | 0.00280 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 97.8% | 0.3 | 0.01272 |  |  |
| thousand/rq1/pigeonhole:fallback | 98.1% | 0.3 | 0.01276 |  |  |
| thousand/rq2/game_bootstrap | 81.3% | 0.9 | 0.00359 | 0.00092 |  |
| thousand/rq2/two_way | 94.5% | 0.5 | 0.00523 | 0.00136 | 0.0% |
| thousand/rq2/pigeonhole | 97.8% | 0.3 | 0.00633 |  |  |
| cohort/rq1/two_way:chosen | 94.3% | 0.5 | 0.02422 | 0.00622 |  |
| cohort/rq1/pigeonhole:chosen | 97.8% | 0.3 | 0.02962 |  |  |
| in_population/rq1/two_way:chosen | 95.2% | 0.5 | 0.02275 | 0.00582 |  |
| in_population/rq1/pigeonhole:chosen | 98.8% | 0.2 | 0.02881 |  |  |
| thousand/rq1/two_way:chosen | 94.8% | 0.5 | 0.01085 | 0.00279 |  |
| thousand/rq1/pigeonhole:chosen | 97.9% | 0.3 | 0.01271 |  |  |

### central/p1.5/rho0.05

2000 corpora; fallback shares in 7.8%; distinct players: cohort 42, in_population 163, thousand 235.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 83.3% | 0.8 | 0.02114 | 0.00542 |  |
| cohort/rq1/two_way:estimated | 93.8% | 0.5 | 0.02864 | 0.00740 | 0.0% |
| cohort/rq1/two_way:fallback | 93.8% | 0.5 | 0.02862 | 0.00740 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 97.4% | 0.4 | 0.03333 |  |  |
| cohort/rq1/pigeonhole:fallback | 97.3% | 0.4 | 0.03353 |  |  |
| cohort/rq2/game_bootstrap | 79.8% | 0.9 | 0.00927 | 0.00237 |  |
| cohort/rq2/two_way | 93.3% | 0.6 | 0.01370 | 0.00356 | 0.0% |
| cohort/rq2/pigeonhole | 97.5% | 0.3 | 0.01653 |  |  |
| in_population/rq1/game_bootstrap | 94.2% | 0.5 | 0.02170 | 0.00556 |  |
| in_population/rq1/two_way:estimated | 96.6% | 0.4 | 0.02452 | 0.00629 | 0.0% |
| in_population/rq1/two_way:fallback | 96.7% | 0.4 | 0.02454 | 0.00629 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.3% | 0.2 | 0.03035 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.03044 |  |  |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00950 | 0.00243 |  |
| in_population/rq2/two_way | 97.6% | 0.3 | 0.01132 | 0.00291 | 0.0% |
| in_population/rq2/pigeonhole | 99.6% | 0.1 | 0.01480 |  |  |
| thousand/rq1/game_bootstrap | 71.5% | 1.0 | 0.00824 | 0.00211 |  |
| thousand/rq1/two_way:estimated | 93.8% | 0.5 | 0.01398 | 0.00364 | 0.0% |
| thousand/rq1/two_way:fallback | 93.5% | 0.5 | 0.01400 | 0.00364 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 96.8% | 0.4 | 0.01544 |  |  |
| thousand/rq1/pigeonhole:fallback | 96.6% | 0.4 | 0.01549 |  |  |
| thousand/rq2/game_bootstrap | 66.8% | 1.1 | 0.00362 | 0.00093 |  |
| thousand/rq2/two_way | 94.1% | 0.5 | 0.00709 | 0.00185 | 0.0% |
| thousand/rq2/pigeonhole | 97.3% | 0.4 | 0.00792 |  |  |
| cohort/rq1/two_way:chosen | 93.8% | 0.5 | 0.02862 | 0.00740 |  |
| cohort/rq1/pigeonhole:chosen | 97.4% | 0.4 | 0.03330 |  |  |
| in_population/rq1/two_way:chosen | 96.6% | 0.4 | 0.02452 | 0.00629 |  |
| in_population/rq1/pigeonhole:chosen | 99.3% | 0.2 | 0.03035 |  |  |
| thousand/rq1/two_way:chosen | 93.7% | 0.5 | 0.01398 | 0.00364 |  |
| thousand/rq1/pigeonhole:chosen | 96.8% | 0.4 | 0.01543 |  |  |

### central/p1.5/rho0.1

2000 corpora; fallback shares in 11.0%; distinct players: cohort 42, in_population 163, thousand 235.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 74.9% | 1.0 | 0.02129 | 0.00546 |  |
| cohort/rq1/two_way:estimated | 93.7% | 0.5 | 0.03520 | 0.00917 | 0.0% |
| cohort/rq1/two_way:fallback | 93.3% | 0.6 | 0.03509 | 0.00913 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 96.6% | 0.4 | 0.03921 |  |  |
| cohort/rq1/pigeonhole:fallback | 96.7% | 0.4 | 0.03924 |  |  |
| cohort/rq2/game_bootstrap | 67.5% | 1.0 | 0.00936 | 0.00240 |  |
| cohort/rq2/two_way | 93.1% | 0.6 | 0.01746 | 0.00456 | 0.0% |
| cohort/rq2/pigeonhole | 96.2% | 0.4 | 0.01977 |  |  |
| in_population/rq1/game_bootstrap | 94.2% | 0.5 | 0.02190 | 0.00561 |  |
| in_population/rq1/two_way:estimated | 97.7% | 0.3 | 0.02743 | 0.00706 | 0.0% |
| in_population/rq1/two_way:fallback | 97.8% | 0.3 | 0.02743 | 0.00706 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.6% | 0.1 | 0.03305 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.6% | 0.1 | 0.03304 |  |  |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00963 | 0.00247 |  |
| in_population/rq2/two_way | 98.6% | 0.3 | 0.01312 | 0.00339 | 0.0% |
| in_population/rq2/pigeonhole | 99.6% | 0.1 | 0.01633 |  |  |
| thousand/rq1/game_bootstrap | 57.9% | 1.1 | 0.00831 | 0.00213 |  |
| thousand/rq1/two_way:estimated | 92.7% | 0.6 | 0.01833 | 0.00480 | 0.0% |
| thousand/rq1/two_way:fallback | 92.7% | 0.6 | 0.01834 | 0.00480 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 95.7% | 0.5 | 0.01945 |  |  |
| thousand/rq1/pigeonhole:fallback | 95.7% | 0.5 | 0.01944 |  |  |
| thousand/rq2/game_bootstrap | 53.5% | 1.1 | 0.00366 | 0.00094 |  |
| thousand/rq2/two_way | 94.0% | 0.5 | 0.00957 | 0.00252 | 0.0% |
| thousand/rq2/pigeonhole | 96.5% | 0.4 | 0.01015 |  |  |
| cohort/rq1/two_way:chosen | 93.7% | 0.5 | 0.03513 | 0.00915 |  |
| cohort/rq1/pigeonhole:chosen | 96.7% | 0.4 | 0.03903 |  |  |
| in_population/rq1/two_way:chosen | 97.7% | 0.3 | 0.02742 | 0.00706 |  |
| in_population/rq1/pigeonhole:chosen | 99.6% | 0.1 | 0.03295 |  |  |
| thousand/rq1/two_way:chosen | 92.8% | 0.6 | 0.01834 | 0.00480 |  |
| thousand/rq1/pigeonhole:chosen | 95.6% | 0.5 | 0.01940 |  |  |

### central/p1.5/rho0.2

2000 corpora; fallback shares in 17.0%; distinct players: cohort 42, in_population 163, thousand 235.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 61.7% | 1.1 | 0.02163 | 0.00554 |  |
| cohort/rq1/two_way:estimated | 93.2% | 0.6 | 0.04768 | 0.01282 | 0.0% |
| cohort/rq1/two_way:fallback | 93.0% | 0.6 | 0.04692 | 0.01231 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 95.6% | 0.5 | 0.05101 |  |  |
| cohort/rq1/pigeonhole:fallback | 95.7% | 0.5 | 0.05009 |  |  |
| cohort/rq2/game_bootstrap | 53.4% | 1.1 | 0.00957 | 0.00245 |  |
| cohort/rq2/two_way | 92.0% | 0.6 | 0.02411 | 0.00633 | 0.0% |
| cohort/rq2/pigeonhole | 95.1% | 0.5 | 0.02583 |  |  |
| in_population/rq1/game_bootstrap | 94.4% | 0.5 | 0.02235 | 0.00573 |  |
| in_population/rq1/two_way:estimated | 99.1% | 0.2 | 0.03334 | 0.00867 | 0.0% |
| in_population/rq1/two_way:fallback | 99.1% | 0.2 | 0.03323 | 0.00861 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 100.0% | 0.0 | 0.03898 |  |  |
| in_population/rq1/pigeonhole:fallback | 100.0% | 0.0 | 0.03843 |  |  |
| in_population/rq2/game_bootstrap | 94.8% | 0.5 | 0.00992 | 0.00254 |  |
| in_population/rq2/two_way | 99.4% | 0.2 | 0.01659 | 0.00432 | 0.0% |
| in_population/rq2/pigeonhole | 100.0% | 0.0 | 0.01946 |  |  |
| thousand/rq1/game_bootstrap | 43.9% | 1.1 | 0.00848 | 0.00217 |  |
| thousand/rq1/two_way:estimated | 92.8% | 0.6 | 0.02595 | 0.00685 | 0.0% |
| thousand/rq1/two_way:fallback | 92.7% | 0.6 | 0.02586 | 0.00681 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 94.3% | 0.5 | 0.02706 |  |  |
| thousand/rq1/pigeonhole:fallback | 94.7% | 0.5 | 0.02654 |  |  |
| thousand/rq2/game_bootstrap | 41.3% | 1.1 | 0.00377 | 0.00097 |  |
| thousand/rq2/two_way | 94.3% | 0.5 | 0.01377 | 0.00364 | 0.0% |
| thousand/rq2/pigeonhole | 95.6% | 0.5 | 0.01409 |  |  |
| cohort/rq1/two_way:chosen | 93.0% | 0.6 | 0.04702 | 0.01233 |  |
| cohort/rq1/pigeonhole:chosen | 95.7% | 0.5 | 0.04993 |  |  |
| in_population/rq1/two_way:chosen | 99.1% | 0.2 | 0.03325 | 0.00861 |  |
| in_population/rq1/pigeonhole:chosen | 100.0% | 0.0 | 0.03835 |  |  |
| thousand/rq1/two_way:chosen | 92.8% | 0.6 | 0.02588 | 0.00681 |  |
| thousand/rq1/pigeonhole:chosen | 94.3% | 0.5 | 0.02650 |  |  |

### central/p2.5/rho0.0

2000 corpora; fallback shares in 4.2%; distinct players: cohort 34, in_population 99, thousand 168.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 95.3% | 0.5 | 0.02101 | 0.00538 |  |
| cohort/rq1/two_way:estimated | 94.7% | 0.5 | 0.02077 | 0.00532 | 0.0% |
| cohort/rq1/two_way:fallback | 94.9% | 0.5 | 0.02085 | 0.00534 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 98.5% | 0.3 | 0.02700 |  |  |
| cohort/rq1/pigeonhole:fallback | 98.7% | 0.3 | 0.02740 |  |  |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00919 | 0.00235 |  |
| cohort/rq2/two_way | 93.5% | 0.5 | 0.00882 | 0.00226 | 0.0% |
| cohort/rq2/pigeonhole | 99.2% | 0.2 | 0.01274 |  |  |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02153 | 0.00552 |  |
| in_population/rq1/two_way:estimated | 94.2% | 0.5 | 0.02139 | 0.00548 | 0.0% |
| in_population/rq1/two_way:fallback | 94.5% | 0.5 | 0.02144 | 0.00549 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 98.7% | 0.3 | 0.02779 |  |  |
| in_population/rq1/pigeonhole:fallback | 98.5% | 0.3 | 0.02807 |  |  |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00939 | 0.00241 |  |
| in_population/rq2/two_way | 94.8% | 0.5 | 0.00917 | 0.00235 | 0.0% |
| in_population/rq2/pigeonhole | 99.1% | 0.2 | 0.01318 |  |  |
| thousand/rq1/game_bootstrap | 95.7% | 0.5 | 0.00817 | 0.00209 |  |
| thousand/rq1/two_way:estimated | 95.7% | 0.5 | 0.00824 | 0.00211 | 0.0% |
| thousand/rq1/two_way:fallback | 96.2% | 0.4 | 0.00832 | 0.00213 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 99.2% | 0.2 | 0.01070 |  |  |
| thousand/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.01084 |  |  |
| thousand/rq2/game_bootstrap | 94.2% | 0.5 | 0.00357 | 0.00091 |  |
| thousand/rq2/two_way | 93.0% | 0.6 | 0.00349 | 0.00089 | 0.0% |
| thousand/rq2/pigeonhole | 99.3% | 0.2 | 0.00503 |  |  |
| cohort/rq1/two_way:chosen | 94.8% | 0.5 | 0.02075 | 0.00531 |  |
| cohort/rq1/pigeonhole:chosen | 98.5% | 0.3 | 0.02696 |  |  |
| in_population/rq1/two_way:chosen | 94.2% | 0.5 | 0.02138 | 0.00547 |  |
| in_population/rq1/pigeonhole:chosen | 98.7% | 0.3 | 0.02776 |  |  |
| thousand/rq1/two_way:chosen | 95.7% | 0.5 | 0.00821 | 0.00210 |  |
| thousand/rq1/pigeonhole:chosen | 99.2% | 0.2 | 0.01065 |  |  |

### central/p2.5/rho0.02

2000 corpora; fallback shares in 7.5%; distinct players: cohort 34, in_population 99, thousand 168.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 88.0% | 0.7 | 0.02105 | 0.00539 |  |
| cohort/rq1/two_way:estimated | 93.7% | 0.5 | 0.02538 | 0.00655 | 0.0% |
| cohort/rq1/two_way:fallback | 93.8% | 0.5 | 0.02541 | 0.00655 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 97.5% | 0.3 | 0.03071 |  |  |
| cohort/rq1/pigeonhole:fallback | 97.6% | 0.3 | 0.03112 |  |  |
| cohort/rq2/game_bootstrap | 85.6% | 0.8 | 0.00921 | 0.00236 |  |
| cohort/rq2/two_way | 92.6% | 0.6 | 0.01175 | 0.00305 | 0.0% |
| cohort/rq2/pigeonhole | 98.4% | 0.3 | 0.01500 |  |  |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02158 | 0.00553 |  |
| in_population/rq1/two_way:estimated | 96.6% | 0.4 | 0.02404 | 0.00618 | 0.0% |
| in_population/rq1/two_way:fallback | 96.8% | 0.4 | 0.02410 | 0.00619 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.2% | 0.2 | 0.02993 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.0% | 0.2 | 0.03021 |  |  |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00943 | 0.00241 |  |
| in_population/rq2/two_way | 97.0% | 0.4 | 0.01099 | 0.00283 | 0.0% |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01456 |  |  |
| thousand/rq1/game_bootstrap | 71.9% | 1.0 | 0.00819 | 0.00210 |  |
| thousand/rq1/two_way:estimated | 92.3% | 0.6 | 0.01359 | 0.00356 | 0.0% |
| thousand/rq1/two_way:fallback | 92.2% | 0.6 | 0.01365 | 0.00357 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 96.3% | 0.4 | 0.01512 |  |  |
| thousand/rq1/pigeonhole:fallback | 96.4% | 0.4 | 0.01528 |  |  |
| thousand/rq2/game_bootstrap | 68.0% | 1.0 | 0.00358 | 0.00092 |  |
| thousand/rq2/two_way | 92.2% | 0.6 | 0.00677 | 0.00178 | 0.0% |
| thousand/rq2/pigeonhole | 97.0% | 0.4 | 0.00766 |  |  |
| cohort/rq1/two_way:chosen | 93.7% | 0.5 | 0.02535 | 0.00654 |  |
| cohort/rq1/pigeonhole:chosen | 97.6% | 0.3 | 0.03067 |  |  |
| in_population/rq1/two_way:chosen | 96.6% | 0.4 | 0.02404 | 0.00618 |  |
| in_population/rq1/pigeonhole:chosen | 99.2% | 0.2 | 0.02991 |  |  |
| thousand/rq1/two_way:chosen | 92.2% | 0.6 | 0.01359 | 0.00356 |  |
| thousand/rq1/pigeonhole:chosen | 96.5% | 0.4 | 0.01510 |  |  |

### central/p2.5/rho0.05

2000 corpora; fallback shares in 11.4%; distinct players: cohort 34, in_population 99, thousand 168.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 79.2% | 0.9 | 0.02111 | 0.00541 |  |
| cohort/rq1/two_way:estimated | 92.8% | 0.6 | 0.03127 | 0.00814 | 0.0% |
| cohort/rq1/two_way:fallback | 92.8% | 0.6 | 0.03113 | 0.00810 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 96.5% | 0.4 | 0.03606 |  |  |
| cohort/rq1/pigeonhole:fallback | 96.6% | 0.4 | 0.03605 |  |  |
| cohort/rq2/game_bootstrap | 73.5% | 1.0 | 0.00925 | 0.00237 |  |
| cohort/rq2/two_way | 92.5% | 0.6 | 0.01518 | 0.00397 | 0.0% |
| cohort/rq2/pigeonhole | 96.9% | 0.4 | 0.01787 |  |  |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02167 | 0.00555 |  |
| in_population/rq1/two_way:estimated | 98.0% | 0.3 | 0.02770 | 0.00717 | 0.0% |
| in_population/rq1/two_way:fallback | 98.1% | 0.3 | 0.02772 | 0.00717 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.7% | 0.1 | 0.03338 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.6% | 0.1 | 0.03326 |  |  |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00948 | 0.00243 |  |
| in_population/rq2/two_way | 98.5% | 0.3 | 0.01328 | 0.00346 | 0.0% |
| in_population/rq2/pigeonhole | 99.7% | 0.1 | 0.01640 |  |  |
| thousand/rq1/game_bootstrap | 53.9% | 1.1 | 0.00823 | 0.00210 |  |
| thousand/rq1/two_way:estimated | 91.1% | 0.6 | 0.01912 | 0.00507 | 0.0% |
| thousand/rq1/two_way:fallback | 90.9% | 0.6 | 0.01914 | 0.00507 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 94.5% | 0.5 | 0.02028 |  |  |
| thousand/rq1/pigeonhole:fallback | 94.8% | 0.5 | 0.02025 |  |  |
| thousand/rq2/game_bootstrap | 49.4% | 1.1 | 0.00361 | 0.00092 |  |
| thousand/rq2/two_way | 91.5% | 0.6 | 0.00993 | 0.00264 | 0.0% |
| thousand/rq2/pigeonhole | 95.0% | 0.5 | 0.01048 |  |  |
| cohort/rq1/two_way:chosen | 92.7% | 0.6 | 0.03114 | 0.00810 |  |
| cohort/rq1/pigeonhole:chosen | 96.4% | 0.4 | 0.03562 |  |  |
| in_population/rq1/two_way:chosen | 98.0% | 0.3 | 0.02768 | 0.00716 |  |
| in_population/rq1/pigeonhole:chosen | 99.7% | 0.1 | 0.03297 |  |  |
| thousand/rq1/two_way:chosen | 91.1% | 0.6 | 0.01912 | 0.00507 |  |
| thousand/rq1/pigeonhole:chosen | 94.5% | 0.5 | 0.02007 |  |  |

### central/p2.5/rho0.1

2000 corpora; fallback shares in 16.7%; distinct players: cohort 34, in_population 99, thousand 168.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 68.0% | 1.0 | 0.02122 | 0.00544 |  |
| cohort/rq1/two_way:estimated | 92.7% | 0.6 | 0.04051 | 0.01154 | 0.0% |
| cohort/rq1/two_way:fallback | 92.2% | 0.6 | 0.03937 | 0.01032 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 95.8% | 0.5 | 0.04487 |  |  |
| cohort/rq1/pigeonhole:fallback | 95.3% | 0.5 | 0.04347 |  |  |
| cohort/rq2/game_bootstrap | 60.7% | 1.1 | 0.00931 | 0.00239 |  |
| cohort/rq2/two_way | 91.5% | 0.6 | 0.01992 | 0.00525 | 0.0% |
| cohort/rq2/pigeonhole | 95.7% | 0.5 | 0.02208 |  |  |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02182 | 0.00559 |  |
| in_population/rq1/two_way:estimated | 99.2% | 0.2 | 0.03334 | 0.00874 | 0.0% |
| in_population/rq1/two_way:fallback | 99.2% | 0.2 | 0.03322 | 0.00867 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.9% | 0.1 | 0.03872 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.9% | 0.1 | 0.03808 |  |  |
| in_population/rq2/game_bootstrap | 95.1% | 0.5 | 0.00958 | 0.00245 |  |
| in_population/rq2/two_way | 99.2% | 0.2 | 0.01659 | 0.00436 | 0.0% |
| in_population/rq2/pigeonhole | 99.9% | 0.1 | 0.01923 |  |  |
| thousand/rq1/game_bootstrap | 40.8% | 1.1 | 0.00829 | 0.00212 |  |
| thousand/rq1/two_way:estimated | 90.2% | 0.7 | 0.02644 | 0.00713 | 0.0% |
| thousand/rq1/two_way:fallback | 90.3% | 0.7 | 0.02630 | 0.00702 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 93.0% | 0.6 | 0.02748 |  |  |
| thousand/rq1/pigeonhole:fallback | 92.8% | 0.6 | 0.02695 |  |  |
| thousand/rq2/game_bootstrap | 36.9% | 1.1 | 0.00364 | 0.00093 |  |
| thousand/rq2/two_way | 91.5% | 0.6 | 0.01393 | 0.00372 | 0.0% |
| thousand/rq2/pigeonhole | 94.1% | 0.5 | 0.01422 |  |  |
| cohort/rq1/two_way:chosen | 92.5% | 0.6 | 0.03943 | 0.01034 |  |
| cohort/rq1/pigeonhole:chosen | 95.7% | 0.5 | 0.04305 |  |  |
| in_population/rq1/two_way:chosen | 99.2% | 0.2 | 0.03321 | 0.00867 |  |
| in_population/rq1/pigeonhole:chosen | 99.9% | 0.1 | 0.03782 |  |  |
| thousand/rq1/two_way:chosen | 90.4% | 0.7 | 0.02632 | 0.00702 |  |
| thousand/rq1/pigeonhole:chosen | 93.1% | 0.6 | 0.02679 |  |  |

### central/p2.5/rho0.2

2000 corpora; fallback shares in 24.3%; distinct players: cohort 34, in_population 99, thousand 168.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 53.2% | 1.1 | 0.02149 | 0.00551 |  |
| cohort/rq1/two_way:estimated | 92.0% | 0.6 | 0.05709 | 0.02107 | 0.0% |
| cohort/rq1/two_way:fallback | 91.4% | 0.6 | 0.05403 | 0.01428 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 94.6% | 0.5 | 0.06211 |  |  |
| cohort/rq1/pigeonhole:fallback | 94.5% | 0.5 | 0.05720 |  |  |
| cohort/rq2/game_bootstrap | 45.4% | 1.1 | 0.00947 | 0.00243 |  |
| cohort/rq2/two_way | 90.0% | 0.7 | 0.02812 | 0.00745 | 0.0% |
| cohort/rq2/pigeonhole | 93.9% | 0.5 | 0.02971 |  |  |
| in_population/rq1/game_bootstrap | 94.8% | 0.5 | 0.02220 | 0.00569 |  |
| in_population/rq1/two_way:estimated | 99.9% | 0.1 | 0.04364 | 0.01153 | 0.0% |
| in_population/rq1/two_way:fallback | 99.9% | 0.1 | 0.04350 | 0.01148 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 100.0% | 0.0 | 0.04973 |  |  |
| in_population/rq1/pigeonhole:fallback | 100.0% | 0.0 | 0.04745 |  |  |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00981 | 0.00251 |  |
| in_population/rq2/two_way | 99.8% | 0.1 | 0.02255 | 0.00598 | 0.0% |
| in_population/rq2/pigeonhole | 100.0% | 0.0 | 0.02461 |  |  |
| thousand/rq1/game_bootstrap | 29.1% | 1.0 | 0.00843 | 0.00216 |  |
| thousand/rq1/two_way:estimated | 90.1% | 0.7 | 0.03839 | 0.01030 | 0.0% |
| thousand/rq1/two_way:fallback | 90.0% | 0.7 | 0.03824 | 0.01025 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 92.5% | 0.6 | 0.04017 |  |  |
| thousand/rq1/pigeonhole:fallback | 92.0% | 0.6 | 0.03839 |  |  |
| thousand/rq2/game_bootstrap | 25.8% | 1.0 | 0.00373 | 0.00095 |  |
| thousand/rq2/two_way | 91.1% | 0.6 | 0.02052 | 0.00550 | 0.0% |
| thousand/rq2/pigeonhole | 93.8% | 0.5 | 0.02053 |  |  |
| cohort/rq1/two_way:chosen | 91.6% | 0.6 | 0.05415 | 0.01431 |  |
| cohort/rq1/pigeonhole:chosen | 94.5% | 0.5 | 0.05677 |  |  |
| in_population/rq1/two_way:chosen | 99.9% | 0.1 | 0.04354 | 0.01149 |  |
| in_population/rq1/pigeonhole:chosen | 100.0% | 0.0 | 0.04725 |  |  |
| thousand/rq1/two_way:chosen | 90.0% | 0.7 | 0.03831 | 0.01026 |  |
| thousand/rq1/pigeonhole:chosen | 92.3% | 0.6 | 0.03826 |  |  |

### informative/k0.3/rho0.05

2000 corpora; fallback shares in 1.0%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 82.3% | 0.9 | 0.02474 | 0.00635 |  |
| cohort/rq1/two_way:estimated | 92.7% | 0.6 | 0.03352 | 0.00872 | 0.0% |
| cohort/rq1/two_way:fallback | 93.1% | 0.6 | 0.03385 | 0.00883 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 96.3% | 0.4 | 0.03934 |  |  |
| cohort/rq1/pigeonhole:fallback | 96.5% | 0.4 | 0.03924 |  |  |
| cohort/rq2/game_bootstrap | 79.2% | 0.9 | 0.00894 | 0.00229 |  |
| cohort/rq2/two_way | 92.8% | 0.6 | 0.01314 | 0.00342 | 0.0% |
| cohort/rq2/pigeonhole | 97.8% | 0.3 | 0.01568 |  |  |
| in_population/rq1/game_bootstrap | 94.7% | 0.5 | 0.02630 | 0.00674 |  |
| in_population/rq1/two_way:estimated | 96.8% | 0.4 | 0.02922 | 0.00751 | 0.0% |
| in_population/rq1/two_way:fallback | 96.8% | 0.4 | 0.02940 | 0.00755 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 98.9% | 0.2 | 0.03610 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.1% | 0.2 | 0.03612 |  |  |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00913 | 0.00234 |  |
| in_population/rq2/two_way | 97.0% | 0.4 | 0.01063 | 0.00273 | 0.0% |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01380 |  |  |
| thousand/rq1/game_bootstrap | 73.7% | 1.0 | 0.00996 | 0.00255 |  |
| thousand/rq1/two_way:estimated | 93.5% | 0.5 | 0.01609 | 0.00419 | 0.0% |
| thousand/rq1/two_way:fallback | 94.3% | 0.5 | 0.01640 | 0.00428 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 96.4% | 0.4 | 0.01789 |  |  |
| thousand/rq1/pigeonhole:fallback | 96.7% | 0.4 | 0.01814 |  |  |
| thousand/rq2/game_bootstrap | 69.2% | 1.0 | 0.00348 | 0.00089 |  |
| thousand/rq2/two_way | 93.5% | 0.5 | 0.00641 | 0.00168 | 0.0% |
| thousand/rq2/pigeonhole | 96.5% | 0.4 | 0.00719 |  |  |
| cohort/rq1/two_way:chosen | 92.7% | 0.6 | 0.03352 | 0.00872 |  |
| cohort/rq1/pigeonhole:chosen | 96.3% | 0.4 | 0.03932 |  |  |
| in_population/rq1/two_way:chosen | 96.8% | 0.4 | 0.02922 | 0.00750 |  |
| in_population/rq1/pigeonhole:chosen | 98.9% | 0.2 | 0.03609 |  |  |
| thousand/rq1/two_way:chosen | 93.5% | 0.5 | 0.01609 | 0.00419 |  |
| thousand/rq1/pigeonhole:chosen | 96.4% | 0.4 | 0.01789 |  |  |

### informative/k0.3/rho0.1

2000 corpora; fallback shares in 0.4%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 72.0% | 1.0 | 0.02495 | 0.00640 |  |
| cohort/rq1/two_way:estimated | 91.5% | 0.6 | 0.04114 | 0.01081 | 0.0% |
| cohort/rq1/two_way:fallback | 92.0% | 0.6 | 0.04155 | 0.01095 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 95.3% | 0.5 | 0.04609 |  |  |
| cohort/rq1/pigeonhole:fallback | 95.5% | 0.5 | 0.04608 |  |  |
| cohort/rq2/game_bootstrap | 67.3% | 1.0 | 0.00904 | 0.00232 |  |
| cohort/rq2/two_way | 91.9% | 0.6 | 0.01670 | 0.00438 | 0.0% |
| cohort/rq2/pigeonhole | 96.4% | 0.4 | 0.01878 |  |  |
| in_population/rq1/game_bootstrap | 94.8% | 0.5 | 0.02661 | 0.00682 |  |
| in_population/rq1/two_way:estimated | 98.2% | 0.3 | 0.03236 | 0.00834 | 0.0% |
| in_population/rq1/two_way:fallback | 98.1% | 0.3 | 0.03259 | 0.00841 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.5% | 0.2 | 0.03897 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.6% | 0.1 | 0.03909 |  |  |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00927 | 0.00237 |  |
| in_population/rq2/two_way | 98.2% | 0.3 | 0.01216 | 0.00314 | 0.0% |
| in_population/rq2/pigeonhole | 99.7% | 0.1 | 0.01516 |  |  |
| thousand/rq1/game_bootstrap | 60.8% | 1.1 | 0.01008 | 0.00258 |  |
| thousand/rq1/two_way:estimated | 92.9% | 0.6 | 0.02086 | 0.00548 | 0.0% |
| thousand/rq1/two_way:fallback | 93.3% | 0.6 | 0.02120 | 0.00558 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 95.0% | 0.5 | 0.02226 |  |  |
| thousand/rq1/pigeonhole:fallback | 95.0% | 0.5 | 0.02254 |  |  |
| thousand/rq2/game_bootstrap | 55.9% | 1.1 | 0.00353 | 0.00090 |  |
| thousand/rq2/two_way | 93.0% | 0.6 | 0.00856 | 0.00225 | 0.0% |
| thousand/rq2/pigeonhole | 95.2% | 0.5 | 0.00914 |  |  |
| cohort/rq1/two_way:chosen | 91.5% | 0.6 | 0.04115 | 0.01081 |  |
| cohort/rq1/pigeonhole:chosen | 95.3% | 0.5 | 0.04609 |  |  |
| in_population/rq1/two_way:chosen | 98.2% | 0.3 | 0.03236 | 0.00834 |  |
| in_population/rq1/pigeonhole:chosen | 99.5% | 0.2 | 0.03897 |  |  |
| thousand/rq1/two_way:chosen | 92.9% | 0.6 | 0.02086 | 0.00548 |  |
| thousand/rq1/pigeonhole:chosen | 95.0% | 0.5 | 0.02226 |  |  |

### informative/k0.6/rho0.05

2000 corpora; fallback shares in 0.0%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 78.8% | 0.9 | 0.02478 | 0.00636 |  |
| cohort/rq1/two_way:estimated | 90.0% | 0.7 | 0.03362 | 0.00878 | 0.0% |
| cohort/rq1/two_way:fallback | 90.5% | 0.7 | 0.03423 | 0.00898 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 95.2% | 0.5 | 0.03929 |  |  |
| cohort/rq1/pigeonhole:fallback | 95.3% | 0.5 | 0.03965 |  |  |
| cohort/rq2/game_bootstrap | 78.0% | 0.9 | 0.00894 | 0.00229 |  |
| cohort/rq2/two_way | 91.8% | 0.6 | 0.01311 | 0.00342 | 0.0% |
| cohort/rq2/pigeonhole | 96.5% | 0.4 | 0.01568 |  |  |
| in_population/rq1/game_bootstrap | 94.8% | 0.5 | 0.02638 | 0.00676 |  |
| in_population/rq1/two_way:estimated | 97.0% | 0.4 | 0.02970 | 0.00765 | 0.0% |
| in_population/rq1/two_way:fallback | 97.2% | 0.4 | 0.03006 | 0.00775 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.0% | 0.2 | 0.03641 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.03665 |  |  |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00913 | 0.00234 |  |
| in_population/rq2/two_way | 97.2% | 0.4 | 0.01082 | 0.00279 | 0.0% |
| in_population/rq2/pigeonhole | 99.4% | 0.2 | 0.01394 |  |  |
| thousand/rq1/game_bootstrap | 68.8% | 1.0 | 0.01000 | 0.00256 |  |
| thousand/rq1/two_way:estimated | 90.0% | 0.7 | 0.01675 | 0.00441 | 0.0% |
| thousand/rq1/two_way:fallback | 90.8% | 0.6 | 0.01735 | 0.00459 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 93.7% | 0.5 | 0.01845 |  |  |
| thousand/rq1/pigeonhole:fallback | 93.8% | 0.5 | 0.01896 |  |  |
| thousand/rq2/game_bootstrap | 66.2% | 1.1 | 0.00347 | 0.00089 |  |
| thousand/rq2/two_way | 92.0% | 0.6 | 0.00668 | 0.00177 | 0.0% |
| thousand/rq2/pigeonhole | 95.5% | 0.5 | 0.00742 |  |  |
| cohort/rq1/two_way:chosen | 90.0% | 0.7 | 0.03362 | 0.00878 |  |
| cohort/rq1/pigeonhole:chosen | 95.2% | 0.5 | 0.03929 |  |  |
| in_population/rq1/two_way:chosen | 97.0% | 0.4 | 0.02970 | 0.00765 |  |
| in_population/rq1/pigeonhole:chosen | 99.0% | 0.2 | 0.03641 |  |  |
| thousand/rq1/two_way:chosen | 90.0% | 0.7 | 0.01675 | 0.00441 |  |
| thousand/rq1/pigeonhole:chosen | 93.7% | 0.5 | 0.01845 |  |  |

### informative/k0.6/rho0.1

2000 corpora; fallback shares in 0.0%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 69.5% | 1.0 | 0.02504 | 0.00643 |  |
| cohort/rq1/two_way:estimated | 87.6% | 0.7 | 0.04132 | 0.01091 | 0.0% |
| cohort/rq1/two_way:fallback | 88.3% | 0.7 | 0.04200 | 0.01116 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 91.8% | 0.6 | 0.04614 |  |  |
| cohort/rq1/pigeonhole:fallback | 92.1% | 0.6 | 0.04658 |  |  |
| cohort/rq2/game_bootstrap | 65.8% | 1.1 | 0.00902 | 0.00231 |  |
| cohort/rq2/two_way | 90.2% | 0.7 | 0.01663 | 0.00439 | 0.0% |
| cohort/rq2/pigeonhole | 94.5% | 0.5 | 0.01875 |  |  |
| in_population/rq1/game_bootstrap | 94.7% | 0.5 | 0.02678 | 0.00687 |  |
| in_population/rq1/two_way:estimated | 98.0% | 0.3 | 0.03325 | 0.00862 | 0.0% |
| in_population/rq1/two_way:fallback | 98.1% | 0.3 | 0.03370 | 0.00875 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.5% | 0.2 | 0.03961 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.5% | 0.2 | 0.03997 |  |  |
| in_population/rq2/game_bootstrap | 94.9% | 0.5 | 0.00926 | 0.00237 |  |
| in_population/rq2/two_way | 98.3% | 0.3 | 0.01248 | 0.00325 | 0.0% |
| in_population/rq2/pigeonhole | 99.7% | 0.1 | 0.01540 |  |  |
| thousand/rq1/game_bootstrap | 56.0% | 1.1 | 0.01015 | 0.00260 |  |
| thousand/rq1/two_way:estimated | 88.5% | 0.7 | 0.02192 | 0.00584 | 0.0% |
| thousand/rq1/two_way:fallback | 89.4% | 0.7 | 0.02257 | 0.00603 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 91.3% | 0.6 | 0.02318 |  |  |
| thousand/rq1/pigeonhole:fallback | 91.8% | 0.6 | 0.02375 |  |  |
| thousand/rq2/game_bootstrap | 53.0% | 1.1 | 0.00352 | 0.00090 |  |
| thousand/rq2/two_way | 91.0% | 0.6 | 0.00897 | 0.00239 | 0.0% |
| thousand/rq2/pigeonhole | 93.5% | 0.5 | 0.00949 |  |  |
| cohort/rq1/two_way:chosen | 87.6% | 0.7 | 0.04132 | 0.01091 |  |
| cohort/rq1/pigeonhole:chosen | 91.8% | 0.6 | 0.04614 |  |  |
| in_population/rq1/two_way:chosen | 98.0% | 0.3 | 0.03325 | 0.00862 |  |
| in_population/rq1/pigeonhole:chosen | 99.5% | 0.2 | 0.03961 |  |  |
| thousand/rq1/two_way:chosen | 88.5% | 0.7 | 0.02192 | 0.00584 |  |
| thousand/rq1/pigeonhole:chosen | 91.3% | 0.6 | 0.02318 |  |  |

### trait-asks/rho0.05

2000 corpora; fallback shares in 6.6%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 87.1% | 0.7 | 0.02115 | 0.00542 |  |
| cohort/rq1/two_way:estimated | 94.4% | 0.5 | 0.02687 | 0.00691 | 0.0% |
| cohort/rq1/two_way:fallback | 94.3% | 0.5 | 0.02687 | 0.00691 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 97.5% | 0.3 | 0.03182 |  |  |
| cohort/rq1/pigeonhole:fallback | 97.8% | 0.3 | 0.03190 |  |  |
| cohort/rq2/game_bootstrap | 83.8% | 0.8 | 0.00928 | 0.00238 |  |
| cohort/rq2/two_way | 94.3% | 0.5 | 0.01269 | 0.00327 | 0.0% |
| cohort/rq2/pigeonhole | 98.0% | 0.3 | 0.01567 |  |  |
| in_population/rq1/game_bootstrap | 94.2% | 0.5 | 0.02172 | 0.00556 |  |
| in_population/rq1/two_way:estimated | 96.0% | 0.4 | 0.02322 | 0.00594 | 0.0% |
| in_population/rq1/two_way:fallback | 96.0% | 0.4 | 0.02323 | 0.00594 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.0% | 0.2 | 0.02936 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.02938 |  |  |
| in_population/rq2/game_bootstrap | 95.1% | 0.5 | 0.00951 | 0.00244 |  |
| in_population/rq2/two_way | 96.8% | 0.4 | 0.01048 | 0.00268 | 0.0% |
| in_population/rq2/pigeonhole | 99.2% | 0.2 | 0.01421 |  |  |
| thousand/rq1/game_bootstrap | 82.5% | 0.9 | 0.00824 | 0.00211 |  |
| thousand/rq1/two_way:estimated | 95.0% | 0.5 | 0.01151 | 0.00295 | 0.0% |
| thousand/rq1/two_way:fallback | 94.8% | 0.5 | 0.01152 | 0.00295 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 97.8% | 0.3 | 0.01334 |  |  |
| thousand/rq1/pigeonhole:fallback | 97.8% | 0.3 | 0.01336 |  |  |
| thousand/rq2/game_bootstrap | 79.1% | 0.9 | 0.00362 | 0.00093 |  |
| thousand/rq2/two_way | 94.5% | 0.5 | 0.00564 | 0.00145 | 0.0% |
| thousand/rq2/pigeonhole | 98.0% | 0.3 | 0.00671 |  |  |
| cohort/rq1/two_way:chosen | 94.4% | 0.5 | 0.02686 | 0.00690 |  |
| cohort/rq1/pigeonhole:chosen | 97.5% | 0.3 | 0.03180 |  |  |
| in_population/rq1/two_way:chosen | 96.0% | 0.4 | 0.02322 | 0.00594 |  |
| in_population/rq1/pigeonhole:chosen | 99.0% | 0.2 | 0.02935 |  |  |
| thousand/rq1/two_way:chosen | 95.0% | 0.5 | 0.01151 | 0.00295 |  |
| thousand/rq1/pigeonhole:chosen | 97.8% | 0.3 | 0.01334 |  |  |

### trait-asks/rho0.1

2000 corpora; fallback shares in 8.1%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 80.0% | 0.9 | 0.02132 | 0.00546 |  |
| cohort/rq1/two_way:estimated | 94.0% | 0.5 | 0.03205 | 0.00827 | 0.0% |
| cohort/rq1/two_way:fallback | 94.0% | 0.5 | 0.03202 | 0.00826 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 97.0% | 0.4 | 0.03640 |  |  |
| cohort/rq1/pigeonhole:fallback | 97.2% | 0.4 | 0.03644 |  |  |
| cohort/rq2/game_bootstrap | 74.0% | 1.0 | 0.00939 | 0.00240 |  |
| cohort/rq2/two_way | 94.0% | 0.5 | 0.01574 | 0.00408 | 0.0% |
| cohort/rq2/pigeonhole | 97.2% | 0.4 | 0.01827 |  |  |
| in_population/rq1/game_bootstrap | 94.2% | 0.5 | 0.02193 | 0.00562 |  |
| in_population/rq1/two_way:estimated | 96.5% | 0.4 | 0.02489 | 0.00637 | 0.0% |
| in_population/rq1/two_way:fallback | 96.6% | 0.4 | 0.02490 | 0.00637 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.6% | 0.1 | 0.03099 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.4% | 0.2 | 0.03100 |  |  |
| in_population/rq2/game_bootstrap | 95.3% | 0.5 | 0.00965 | 0.00247 |  |
| in_population/rq2/two_way | 97.7% | 0.3 | 0.01154 | 0.00296 | 0.0% |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01517 |  |  |
| thousand/rq1/game_bootstrap | 72.2% | 1.0 | 0.00832 | 0.00213 |  |
| thousand/rq1/two_way:estimated | 94.9% | 0.5 | 0.01431 | 0.00368 | 0.0% |
| thousand/rq1/two_way:fallback | 94.9% | 0.5 | 0.01431 | 0.00368 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 97.0% | 0.4 | 0.01586 |  |  |
| thousand/rq1/pigeonhole:fallback | 97.0% | 0.4 | 0.01588 |  |  |
| thousand/rq2/game_bootstrap | 67.7% | 1.0 | 0.00367 | 0.00094 |  |
| thousand/rq2/two_way | 94.8% | 0.5 | 0.00727 | 0.00188 | 0.0% |
| thousand/rq2/pigeonhole | 97.3% | 0.4 | 0.00815 |  |  |
| cohort/rq1/two_way:chosen | 94.0% | 0.5 | 0.03203 | 0.00827 |  |
| cohort/rq1/pigeonhole:chosen | 97.0% | 0.4 | 0.03632 |  |  |
| in_population/rq1/two_way:chosen | 96.5% | 0.4 | 0.02489 | 0.00637 |  |
| in_population/rq1/pigeonhole:chosen | 99.6% | 0.1 | 0.03097 |  |  |
| thousand/rq1/two_way:chosen | 94.8% | 0.5 | 0.01430 | 0.00368 |  |
| thousand/rq1/pigeonhole:chosen | 96.9% | 0.4 | 0.01585 |  |  |

### trait-calls/rho0.05

2000 corpora; fallback shares in 6.2%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 87.5% | 0.7 | 0.02126 | 0.00545 |  |
| cohort/rq1/two_way:estimated | 94.2% | 0.5 | 0.02697 | 0.00693 | 0.0% |
| cohort/rq1/two_way:fallback | 94.2% | 0.5 | 0.02697 | 0.00693 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 97.4% | 0.4 | 0.03207 |  |  |
| cohort/rq1/pigeonhole:fallback | 97.8% | 0.3 | 0.03213 |  |  |
| cohort/rq2/game_bootstrap | 83.9% | 0.8 | 0.00932 | 0.00239 |  |
| cohort/rq2/two_way | 94.6% | 0.5 | 0.01272 | 0.00328 | 0.0% |
| cohort/rq2/pigeonhole | 98.0% | 0.3 | 0.01574 |  |  |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02183 | 0.00559 |  |
| in_population/rq1/two_way:estimated | 96.0% | 0.4 | 0.02333 | 0.00597 | 0.0% |
| in_population/rq1/two_way:fallback | 96.1% | 0.4 | 0.02333 | 0.00597 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.2% | 0.2 | 0.02960 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.3% | 0.2 | 0.02962 |  |  |
| in_population/rq2/game_bootstrap | 94.8% | 0.5 | 0.00956 | 0.00245 |  |
| in_population/rq2/two_way | 96.6% | 0.4 | 0.01051 | 0.00269 | 0.0% |
| in_population/rq2/pigeonhole | 99.3% | 0.2 | 0.01429 |  |  |
| thousand/rq1/game_bootstrap | 82.5% | 0.8 | 0.00828 | 0.00212 |  |
| thousand/rq1/two_way:estimated | 95.0% | 0.5 | 0.01153 | 0.00296 | 0.0% |
| thousand/rq1/two_way:fallback | 95.0% | 0.5 | 0.01154 | 0.00296 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 98.0% | 0.3 | 0.01341 |  |  |
| thousand/rq1/pigeonhole:fallback | 98.0% | 0.3 | 0.01343 |  |  |
| thousand/rq2/game_bootstrap | 79.1% | 0.9 | 0.00363 | 0.00093 |  |
| thousand/rq2/two_way | 94.4% | 0.5 | 0.00565 | 0.00145 | 0.0% |
| thousand/rq2/pigeonhole | 98.0% | 0.3 | 0.00674 |  |  |
| cohort/rq1/two_way:chosen | 94.2% | 0.5 | 0.02696 | 0.00693 |  |
| cohort/rq1/pigeonhole:chosen | 97.4% | 0.4 | 0.03205 |  |  |
| in_population/rq1/two_way:chosen | 96.0% | 0.4 | 0.02332 | 0.00597 |  |
| in_population/rq1/pigeonhole:chosen | 99.2% | 0.2 | 0.02959 |  |  |
| thousand/rq1/two_way:chosen | 95.1% | 0.5 | 0.01153 | 0.00296 |  |
| thousand/rq1/pigeonhole:chosen | 98.0% | 0.3 | 0.01341 |  |  |

### trait-calls/rho0.1

2000 corpora; fallback shares in 8.3%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 80.0% | 0.9 | 0.02154 | 0.00552 |  |
| cohort/rq1/two_way:estimated | 94.0% | 0.5 | 0.03222 | 0.00832 | 0.0% |
| cohort/rq1/two_way:fallback | 94.0% | 0.5 | 0.03219 | 0.00831 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 97.0% | 0.4 | 0.03686 |  |  |
| cohort/rq1/pigeonhole:fallback | 97.2% | 0.4 | 0.03683 |  |  |
| cohort/rq2/game_bootstrap | 74.5% | 1.0 | 0.00947 | 0.00243 |  |
| cohort/rq2/two_way | 94.1% | 0.5 | 0.01579 | 0.00409 | 0.0% |
| cohort/rq2/pigeonhole | 97.3% | 0.4 | 0.01840 |  |  |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02215 | 0.00567 |  |
| in_population/rq1/two_way:estimated | 96.8% | 0.4 | 0.02510 | 0.00642 | 0.0% |
| in_population/rq1/two_way:fallback | 96.8% | 0.4 | 0.02510 | 0.00642 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.5% | 0.2 | 0.03148 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.5% | 0.2 | 0.03148 |  |  |
| in_population/rq2/game_bootstrap | 94.5% | 0.5 | 0.00974 | 0.00249 |  |
| in_population/rq2/two_way | 97.8% | 0.3 | 0.01161 | 0.00297 | 0.0% |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01534 |  |  |
| thousand/rq1/game_bootstrap | 72.5% | 1.0 | 0.00841 | 0.00215 |  |
| thousand/rq1/two_way:estimated | 94.6% | 0.5 | 0.01435 | 0.00369 | 0.0% |
| thousand/rq1/two_way:fallback | 94.5% | 0.5 | 0.01435 | 0.00369 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 97.0% | 0.4 | 0.01599 |  |  |
| thousand/rq1/pigeonhole:fallback | 96.9% | 0.4 | 0.01600 |  |  |
| thousand/rq2/game_bootstrap | 67.3% | 1.0 | 0.00370 | 0.00095 |  |
| thousand/rq2/two_way | 95.0% | 0.5 | 0.00729 | 0.00188 | 0.0% |
| thousand/rq2/pigeonhole | 97.3% | 0.4 | 0.00820 |  |  |
| cohort/rq1/two_way:chosen | 94.0% | 0.5 | 0.03220 | 0.00832 |  |
| cohort/rq1/pigeonhole:chosen | 97.0% | 0.4 | 0.03677 |  |  |
| in_population/rq1/two_way:chosen | 96.8% | 0.4 | 0.02509 | 0.00642 |  |
| in_population/rq1/pigeonhole:chosen | 99.5% | 0.2 | 0.03144 |  |  |
| thousand/rq1/two_way:chosen | 94.5% | 0.5 | 0.01434 | 0.00369 |  |
| thousand/rq1/pigeonhole:chosen | 97.0% | 0.4 | 0.01598 |  |  |

### carry/rho0.05

2000 corpora; fallback shares in 8.1%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 78.8% | 0.9 | 0.02133 | 0.00547 |  |
| cohort/rq1/two_way:estimated | 87.6% | 0.7 | 0.02668 | 0.00685 | 0.0% |
| cohort/rq1/two_way:fallback | 87.8% | 0.7 | 0.02666 | 0.00685 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 94.5% | 0.5 | 0.03172 |  |  |
| cohort/rq1/pigeonhole:fallback | 94.4% | 0.5 | 0.03180 |  |  |
| cohort/rq2/game_bootstrap | 83.8% | 0.8 | 0.00928 | 0.00238 |  |
| cohort/rq2/two_way | 94.5% | 0.5 | 0.01269 | 0.00327 | 0.0% |
| cohort/rq2/pigeonhole | 98.0% | 0.3 | 0.01567 |  |  |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02194 | 0.00562 |  |
| in_population/rq1/two_way:estimated | 95.9% | 0.4 | 0.02340 | 0.00599 | 0.0% |
| in_population/rq1/two_way:fallback | 95.9% | 0.4 | 0.02340 | 0.00599 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.0% | 0.2 | 0.02956 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.02958 |  |  |
| in_population/rq2/game_bootstrap | 95.1% | 0.5 | 0.00951 | 0.00244 |  |
| in_population/rq2/two_way | 96.8% | 0.4 | 0.01047 | 0.00268 | 0.0% |
| in_population/rq2/pigeonhole | 99.3% | 0.2 | 0.01421 |  |  |
| thousand/rq1/game_bootstrap | 71.2% | 1.0 | 0.00832 | 0.00213 |  |
| thousand/rq1/two_way:estimated | 86.1% | 0.8 | 0.01152 | 0.00295 | 0.0% |
| thousand/rq1/two_way:fallback | 86.0% | 0.8 | 0.01153 | 0.00295 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 92.1% | 0.6 | 0.01337 |  |  |
| thousand/rq1/pigeonhole:fallback | 92.0% | 0.6 | 0.01339 |  |  |
| thousand/rq2/game_bootstrap | 79.0% | 0.9 | 0.00362 | 0.00093 |  |
| thousand/rq2/two_way | 94.3% | 0.5 | 0.00564 | 0.00145 | 0.0% |
| thousand/rq2/pigeonhole | 98.0% | 0.3 | 0.00671 |  |  |
| cohort/rq1/two_way:chosen | 87.6% | 0.7 | 0.02667 | 0.00685 |  |
| cohort/rq1/pigeonhole:chosen | 94.6% | 0.5 | 0.03170 |  |  |
| in_population/rq1/two_way:chosen | 95.9% | 0.4 | 0.02340 | 0.00598 |  |
| in_population/rq1/pigeonhole:chosen | 99.0% | 0.2 | 0.02955 |  |  |
| thousand/rq1/two_way:chosen | 86.1% | 0.8 | 0.01151 | 0.00295 |  |
| thousand/rq1/pigeonhole:chosen | 92.2% | 0.6 | 0.01337 |  |  |

### carry/rho0.1

2000 corpora; fallback shares in 12.1%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 68.1% | 1.0 | 0.02169 | 0.00556 |  |
| cohort/rq1/two_way:estimated | 84.0% | 0.8 | 0.03175 | 0.00819 | 0.0% |
| cohort/rq1/two_way:fallback | 84.0% | 0.8 | 0.03167 | 0.00817 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 90.2% | 0.7 | 0.03626 |  |  |
| cohort/rq1/pigeonhole:fallback | 90.0% | 0.7 | 0.03623 |  |  |
| cohort/rq2/game_bootstrap | 73.9% | 1.0 | 0.00939 | 0.00240 |  |
| cohort/rq2/two_way | 94.0% | 0.5 | 0.01574 | 0.00408 | 0.0% |
| cohort/rq2/pigeonhole | 97.3% | 0.4 | 0.01827 |  |  |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02239 | 0.00573 |  |
| in_population/rq1/two_way:estimated | 96.5% | 0.4 | 0.02525 | 0.00646 | 0.0% |
| in_population/rq1/two_way:fallback | 96.5% | 0.4 | 0.02525 | 0.00646 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.3% | 0.2 | 0.03147 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.4% | 0.2 | 0.03141 |  |  |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00964 | 0.00247 |  |
| in_population/rq2/two_way | 97.7% | 0.3 | 0.01154 | 0.00296 | 0.0% |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01516 |  |  |
| thousand/rq1/game_bootstrap | 58.8% | 1.1 | 0.00849 | 0.00217 |  |
| thousand/rq1/two_way:estimated | 83.0% | 0.8 | 0.01432 | 0.00368 | 0.0% |
| thousand/rq1/two_way:fallback | 83.1% | 0.8 | 0.01432 | 0.00368 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 87.9% | 0.7 | 0.01594 |  |  |
| thousand/rq1/pigeonhole:fallback | 87.7% | 0.7 | 0.01593 |  |  |
| thousand/rq2/game_bootstrap | 68.0% | 1.0 | 0.00367 | 0.00094 |  |
| thousand/rq2/two_way | 94.9% | 0.5 | 0.00727 | 0.00188 | 0.0% |
| thousand/rq2/pigeonhole | 97.3% | 0.4 | 0.00815 |  |  |
| cohort/rq1/two_way:chosen | 84.0% | 0.8 | 0.03170 | 0.00818 |  |
| cohort/rq1/pigeonhole:chosen | 90.2% | 0.7 | 0.03615 |  |  |
| in_population/rq1/two_way:chosen | 96.5% | 0.4 | 0.02524 | 0.00646 |  |
| in_population/rq1/pigeonhole:chosen | 99.3% | 0.2 | 0.03138 |  |  |
| thousand/rq1/two_way:chosen | 83.0% | 0.8 | 0.01432 | 0.00368 |  |
| thousand/rq1/pigeonhole:chosen | 87.8% | 0.7 | 0.01591 |  |  |

### mix/rho0.0

2000 corpora; fallback shares in 6.0%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 94.2% | 0.5 | 0.02190 | 0.00563 |  |
| cohort/rq1/two_way:estimated | 94.0% | 0.5 | 0.02191 | 0.00562 | 0.0% |
| cohort/rq1/two_way:fallback | 94.2% | 0.5 | 0.02199 | 0.00564 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 98.8% | 0.2 | 0.02818 |  |  |
| cohort/rq1/pigeonhole:fallback | 98.8% | 0.2 | 0.02812 |  |  |
| cohort/rq2/game_bootstrap | 94.5% | 0.5 | 0.00925 | 0.00237 |  |
| cohort/rq2/two_way | 94.5% | 0.5 | 0.00908 | 0.00233 | 0.0% |
| cohort/rq2/pigeonhole | 99.4% | 0.2 | 0.01297 |  |  |
| in_population/rq1/game_bootstrap | 95.0% | 0.5 | 0.02244 | 0.00575 |  |
| in_population/rq1/two_way:estimated | 95.1% | 0.5 | 0.02248 | 0.00575 | 0.0% |
| in_population/rq1/two_way:fallback | 95.2% | 0.5 | 0.02248 | 0.00575 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 98.9% | 0.2 | 0.02876 |  |  |
| in_population/rq1/pigeonhole:fallback | 98.8% | 0.2 | 0.02876 |  |  |
| in_population/rq2/game_bootstrap | 95.3% | 0.5 | 0.00946 | 0.00243 |  |
| in_population/rq2/two_way | 94.8% | 0.5 | 0.00947 | 0.00242 | 0.0% |
| in_population/rq2/pigeonhole | 99.4% | 0.2 | 0.01343 |  |  |
| thousand/rq1/game_bootstrap | 95.2% | 0.5 | 0.00850 | 0.00218 |  |
| thousand/rq1/two_way:estimated | 95.3% | 0.5 | 0.00856 | 0.00219 | 0.0% |
| thousand/rq1/two_way:fallback | 95.7% | 0.5 | 0.00856 | 0.00218 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 99.1% | 0.2 | 0.01093 |  |  |
| thousand/rq1/pigeonhole:fallback | 99.0% | 0.2 | 0.01093 |  |  |
| thousand/rq2/game_bootstrap | 94.2% | 0.5 | 0.00361 | 0.00092 |  |
| thousand/rq2/two_way | 94.2% | 0.5 | 0.00360 | 0.00092 | 0.0% |
| thousand/rq2/pigeonhole | 99.5% | 0.2 | 0.00512 |  |  |
| cohort/rq1/two_way:chosen | 94.0% | 0.5 | 0.02189 | 0.00562 |  |
| cohort/rq1/pigeonhole:chosen | 98.8% | 0.2 | 0.02813 |  |  |
| in_population/rq1/two_way:chosen | 95.1% | 0.5 | 0.02247 | 0.00575 |  |
| in_population/rq1/pigeonhole:chosen | 98.9% | 0.2 | 0.02874 |  |  |
| thousand/rq1/two_way:chosen | 95.3% | 0.5 | 0.00854 | 0.00218 |  |
| thousand/rq1/pigeonhole:chosen | 99.1% | 0.2 | 0.01091 |  |  |

### shift-proportional/rho0.0

2000 corpora; fallback shares in 4.2%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 95.3% | 0.5 | 0.02101 | 0.00538 |  |
| cohort/rq1/two_way:estimated | 95.1% | 0.5 | 0.02108 | 0.00539 | 0.0% |
| cohort/rq1/two_way:fallback | 95.1% | 0.5 | 0.02112 | 0.00541 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 98.6% | 0.3 | 0.02700 |  |  |
| cohort/rq1/pigeonhole:fallback | 98.6% | 0.3 | 0.02713 |  |  |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00919 | 0.00235 |  |
| cohort/rq2/two_way | 94.2% | 0.5 | 0.00906 | 0.00232 | 0.0% |
| cohort/rq2/pigeonhole | 99.2% | 0.2 | 0.01283 |  |  |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02153 | 0.00552 |  |
| in_population/rq1/two_way:estimated | 94.5% | 0.5 | 0.02160 | 0.00552 | 0.0% |
| in_population/rq1/two_way:fallback | 94.3% | 0.5 | 0.02160 | 0.00553 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 98.8% | 0.2 | 0.02781 |  |  |
| in_population/rq1/pigeonhole:fallback | 98.5% | 0.3 | 0.02785 |  |  |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00939 | 0.00241 |  |
| in_population/rq2/two_way | 95.0% | 0.5 | 0.00940 | 0.00240 | 0.0% |
| in_population/rq2/pigeonhole | 99.2% | 0.2 | 0.01326 |  |  |
| thousand/rq1/game_bootstrap | 95.7% | 0.5 | 0.00817 | 0.00209 |  |
| thousand/rq1/two_way:estimated | 95.8% | 0.4 | 0.00820 | 0.00209 | 0.0% |
| thousand/rq1/two_way:fallback | 95.9% | 0.4 | 0.00821 | 0.00210 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 99.1% | 0.2 | 0.01055 |  |  |
| thousand/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.01057 |  |  |
| thousand/rq2/game_bootstrap | 94.2% | 0.5 | 0.00357 | 0.00091 |  |
| thousand/rq2/two_way | 93.7% | 0.5 | 0.00357 | 0.00091 | 0.0% |
| thousand/rq2/pigeonhole | 99.5% | 0.2 | 0.00505 |  |  |
| cohort/rq1/two_way:chosen | 95.2% | 0.5 | 0.02106 | 0.00539 |  |
| cohort/rq1/pigeonhole:chosen | 98.6% | 0.3 | 0.02698 |  |  |
| in_population/rq1/two_way:chosen | 94.4% | 0.5 | 0.02160 | 0.00552 |  |
| in_population/rq1/pigeonhole:chosen | 98.8% | 0.2 | 0.02780 |  |  |
| thousand/rq1/two_way:chosen | 95.8% | 0.5 | 0.00819 | 0.00209 |  |
| thousand/rq1/pigeonhole:chosen | 99.1% | 0.2 | 0.01054 |  |  |

### shift-by-kind/rho0.0

2000 corpora; fallback shares in 4.2%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 95.3% | 0.5 | 0.02101 | 0.00538 |  |
| cohort/rq1/two_way:estimated | 95.2% | 0.5 | 0.02108 | 0.00539 | 0.0% |
| cohort/rq1/two_way:fallback | 95.1% | 0.5 | 0.02112 | 0.00541 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 98.6% | 0.3 | 0.02700 |  |  |
| cohort/rq1/pigeonhole:fallback | 98.6% | 0.3 | 0.02713 |  |  |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00919 | 0.00235 |  |
| cohort/rq2/two_way | 94.2% | 0.5 | 0.00906 | 0.00232 | 0.0% |
| cohort/rq2/pigeonhole | 99.2% | 0.2 | 0.01283 |  |  |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02153 | 0.00552 |  |
| in_population/rq1/two_way:estimated | 94.5% | 0.5 | 0.02160 | 0.00552 | 0.0% |
| in_population/rq1/two_way:fallback | 94.3% | 0.5 | 0.02160 | 0.00553 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 98.8% | 0.2 | 0.02781 |  |  |
| in_population/rq1/pigeonhole:fallback | 98.5% | 0.3 | 0.02785 |  |  |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00939 | 0.00241 |  |
| in_population/rq2/two_way | 95.0% | 0.5 | 0.00940 | 0.00240 | 0.0% |
| in_population/rq2/pigeonhole | 99.2% | 0.2 | 0.01326 |  |  |
| thousand/rq1/game_bootstrap | 95.7% | 0.5 | 0.00817 | 0.00209 |  |
| thousand/rq1/two_way:estimated | 95.8% | 0.4 | 0.00820 | 0.00209 | 0.0% |
| thousand/rq1/two_way:fallback | 95.9% | 0.4 | 0.00821 | 0.00210 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 99.1% | 0.2 | 0.01055 |  |  |
| thousand/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.01057 |  |  |
| thousand/rq2/game_bootstrap | 94.2% | 0.5 | 0.00357 | 0.00091 |  |
| thousand/rq2/two_way | 93.7% | 0.5 | 0.00357 | 0.00091 | 0.0% |
| thousand/rq2/pigeonhole | 99.5% | 0.2 | 0.00505 |  |  |
| cohort/rq1/two_way:chosen | 95.2% | 0.5 | 0.02105 | 0.00539 |  |
| cohort/rq1/pigeonhole:chosen | 98.6% | 0.3 | 0.02698 |  |  |
| in_population/rq1/two_way:chosen | 94.4% | 0.5 | 0.02160 | 0.00552 |  |
| in_population/rq1/pigeonhole:chosen | 98.8% | 0.2 | 0.02780 |  |  |
| thousand/rq1/two_way:chosen | 95.8% | 0.5 | 0.00819 | 0.00209 |  |
| thousand/rq1/pigeonhole:chosen | 99.1% | 0.2 | 0.01054 |  |  |

### fresh/rho0.2

2000 corpora; fallback shares in 7.2%; distinct players: cohort 900, in_population 858, thousand 6000.

| Cell | Coverage | MC SE | Mean width | RMS SE | V < 0 |
|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 95.1% | 0.5 | 0.02193 | 0.00562 |  |
| cohort/rq1/two_way:estimated | 95.5% | 0.5 | 0.02206 | 0.00564 | 0.0% |
| cohort/rq1/two_way:fallback | 95.5% | 0.5 | 0.02206 | 0.00564 | 0.0% |
| cohort/rq1/pigeonhole:estimated | 99.2% | 0.2 | 0.02928 |  |  |
| cohort/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.02928 |  |  |
| cohort/rq2/game_bootstrap | 94.9% | 0.5 | 0.00975 | 0.00250 |  |
| cohort/rq2/two_way | 95.2% | 0.5 | 0.00981 | 0.00251 | 0.0% |
| cohort/rq2/pigeonhole | 99.6% | 0.1 | 0.01421 |  |  |
| in_population/rq1/game_bootstrap | 95.2% | 0.5 | 0.02241 | 0.00574 |  |
| in_population/rq1/two_way:estimated | 95.2% | 0.5 | 0.02255 | 0.00576 | 0.0% |
| in_population/rq1/two_way:fallback | 95.2% | 0.5 | 0.02255 | 0.00576 | 0.0% |
| in_population/rq1/pigeonhole:estimated | 99.1% | 0.2 | 0.02994 |  |  |
| in_population/rq1/pigeonhole:fallback | 99.0% | 0.2 | 0.02995 |  |  |
| in_population/rq2/game_bootstrap | 95.6% | 0.5 | 0.01000 | 0.00256 |  |
| in_population/rq2/two_way | 95.7% | 0.5 | 0.01006 | 0.00257 | 0.0% |
| in_population/rq2/pigeonhole | 99.7% | 0.1 | 0.01456 |  |  |
| thousand/rq1/game_bootstrap | 94.6% | 0.5 | 0.00852 | 0.00218 |  |
| thousand/rq1/two_way:estimated | 94.8% | 0.5 | 0.00854 | 0.00218 | 0.0% |
| thousand/rq1/two_way:fallback | 94.8% | 0.5 | 0.00854 | 0.00218 | 0.0% |
| thousand/rq1/pigeonhole:estimated | 99.2% | 0.2 | 0.01136 |  |  |
| thousand/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.01136 |  |  |
| thousand/rq2/game_bootstrap | 93.9% | 0.5 | 0.00380 | 0.00097 |  |
| thousand/rq2/two_way | 94.1% | 0.5 | 0.00381 | 0.00097 | 0.0% |
| thousand/rq2/pigeonhole | 99.5% | 0.2 | 0.00553 |  |  |
| cohort/rq1/two_way:chosen | 95.5% | 0.5 | 0.02206 | 0.00564 |  |
| cohort/rq1/pigeonhole:chosen | 99.2% | 0.2 | 0.02928 |  |  |
| in_population/rq1/two_way:chosen | 95.2% | 0.5 | 0.02255 | 0.00576 |  |
| in_population/rq1/pigeonhole:chosen | 99.1% | 0.2 | 0.02995 |  |  |
| thousand/rq1/two_way:chosen | 94.8% | 0.5 | 0.00854 | 0.00218 |  |
| thousand/rq1/pigeonhole:chosen | 99.2% | 0.2 | 0.01136 |  |  |
