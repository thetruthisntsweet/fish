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

Cohort, RQ1, no lasting traits: the cohort's gain a third above the validation split's, in every kind of event (proportional) or in asks only (by kind). Two-way coverage by kind minus proportional, on paired corpora; b and c count the corpora covered only by kind and only proportional.

### Calibration: plausible

Kind factors (1.2, -0.5, 0.3): calls negative, as a successful call takes cards out of the hidden set; every player has the same mix of events. Asks carry 101.4% of the expected gain.

| Run | Setting | Cohort truth, RQ1 | Fallback shares used |
|---|---|---|---|
| proportional | shift-proportional/rho0.0 | 0.02667 | 4.2% |
| by kind | shift-by-kind/rho0.0 | 0.02676 | 4.2% |

The truths differ by 0.3%, so a shift confined to asks is nearly proportional here, and the comparison below cannot tell the shares apart.

| Shares | Coverage, proportional | Coverage, by kind | Difference | SE | b | c | Lower by more than 2 SE? |
|---|---|---|---|---|---|---|---|
| two-way, estimated shares | 95.1% | 95.2% | +0.05 pts | 0.05 pts | 1 | 0 | no |
| two-way, fallback shares | 95.1% | 95.1% | +0.00 pts | 0.00 pts | 0 | 0 | no |
| pigeonhole (fallback shares; not part of the rule) | 98.6% | 98.6% | +0.00 pts | 0.00 pts | 0 | 0 | no |

Use: **estimated**, though only because the two runs barely differ here.

### Calibration: stress

Kind factors (0.6, 6.5, 6.5): calls and choices carry about half the expected gain, at the plausible calibration's total gain and observation sizes; players lean toward or away from asks (mix 1.0). Asks carry 50.5% of the expected gain.

| Run | Setting | Cohort truth, RQ1 | Fallback shares used |
|---|---|---|---|
| proportional | stress/shift-proportional/rho0.0 | 0.02667 | 6.7% |
| by kind | stress/shift-by-kind/rho0.0 | 0.02337 | 6.7% |

The truths differ by 12.4%.

| Shares | Coverage, proportional | Coverage, by kind | Difference | SE | b | c | Lower by more than 2 SE? |
|---|---|---|---|---|---|---|---|
| two-way, estimated shares | 95.2% | 95.0% | -0.25 pts | 0.15 pts | 2 | 7 | no |
| two-way, fallback shares | 97.7% | 97.0% | -0.70 pts | 0.19 pts | 0 | 14 | yes |
| pigeonhole (fallback shares; not part of the rule) | 99.4% | 99.2% | -0.25 pts | 0.11 pts | 0 | 5 | yes |

The fallback shares fail the rule: their two-way coverage drops 0.70 points against their own proportional run, from 97.7% to 97.0%. The cascade does not reach them, since the estimated shares pass.

Use: **estimated**.

## Checks of the simulation (item 6)

```
rho0_game_bootstrap: {'cohort/rq1/game_bootstrap': 0.9535, 'cohort/rq2/game_bootstrap': 0.9475, 'in_population/rq1/game_bootstrap': 0.943, 'in_population/rq2/game_bootstrap': 0.952, 'thousand/rq1/game_bootstrap': 0.9565, 'thousand/rq2/game_bootstrap': 0.942}
rho0_variance_ratio: {'cohort/rq1': 0.9993992964270296, 'cohort/rq2': 0.9727293026818375, 'in_population/rq1': 1.002305312777076, 'in_population/rq2': 0.9991137903018937, 'thousand/rq1': 1.0030053380320019, 'thousand/rq2': 0.9939502987661951}
pilot_se_ratio: {'rq1': 1.0776497541454129, 'rq2': 1.063205643213359}
fresh_game_bootstrap: {'cohort/rq1/game_bootstrap': 0.951, 'cohort/rq2/game_bootstrap': 0.949, 'in_population/rq1/game_bootstrap': 0.9515, 'in_population/rq2/game_bootstrap': 0.956, 'thousand/rq1/game_bootstrap': 0.946, 'thousand/rq2/game_bootstrap': 0.939}
cohort_worse_than_in_population: {'rq1': (0.8, 0.9435), 'rq2': (0.739, 0.9515)}
pigeonhole_cancelled_max: 0.28564282141070535
mix_width_estimated_over_fallback: {'cohort': 0.9964921758000199, 'in_population': 0.9999124293184253, 'thousand': 1.0000631873008041}
mix_pigeonhole_width_estimated_over_fallback: {'cohort': 1.0022078752773589, 'in_population': 1.0001548628046297, 'thousand': 0.9998761487058269}
stress_mix_width_estimated_over_fallback: {'cohort': 0.8893823567629713, 'in_population': 0.9631597937010999, 'thousand': 0.8273096023445746}
stress_mix_pigeonhole_width_estimated_over_fallback: {'cohort': 0.923968140909079, 'in_population': 0.9558606089070179, 'thousand': 0.8673615598826282}
```

## The cohort's equivalence rule (Research Questions §6)

Cohort, RQ1: the share of corpora in which a true gain of zero passes, both 90% intervals inside +-0.014 bits per card. The estimate's error is shifted to a true gain of zero. The two-way 90% interval is exact from its standard error; the game bootstrap's and the pigeonhole's are taken as normal from their standard deviations of resampled ratios.

| Setting | Game-level interval alone | With the two-way interval | With the pigeonhole interval |
|---|---|---|---|
| central/p0.5/rho0.0 | 66.7% | 65.8% | 37.1% |
| central/p0.5/rho0.02 | 62.5% | 55.1% | 26.8% |
| central/p0.5/rho0.05 | 56.7% | 39.1% | 13.7% |
| central/p0.5/rho0.1 | 49.8% | 18.3% | 3.5% |
| central/p0.5/rho0.2 | 40.5% | 1.7% | 0.0% |
| central/p1.0/rho0.0 | 66.7% | 65.2% | 36.6% |
| central/p1.0/rho0.02 | 60.4% | 49.8% | 23.2% |
| central/p1.0/rho0.05 | 55.0% | 31.2% | 10.0% |
| central/p1.0/rho0.1 | 46.2% | 11.1% | 2.1% |
| central/p1.0/rho0.2 | 35.7% | 0.8% | 0.0% |
| central/p1.5/rho0.0 | 66.7% | 65.0% | 36.2% |
| central/p1.5/rho0.02 | 58.4% | 44.8% | 19.8% |
| central/p1.5/rho0.05 | 51.0% | 23.8% | 6.4% |
| central/p1.5/rho0.1 | 41.4% | 7.2% | 0.9% |
| central/p1.5/rho0.2 | 31.8% | 0.4% | 0.0% |
| central/p2.5/rho0.0 | 66.7% | 65.2% | 35.4% |
| central/p2.5/rho0.02 | 56.0% | 37.9% | 14.7% |
| central/p2.5/rho0.05 | 46.2% | 15.9% | 3.5% |
| central/p2.5/rho0.1 | 37.6% | 3.6% | 0.4% |
| central/p2.5/rho0.2 | 25.8% | 0.3% | 0.1% |

## The fallback shares, corpus by corpus

The chosen two-way interval's coverage where each corpus's validation split chose the fallback shares and where it did not, and the estimated shares' coverage in the same fallback corpora: a difference between the last two is the share method's; a difference between the first and the third is the corpora's.

| Setting | Cell | Fallback corpora | Coverage there | Estimated shares there | Other corpora | Coverage there |
|---|---|---|---|---|---|---|
| central/p1.0/rho0.1 | cohort/rq1/two_way:chosen | 161 | 97.5% | 97.5% | 1839 | 93.8% |
| central/p1.0/rho0.1 | in_population/rq1/two_way:chosen | 161 | 98.1% | 98.1% | 1839 | 96.4% |
| central/p1.0/rho0.1 | thousand/rq1/two_way:chosen | 161 | 90.1% | 90.1% | 1839 | 95.3% |
| central/p1.0/rho0.2 | cohort/rq1/two_way:chosen | 242 | 97.1% | 97.1% | 1758 | 93.6% |
| central/p1.0/rho0.2 | in_population/rq1/two_way:chosen | 242 | 99.2% | 99.2% | 1758 | 98.1% |
| central/p1.0/rho0.2 | thousand/rq1/two_way:chosen | 242 | 88.4% | 88.8% | 1758 | 95.2% |
| central/p1.5/rho0.2 | cohort/rq1/two_way:chosen | 340 | 94.1% | 94.7% | 1660 | 92.8% |
| central/p1.5/rho0.2 | in_population/rq1/two_way:chosen | 340 | 99.4% | 99.4% | 1660 | 99.0% |
| central/p1.5/rho0.2 | thousand/rq1/two_way:chosen | 340 | 89.1% | 89.1% | 1660 | 93.5% |
| central/p2.5/rho0.2 | cohort/rq1/two_way:chosen | 486 | 92.2% | 93.6% | 1514 | 91.5% |
| central/p2.5/rho0.2 | in_population/rq1/two_way:chosen | 486 | 100.0% | 100.0% | 1514 | 99.8% |
| central/p2.5/rho0.2 | thousand/rq1/two_way:chosen | 486 | 85.2% | 85.8% | 1514 | 91.5% |
| informative/k0.6/rho0.1 | cohort/rq1/two_way:chosen | 0 | n/a | n/a | 2000 | 87.6% |
| informative/k0.6/rho0.1 | in_population/rq1/two_way:chosen | 0 | n/a | n/a | 2000 | 98.0% |
| informative/k0.6/rho0.1 | thousand/rq1/two_way:chosen | 0 | n/a | n/a | 2000 | 88.5% |
| carry/rho0.1 | cohort/rq1/two_way:chosen | 242 | 89.7% | 89.3% | 1758 | 83.3% |
| carry/rho0.1 | in_population/rq1/two_way:chosen | 242 | 97.9% | 97.9% | 1758 | 96.4% |
| carry/rho0.1 | thousand/rq1/two_way:chosen | 242 | 72.7% | 72.7% | 1758 | 84.5% |
| stress/mix/rho0.0 | cohort/rq1/two_way:chosen | 133 | 97.0% | 95.5% | 1867 | 95.1% |
| stress/mix/rho0.0 | in_population/rq1/two_way:chosen | 133 | 97.7% | 97.7% | 1867 | 94.4% |
| stress/mix/rho0.0 | thousand/rq1/two_way:chosen | 133 | 97.7% | 94.7% | 1867 | 94.9% |

## Where the crossed intervals lose coverage

Whether an interval is narrow where the error is large: the correlation of its standard error with the absolute error, and its coverage in the quarter of corpora with the smallest standard errors against the other three quarters.

| Setting | Cell | corr(SE, abs error) | Coverage, smallest-SE quarter | Coverage, rest |
|---|---|---|---|---|
| central/p1.0/rho0.1 | cohort/rq1/two_way:chosen | +0.07 | 91.6% | 94.9% |
| central/p1.0/rho0.1 | cohort/rq1/pigeonhole:fallback | +0.07 | 97.0% | 97.3% |
| central/p1.0/rho0.1 | cohort/rq2/two_way | +0.11 | 90.6% | 95.1% |
| central/p1.0/rho0.1 | cohort/rq2/pigeonhole | +0.11 | 96.6% | 97.5% |
| central/p1.0/rho0.2 | cohort/rq1/two_way:chosen | +0.09 | 89.4% | 95.5% |
| central/p1.0/rho0.2 | cohort/rq1/pigeonhole:fallback | +0.09 | 94.4% | 97.4% |
| central/p1.0/rho0.2 | cohort/rq2/two_way | +0.12 | 88.8% | 95.0% |
| central/p1.0/rho0.2 | cohort/rq2/pigeonhole | +0.13 | 95.4% | 97.0% |
| central/p1.5/rho0.2 | cohort/rq1/two_way:chosen | +0.11 | 87.8% | 94.8% |
| central/p1.5/rho0.2 | cohort/rq1/pigeonhole:fallback | +0.11 | 92.6% | 96.7% |
| central/p1.5/rho0.2 | cohort/rq2/two_way | +0.13 | 86.2% | 93.9% |
| central/p1.5/rho0.2 | cohort/rq2/pigeonhole | +0.14 | 91.8% | 96.2% |
| central/p2.5/rho0.2 | cohort/rq1/two_way:chosen | +0.09 | 86.6% | 93.3% |
| central/p2.5/rho0.2 | cohort/rq1/pigeonhole:fallback | +0.09 | 90.0% | 95.9% |
| central/p2.5/rho0.2 | cohort/rq2/two_way | +0.10 | 81.6% | 92.9% |
| central/p2.5/rho0.2 | cohort/rq2/pigeonhole | +0.11 | 89.0% | 95.5% |
| informative/k0.6/rho0.1 | cohort/rq1/two_way:chosen | +0.17 | 74.2% | 92.1% |
| informative/k0.6/rho0.1 | cohort/rq1/pigeonhole:fallback | +0.24 | 79.8% | 96.2% |
| informative/k0.6/rho0.1 | cohort/rq2/two_way | +0.13 | 81.6% | 93.1% |
| informative/k0.6/rho0.1 | cohort/rq2/pigeonhole | +0.15 | 89.4% | 96.3% |
| carry/rho0.1 | cohort/rq1/two_way:chosen | +0.09 | 80.2% | 85.3% |
| carry/rho0.1 | cohort/rq1/pigeonhole:fallback | +0.08 | 88.8% | 90.5% |
| carry/rho0.1 | cohort/rq2/two_way | +0.11 | 90.6% | 95.1% |
| carry/rho0.1 | cohort/rq2/pigeonhole | +0.11 | 96.6% | 97.5% |
| stress/mix/rho0.0 | cohort/rq1/two_way:chosen | +0.26 | 92.0% | 96.3% |
| stress/mix/rho0.0 | cohort/rq1/pigeonhole:fallback | +0.26 | 98.8% | 99.3% |
| stress/mix/rho0.0 | cohort/rq2/two_way | +0.03 | 91.8% | 94.3% |
| stress/mix/rho0.0 | cohort/rq2/pigeonhole | +0.02 | 98.8% | 99.5% |

## Scores centred (item 6)

With no lasting traits, a cohort player's summed RQ1 score should not grow with the number of games they play. Slope of the summed score on games played, through the origin, as a fraction of a player observation's mean gain, with its standard error; noisy corpora, shares estimated on each corpus's own validation split. The fallback shares give every card-decision to the players while the simulated game-level observation carries some of the gain, so their scores drift down by construction: an artefact of the simulation, since a real game's opening gain is about zero.

| Setting | Corpora | Estimated shares | Fallback shares |
|---|---|---|---|
| central/p1.0/rho0.0 | 500 | -0.0069 (0.0093) | -0.1239 (0.0092) |
| shift-proportional/rho0.0 | 500 | -0.0070 (0.0071) | -0.1239 (0.0069) |
| shift-by-kind/rho0.0 | 500 | -0.0070 (0.0070) | -0.1239 (0.0069) |
| stress/shift-proportional/rho0.0 | 500 | -0.0162 (0.0092) | -0.0777 (0.0145) |
| stress/shift-by-kind/rho0.0 | 500 | -0.0135 (0.0103) | -0.0744 (0.0134) |

## Coverage by setting

MC SE is the Monte Carlo standard error of the coverage, in points. RMS SE is the root mean square of each interval's standard error. The pigeonhole bootstrap reweights the ratio; for RQ1 it uses the fallback shares, card-decision counts, so its denominators do not cancel (decided 9 December). Cancelled is the share of its resamples whose denominator keeps less than half the share of its mass, sum(w d) / sum(w |d|), that the observed one keeps, mean over corpora and the largest in any one: a check that should read zero wherever the pigeonhole bootstrap is used. Bias is the mean of estimate minus truth, with its Monte Carlo standard error in brackets, and RMSE the root mean square of it: they show whether coverage is lost to a shifted estimate or to an interval that is too narrow.

### central/p0.5/rho0.0

2000 corpora; fallback shares in 4.2%; distinct players: cohort 45, in_population 235, thousand 255.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 95.3% | 0.5 | 0.02101 | 0.00538 | -0.00002 (0.00012) | 0.00532 |  |  |
| cohort/rq1/two_way:estimated | 95.2% | 0.5 | 0.02111 | 0.00540 | -0.00002 (0.00012) | 0.00532 | 0.0% |  |
| cohort/rq1/two_way:fallback | 95.3% | 0.5 | 0.02112 | 0.00540 | -0.00002 (0.00012) | 0.00532 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 98.6% | 0.3 | 0.02703 | 0.00691 | -0.00002 (0.00012) | 0.00532 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00919 | 0.00235 | -0.00005 (0.00005) | 0.00235 |  |  |
| cohort/rq2/two_way | 94.1% | 0.5 | 0.00915 | 0.00234 | -0.00005 (0.00005) | 0.00235 | 0.0% |  |
| cohort/rq2/pigeonhole | 99.5% | 0.2 | 0.01288 | 0.00329 | -0.00005 (0.00005) | 0.00235 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02153 | 0.00552 | +0.00010 (0.00012) | 0.00540 |  |  |
| in_population/rq1/two_way:estimated | 94.5% | 0.5 | 0.02163 | 0.00553 | +0.00010 (0.00012) | 0.00540 | 0.0% |  |
| in_population/rq1/two_way:fallback | 94.5% | 0.5 | 0.02163 | 0.00553 | +0.00010 (0.00012) | 0.00540 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 98.9% | 0.2 | 0.02784 | 0.00712 | +0.00010 (0.00012) | 0.00540 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00939 | 0.00241 | -0.00001 (0.00005) | 0.00239 |  |  |
| in_population/rq2/two_way | 95.0% | 0.5 | 0.00943 | 0.00241 | -0.00001 (0.00005) | 0.00239 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.4% | 0.2 | 0.01327 | 0.00339 | -0.00001 (0.00005) | 0.00239 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 95.7% | 0.5 | 0.00817 | 0.00209 | +0.00004 (0.00005) | 0.00205 |  |  |
| thousand/rq1/two_way:estimated | 95.8% | 0.4 | 0.00820 | 0.00209 | +0.00004 (0.00005) | 0.00205 | 0.0% |  |
| thousand/rq1/two_way:fallback | 95.8% | 0.5 | 0.00820 | 0.00209 | +0.00004 (0.00005) | 0.00205 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.01054 | 0.00270 | +0.00004 (0.00005) | 0.00205 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 94.2% | 0.5 | 0.00357 | 0.00091 | -0.00000 (0.00002) | 0.00094 |  |  |
| thousand/rq2/two_way | 94.2% | 0.5 | 0.00358 | 0.00091 | -0.00000 (0.00002) | 0.00094 | 0.0% |  |
| thousand/rq2/pigeonhole | 99.4% | 0.2 | 0.00505 | 0.00129 | -0.00000 (0.00002) | 0.00094 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 95.2% | 0.5 | 0.02110 | 0.00540 | -0.00002 (0.00012) | 0.00532 |  |  |
| in_population/rq1/two_way:chosen | 94.5% | 0.5 | 0.02163 | 0.00553 | +0.00010 (0.00012) | 0.00540 |  |  |
| thousand/rq1/two_way:chosen | 95.8% | 0.4 | 0.00820 | 0.00209 | +0.00004 (0.00005) | 0.00205 |  |  |

### central/p0.5/rho0.02

2000 corpora; fallback shares in 5.0%; distinct players: cohort 45, in_population 235, thousand 255.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 92.7% | 0.6 | 0.02107 | 0.00540 | -0.00002 (0.00013) | 0.00579 |  |  |
| cohort/rq1/two_way:estimated | 94.8% | 0.5 | 0.02279 | 0.00583 | -0.00002 (0.00013) | 0.00579 | 0.0% |  |
| cohort/rq1/two_way:fallback | 95.0% | 0.5 | 0.02280 | 0.00584 | -0.00002 (0.00013) | 0.00579 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 98.2% | 0.3 | 0.02841 | 0.00727 | -0.00002 (0.00013) | 0.00579 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 91.8% | 0.6 | 0.00923 | 0.00236 | -0.00005 (0.00006) | 0.00262 |  |  |
| cohort/rq2/two_way | 94.5% | 0.5 | 0.01024 | 0.00262 | -0.00005 (0.00006) | 0.00262 | 0.0% |  |
| cohort/rq2/pigeonhole | 99.0% | 0.2 | 0.01371 | 0.00351 | -0.00005 (0.00006) | 0.00262 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02161 | 0.00554 | +0.00009 (0.00012) | 0.00544 |  |  |
| in_population/rq1/two_way:estimated | 95.0% | 0.5 | 0.02201 | 0.00563 | +0.00009 (0.00012) | 0.00544 | 0.0% |  |
| in_population/rq1/two_way:fallback | 95.0% | 0.5 | 0.02202 | 0.00563 | +0.00009 (0.00012) | 0.00544 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 98.9% | 0.2 | 0.02825 | 0.00722 | +0.00009 (0.00012) | 0.00544 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.3% | 0.5 | 0.00944 | 0.00242 | -0.00001 (0.00005) | 0.00241 |  |  |
| in_population/rq2/two_way | 95.7% | 0.5 | 0.00968 | 0.00247 | -0.00001 (0.00005) | 0.00241 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.3% | 0.2 | 0.01352 | 0.00346 | -0.00001 (0.00005) | 0.00241 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 93.0% | 0.6 | 0.00820 | 0.00210 | +0.00006 (0.00005) | 0.00228 |  |  |
| thousand/rq1/two_way:estimated | 95.6% | 0.5 | 0.00901 | 0.00230 | +0.00006 (0.00005) | 0.00228 | 0.0% |  |
| thousand/rq1/two_way:fallback | 95.6% | 0.5 | 0.00901 | 0.00230 | +0.00006 (0.00005) | 0.00228 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 99.0% | 0.2 | 0.01122 | 0.00287 | +0.00006 (0.00005) | 0.00228 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 91.4% | 0.6 | 0.00359 | 0.00092 | +0.00000 (0.00002) | 0.00105 |  |  |
| thousand/rq2/two_way | 95.0% | 0.5 | 0.00410 | 0.00105 | +0.00000 (0.00002) | 0.00105 | 0.0% |  |
| thousand/rq2/pigeonhole | 98.9% | 0.2 | 0.00545 | 0.00139 | +0.00000 (0.00002) | 0.00105 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.8% | 0.5 | 0.02278 | 0.00583 | -0.00002 (0.00013) | 0.00579 |  |  |
| in_population/rq1/two_way:chosen | 95.0% | 0.5 | 0.02201 | 0.00563 | +0.00009 (0.00012) | 0.00544 |  |  |
| thousand/rq1/two_way:chosen | 95.5% | 0.5 | 0.00900 | 0.00230 | +0.00006 (0.00005) | 0.00228 |  |  |

### central/p0.5/rho0.05

2000 corpora; fallback shares in 5.9%; distinct players: cohort 45, in_population 235, thousand 255.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 89.8% | 0.7 | 0.02117 | 0.00543 | -0.00001 (0.00014) | 0.00644 |  |  |
| cohort/rq1/two_way:estimated | 94.5% | 0.5 | 0.02523 | 0.00646 | -0.00001 (0.00014) | 0.00644 | 0.0% |  |
| cohort/rq1/two_way:fallback | 94.6% | 0.5 | 0.02524 | 0.00646 | -0.00001 (0.00014) | 0.00644 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 98.0% | 0.3 | 0.03049 | 0.00780 | -0.00001 (0.00014) | 0.00644 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 87.7% | 0.7 | 0.00929 | 0.00238 | -0.00004 (0.00007) | 0.00303 |  |  |
| cohort/rq2/two_way | 94.7% | 0.5 | 0.01176 | 0.00302 | -0.00004 (0.00007) | 0.00303 | 0.0% |  |
| cohort/rq2/pigeonhole | 98.4% | 0.3 | 0.01494 | 0.00382 | -0.00004 (0.00007) | 0.00303 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02173 | 0.00557 | +0.00008 (0.00012) | 0.00548 |  |  |
| in_population/rq1/two_way:estimated | 95.6% | 0.5 | 0.02261 | 0.00578 | +0.00008 (0.00012) | 0.00548 | 0.0% |  |
| in_population/rq1/two_way:fallback | 95.6% | 0.5 | 0.02261 | 0.00578 | +0.00008 (0.00012) | 0.00548 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.02890 | 0.00739 | +0.00008 (0.00012) | 0.00548 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00952 | 0.00244 | -0.00000 (0.00005) | 0.00244 |  |  |
| in_population/rq2/two_way | 96.2% | 0.4 | 0.01006 | 0.00257 | -0.00000 (0.00005) | 0.00244 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.4% | 0.2 | 0.01390 | 0.00355 | -0.00000 (0.00005) | 0.00244 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 88.7% | 0.7 | 0.00824 | 0.00211 | +0.00007 (0.00006) | 0.00259 |  |  |
| thousand/rq1/two_way:estimated | 95.0% | 0.5 | 0.01015 | 0.00259 | +0.00007 (0.00006) | 0.00259 | 0.0% |  |
| thousand/rq1/two_way:fallback | 95.0% | 0.5 | 0.01016 | 0.00259 | +0.00007 (0.00006) | 0.00259 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 98.6% | 0.3 | 0.01221 | 0.00312 | +0.00007 (0.00006) | 0.00259 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 86.1% | 0.8 | 0.00362 | 0.00093 | +0.00000 (0.00003) | 0.00122 |  |  |
| thousand/rq2/two_way | 95.0% | 0.5 | 0.00481 | 0.00123 | +0.00000 (0.00003) | 0.00122 | 0.0% |  |
| thousand/rq2/pigeonhole | 98.6% | 0.3 | 0.00603 | 0.00154 | +0.00000 (0.00003) | 0.00122 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.5% | 0.5 | 0.02522 | 0.00646 | -0.00001 (0.00014) | 0.00644 |  |  |
| in_population/rq1/two_way:chosen | 95.6% | 0.5 | 0.02261 | 0.00578 | +0.00008 (0.00012) | 0.00548 |  |  |
| thousand/rq1/two_way:chosen | 95.0% | 0.5 | 0.01015 | 0.00259 | +0.00007 (0.00006) | 0.00259 |  |  |

### central/p0.5/rho0.1

2000 corpora; fallback shares in 6.8%; distinct players: cohort 45, in_population 235, thousand 255.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 84.5% | 0.8 | 0.02135 | 0.00547 | -0.00001 (0.00017) | 0.00746 |  |  |
| cohort/rq1/two_way:estimated | 95.0% | 0.5 | 0.02912 | 0.00747 | -0.00001 (0.00017) | 0.00746 | 0.0% |  |
| cohort/rq1/two_way:fallback | 95.0% | 0.5 | 0.02913 | 0.00747 | -0.00001 (0.00017) | 0.00746 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 97.5% | 0.4 | 0.03392 | 0.00869 | -0.00001 (0.00017) | 0.00746 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 80.7% | 0.9 | 0.00941 | 0.00241 | -0.00004 (0.00008) | 0.00366 |  |  |
| cohort/rq2/two_way | 94.5% | 0.5 | 0.01411 | 0.00362 | -0.00004 (0.00008) | 0.00366 | 0.0% |  |
| cohort/rq2/pigeonhole | 97.5% | 0.4 | 0.01693 | 0.00434 | -0.00004 (0.00008) | 0.00366 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02194 | 0.00562 | +0.00007 (0.00012) | 0.00555 |  |  |
| in_population/rq1/two_way:estimated | 96.2% | 0.4 | 0.02364 | 0.00604 | +0.00007 (0.00012) | 0.00555 | 0.0% |  |
| in_population/rq1/two_way:fallback | 96.1% | 0.4 | 0.02365 | 0.00604 | +0.00007 (0.00012) | 0.00555 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.3% | 0.2 | 0.03002 | 0.00767 | +0.00007 (0.00012) | 0.00555 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00965 | 0.00247 | -0.00000 (0.00006) | 0.00248 |  |  |
| in_population/rq2/two_way | 97.1% | 0.4 | 0.01072 | 0.00274 | -0.00000 (0.00006) | 0.00248 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01456 | 0.00372 | -0.00000 (0.00006) | 0.00248 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 82.1% | 0.9 | 0.00832 | 0.00213 | +0.00008 (0.00007) | 0.00306 |  |  |
| thousand/rq1/two_way:estimated | 95.0% | 0.5 | 0.01196 | 0.00305 | +0.00008 (0.00007) | 0.00306 | 0.0% |  |
| thousand/rq1/two_way:fallback | 95.0% | 0.5 | 0.01196 | 0.00305 | +0.00008 (0.00007) | 0.00306 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 97.7% | 0.3 | 0.01383 | 0.00354 | +0.00008 (0.00007) | 0.00306 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 79.5% | 0.9 | 0.00367 | 0.00094 | +0.00000 (0.00003) | 0.00148 |  |  |
| thousand/rq2/two_way | 95.0% | 0.5 | 0.00588 | 0.00150 | +0.00000 (0.00003) | 0.00148 | 0.0% |  |
| thousand/rq2/pigeonhole | 97.9% | 0.3 | 0.00697 | 0.00178 | +0.00000 (0.00003) | 0.00148 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 95.0% | 0.5 | 0.02911 | 0.00747 | -0.00001 (0.00017) | 0.00746 |  |  |
| in_population/rq1/two_way:chosen | 96.2% | 0.4 | 0.02364 | 0.00604 | +0.00007 (0.00012) | 0.00555 |  |  |
| thousand/rq1/two_way:chosen | 95.0% | 0.5 | 0.01195 | 0.00305 | +0.00008 (0.00007) | 0.00306 |  |  |

### central/p0.5/rho0.2

2000 corpora; fallback shares in 9.2%; distinct players: cohort 45, in_population 235, thousand 255.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 75.9% | 1.0 | 0.02178 | 0.00558 | -0.00000 (0.00021) | 0.00944 |  |  |
| cohort/rq1/two_way:estimated | 94.8% | 0.5 | 0.03674 | 0.00944 | -0.00000 (0.00021) | 0.00944 | 0.0% |  |
| cohort/rq1/two_way:fallback | 94.8% | 0.5 | 0.03673 | 0.00944 | -0.00000 (0.00021) | 0.00944 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 96.9% | 0.4 | 0.04090 | 0.01051 | -0.00000 (0.00021) | 0.00944 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 68.8% | 1.0 | 0.00967 | 0.00248 | -0.00004 (0.00011) | 0.00484 |  |  |
| cohort/rq2/two_way | 94.2% | 0.5 | 0.01853 | 0.00477 | -0.00004 (0.00011) | 0.00484 | 0.0% |  |
| cohort/rq2/pigeonhole | 96.8% | 0.4 | 0.02089 | 0.00537 | -0.00004 (0.00011) | 0.00484 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.7% | 0.5 | 0.02244 | 0.00575 | +0.00006 (0.00013) | 0.00569 |  |  |
| in_population/rq1/two_way:estimated | 97.3% | 0.4 | 0.02593 | 0.00663 | +0.00006 (0.00013) | 0.00569 | 0.0% |  |
| in_population/rq1/two_way:fallback | 97.3% | 0.4 | 0.02593 | 0.00663 | +0.00006 (0.00013) | 0.00569 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.6% | 0.1 | 0.03253 | 0.00832 | +0.00006 (0.00013) | 0.00569 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.1% | 0.5 | 0.00997 | 0.00255 | +0.00001 (0.00006) | 0.00257 |  |  |
| in_population/rq2/two_way | 98.2% | 0.3 | 0.01214 | 0.00310 | +0.00001 (0.00006) | 0.00257 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.8% | 0.1 | 0.01603 | 0.00409 | +0.00001 (0.00006) | 0.00257 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 71.4% | 1.0 | 0.00851 | 0.00218 | +0.00009 (0.00009) | 0.00397 |  |  |
| thousand/rq1/two_way:estimated | 94.9% | 0.5 | 0.01542 | 0.00394 | +0.00009 (0.00009) | 0.00397 | 0.0% |  |
| thousand/rq1/two_way:fallback | 94.9% | 0.5 | 0.01542 | 0.00394 | +0.00009 (0.00009) | 0.00397 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 96.9% | 0.4 | 0.01707 | 0.00437 | +0.00009 (0.00009) | 0.00397 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 67.3% | 1.0 | 0.00379 | 0.00097 | +0.00001 (0.00004) | 0.00197 |  |  |
| thousand/rq2/two_way | 94.9% | 0.5 | 0.00787 | 0.00201 | +0.00001 (0.00004) | 0.00197 | 0.0% |  |
| thousand/rq2/pigeonhole | 97.0% | 0.4 | 0.00879 | 0.00225 | +0.00001 (0.00004) | 0.00197 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.8% | 0.5 | 0.03673 | 0.00944 | -0.00000 (0.00021) | 0.00944 |  |  |
| in_population/rq1/two_way:chosen | 97.3% | 0.4 | 0.02593 | 0.00663 | +0.00006 (0.00013) | 0.00569 |  |  |
| thousand/rq1/two_way:chosen | 94.9% | 0.5 | 0.01541 | 0.00394 | +0.00009 (0.00009) | 0.00397 |  |  |

### central/p1.0/rho0.0

2000 corpora; fallback shares in 4.2%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 95.3% | 0.5 | 0.02101 | 0.00538 | -0.00002 (0.00012) | 0.00532 |  |  |
| cohort/rq1/two_way:estimated | 95.2% | 0.5 | 0.02103 | 0.00538 | -0.00002 (0.00012) | 0.00532 | 0.0% |  |
| cohort/rq1/two_way:fallback | 95.0% | 0.5 | 0.02106 | 0.00539 | -0.00002 (0.00012) | 0.00532 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 98.6% | 0.3 | 0.02710 | 0.00693 | -0.00002 (0.00012) | 0.00532 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00919 | 0.00235 | -0.00005 (0.00005) | 0.00235 |  |  |
| cohort/rq2/two_way | 94.2% | 0.5 | 0.00906 | 0.00232 | -0.00005 (0.00005) | 0.00235 | 0.0% |  |
| cohort/rq2/pigeonhole | 99.2% | 0.2 | 0.01283 | 0.00328 | -0.00005 (0.00005) | 0.00235 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02153 | 0.00552 | +0.00010 (0.00012) | 0.00540 |  |  |
| in_population/rq1/two_way:estimated | 94.5% | 0.5 | 0.02160 | 0.00552 | +0.00010 (0.00012) | 0.00540 | 0.0% |  |
| in_population/rq1/two_way:fallback | 94.3% | 0.5 | 0.02160 | 0.00553 | +0.00010 (0.00012) | 0.00540 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 98.5% | 0.3 | 0.02785 | 0.00712 | +0.00010 (0.00012) | 0.00540 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00939 | 0.00241 | -0.00001 (0.00005) | 0.00239 |  |  |
| in_population/rq2/two_way | 95.0% | 0.5 | 0.00940 | 0.00240 | -0.00001 (0.00005) | 0.00239 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.2% | 0.2 | 0.01326 | 0.00339 | -0.00001 (0.00005) | 0.00239 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 95.7% | 0.5 | 0.00817 | 0.00209 | +0.00004 (0.00005) | 0.00205 |  |  |
| thousand/rq1/two_way:estimated | 95.8% | 0.4 | 0.00820 | 0.00209 | +0.00004 (0.00005) | 0.00205 | 0.0% |  |
| thousand/rq1/two_way:fallback | 95.9% | 0.4 | 0.00821 | 0.00210 | +0.00004 (0.00005) | 0.00205 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.01057 | 0.00270 | +0.00004 (0.00005) | 0.00205 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 94.2% | 0.5 | 0.00357 | 0.00091 | -0.00000 (0.00002) | 0.00094 |  |  |
| thousand/rq2/two_way | 93.7% | 0.5 | 0.00357 | 0.00091 | -0.00000 (0.00002) | 0.00094 | 0.0% |  |
| thousand/rq2/pigeonhole | 99.5% | 0.2 | 0.00505 | 0.00129 | -0.00000 (0.00002) | 0.00094 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 95.2% | 0.5 | 0.02102 | 0.00538 | -0.00002 (0.00012) | 0.00532 |  |  |
| in_population/rq1/two_way:chosen | 94.4% | 0.5 | 0.02160 | 0.00552 | +0.00010 (0.00012) | 0.00540 |  |  |
| thousand/rq1/two_way:chosen | 95.8% | 0.5 | 0.00819 | 0.00209 | +0.00004 (0.00005) | 0.00205 |  |  |

### central/p1.0/rho0.02

2000 corpora; fallback shares in 5.1%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 91.9% | 0.6 | 0.02106 | 0.00540 | -0.00004 (0.00013) | 0.00601 |  |  |
| cohort/rq1/two_way:estimated | 94.8% | 0.5 | 0.02350 | 0.00602 | -0.00004 (0.00013) | 0.00601 | 0.0% |  |
| cohort/rq1/two_way:fallback | 94.8% | 0.5 | 0.02352 | 0.00603 | -0.00004 (0.00013) | 0.00601 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 98.3% | 0.3 | 0.02908 | 0.00744 | -0.00004 (0.00013) | 0.00601 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 90.3% | 0.7 | 0.00922 | 0.00236 | -0.00006 (0.00006) | 0.00275 |  |  |
| cohort/rq2/two_way | 94.4% | 0.5 | 0.01063 | 0.00273 | -0.00006 (0.00006) | 0.00275 | 0.0% |  |
| cohort/rq2/pigeonhole | 98.7% | 0.3 | 0.01402 | 0.00359 | -0.00006 (0.00006) | 0.00275 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02161 | 0.00554 | +0.00009 (0.00012) | 0.00544 |  |  |
| in_population/rq1/two_way:estimated | 94.8% | 0.5 | 0.02224 | 0.00569 | +0.00009 (0.00012) | 0.00544 | 0.0% |  |
| in_population/rq1/two_way:fallback | 94.8% | 0.5 | 0.02225 | 0.00569 | +0.00009 (0.00012) | 0.00544 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 98.8% | 0.2 | 0.02845 | 0.00728 | +0.00009 (0.00012) | 0.00544 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00944 | 0.00242 | -0.00000 (0.00005) | 0.00241 |  |  |
| in_population/rq2/two_way | 95.9% | 0.4 | 0.00984 | 0.00252 | -0.00000 (0.00005) | 0.00241 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.2% | 0.2 | 0.01364 | 0.00349 | -0.00000 (0.00005) | 0.00241 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 90.0% | 0.7 | 0.00819 | 0.00210 | +0.00005 (0.00006) | 0.00248 |  |  |
| thousand/rq1/two_way:estimated | 95.2% | 0.5 | 0.00962 | 0.00246 | +0.00005 (0.00006) | 0.00248 | 0.0% |  |
| thousand/rq1/two_way:fallback | 95.2% | 0.5 | 0.00963 | 0.00246 | +0.00005 (0.00006) | 0.00248 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 98.7% | 0.3 | 0.01174 | 0.00300 | +0.00005 (0.00006) | 0.00248 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 88.5% | 0.7 | 0.00359 | 0.00092 | +0.00000 (0.00003) | 0.00115 |  |  |
| thousand/rq2/two_way | 94.5% | 0.5 | 0.00449 | 0.00115 | +0.00000 (0.00003) | 0.00115 | 0.0% |  |
| thousand/rq2/pigeonhole | 98.7% | 0.3 | 0.00575 | 0.00147 | +0.00000 (0.00003) | 0.00115 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.8% | 0.5 | 0.02349 | 0.00602 | -0.00004 (0.00013) | 0.00601 |  |  |
| in_population/rq1/two_way:chosen | 94.8% | 0.5 | 0.02224 | 0.00569 | +0.00009 (0.00012) | 0.00544 |  |  |
| thousand/rq1/two_way:chosen | 95.1% | 0.5 | 0.00962 | 0.00246 | +0.00005 (0.00006) | 0.00248 |  |  |

### central/p1.0/rho0.05

2000 corpora; fallback shares in 6.6%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 87.1% | 0.7 | 0.02115 | 0.00542 | -0.00005 (0.00015) | 0.00692 |  |  |
| cohort/rq1/two_way:estimated | 94.3% | 0.5 | 0.02687 | 0.00691 | -0.00005 (0.00015) | 0.00692 | 0.0% |  |
| cohort/rq1/two_way:fallback | 94.3% | 0.5 | 0.02687 | 0.00691 | -0.00005 (0.00015) | 0.00692 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 97.8% | 0.3 | 0.03190 | 0.00818 | -0.00005 (0.00015) | 0.00692 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 83.8% | 0.8 | 0.00928 | 0.00238 | -0.00006 (0.00007) | 0.00332 |  |  |
| cohort/rq2/two_way | 94.5% | 0.5 | 0.01269 | 0.00327 | -0.00006 (0.00007) | 0.00332 | 0.0% |  |
| cohort/rq2/pigeonhole | 98.0% | 0.3 | 0.01567 | 0.00402 | -0.00006 (0.00007) | 0.00332 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.2% | 0.5 | 0.02172 | 0.00556 | +0.00008 (0.00012) | 0.00548 |  |  |
| in_population/rq1/two_way:estimated | 96.0% | 0.4 | 0.02322 | 0.00594 | +0.00008 (0.00012) | 0.00548 | 0.0% |  |
| in_population/rq1/two_way:fallback | 96.0% | 0.4 | 0.02323 | 0.00594 | +0.00008 (0.00012) | 0.00548 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.02938 | 0.00752 | +0.00008 (0.00012) | 0.00548 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.1% | 0.5 | 0.00951 | 0.00244 | +0.00000 (0.00005) | 0.00243 |  |  |
| in_population/rq2/two_way | 96.8% | 0.4 | 0.01047 | 0.00268 | +0.00000 (0.00005) | 0.00243 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.3% | 0.2 | 0.01421 | 0.00363 | +0.00000 (0.00005) | 0.00243 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 82.5% | 0.8 | 0.00824 | 0.00211 | +0.00005 (0.00007) | 0.00302 |  |  |
| thousand/rq1/two_way:estimated | 95.0% | 0.5 | 0.01151 | 0.00295 | +0.00005 (0.00007) | 0.00302 | 0.0% |  |
| thousand/rq1/two_way:fallback | 94.8% | 0.5 | 0.01152 | 0.00295 | +0.00005 (0.00007) | 0.00302 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 97.8% | 0.3 | 0.01336 | 0.00342 | +0.00005 (0.00007) | 0.00302 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 79.0% | 0.9 | 0.00362 | 0.00093 | +0.00000 (0.00003) | 0.00144 |  |  |
| thousand/rq2/two_way | 94.3% | 0.5 | 0.00564 | 0.00145 | +0.00000 (0.00003) | 0.00144 | 0.0% |  |
| thousand/rq2/pigeonhole | 98.0% | 0.3 | 0.00671 | 0.00172 | +0.00000 (0.00003) | 0.00144 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.3% | 0.5 | 0.02686 | 0.00690 | -0.00005 (0.00015) | 0.00692 |  |  |
| in_population/rq1/two_way:chosen | 96.0% | 0.4 | 0.02322 | 0.00594 | +0.00008 (0.00012) | 0.00548 |  |  |
| thousand/rq1/two_way:chosen | 95.0% | 0.5 | 0.01151 | 0.00295 | +0.00005 (0.00007) | 0.00302 |  |  |

### central/p1.0/rho0.1

2000 corpora; fallback shares in 8.1%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 80.0% | 0.9 | 0.02131 | 0.00546 | -0.00006 (0.00019) | 0.00831 |  |  |
| cohort/rq1/two_way:estimated | 94.1% | 0.5 | 0.03205 | 0.00827 | -0.00006 (0.00019) | 0.00831 | 0.0% |  |
| cohort/rq1/two_way:fallback | 94.0% | 0.5 | 0.03202 | 0.00826 | -0.00006 (0.00019) | 0.00831 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 97.2% | 0.4 | 0.03644 | 0.00937 | -0.00006 (0.00019) | 0.00831 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 73.9% | 1.0 | 0.00939 | 0.00240 | -0.00007 (0.00009) | 0.00417 |  |  |
| cohort/rq2/two_way | 94.0% | 0.5 | 0.01574 | 0.00408 | -0.00007 (0.00009) | 0.00417 | 0.0% |  |
| cohort/rq2/pigeonhole | 97.3% | 0.4 | 0.01827 | 0.00471 | -0.00007 (0.00009) | 0.00417 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02193 | 0.00562 | +0.00008 (0.00012) | 0.00555 |  |  |
| in_population/rq1/two_way:estimated | 96.5% | 0.4 | 0.02489 | 0.00637 | +0.00008 (0.00012) | 0.00555 | 0.0% |  |
| in_population/rq1/two_way:fallback | 96.6% | 0.4 | 0.02490 | 0.00637 | +0.00008 (0.00012) | 0.00555 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.4% | 0.2 | 0.03100 | 0.00793 | +0.00008 (0.00012) | 0.00555 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00964 | 0.00247 | +0.00001 (0.00006) | 0.00247 |  |  |
| in_population/rq2/two_way | 97.7% | 0.3 | 0.01154 | 0.00296 | +0.00001 (0.00006) | 0.00247 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01516 | 0.00388 | +0.00001 (0.00006) | 0.00247 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 72.4% | 1.0 | 0.00832 | 0.00213 | +0.00006 (0.00008) | 0.00379 |  |  |
| thousand/rq1/two_way:estimated | 94.8% | 0.5 | 0.01431 | 0.00368 | +0.00006 (0.00008) | 0.00379 | 0.0% |  |
| thousand/rq1/two_way:fallback | 94.9% | 0.5 | 0.01431 | 0.00368 | +0.00006 (0.00008) | 0.00379 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 96.9% | 0.4 | 0.01588 | 0.00408 | +0.00006 (0.00008) | 0.00379 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 68.0% | 1.0 | 0.00367 | 0.00094 | +0.00001 (0.00004) | 0.00186 |  |  |
| thousand/rq2/two_way | 94.9% | 0.5 | 0.00727 | 0.00188 | +0.00001 (0.00004) | 0.00186 | 0.0% |  |
| thousand/rq2/pigeonhole | 97.3% | 0.4 | 0.00815 | 0.00210 | +0.00001 (0.00004) | 0.00186 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.1% | 0.5 | 0.03203 | 0.00827 | -0.00006 (0.00019) | 0.00831 |  |  |
| in_population/rq1/two_way:chosen | 96.5% | 0.4 | 0.02489 | 0.00637 | +0.00008 (0.00012) | 0.00555 |  |  |
| thousand/rq1/two_way:chosen | 94.8% | 0.5 | 0.01430 | 0.00368 | +0.00006 (0.00008) | 0.00379 |  |  |

### central/p1.0/rho0.2

2000 corpora; fallback shares in 12.1%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 68.4% | 1.0 | 0.02171 | 0.00556 | -0.00008 (0.00024) | 0.01091 |  |  |
| cohort/rq1/two_way:estimated | 94.0% | 0.5 | 0.04180 | 0.01085 | -0.00008 (0.00024) | 0.01091 | 0.0% |  |
| cohort/rq1/two_way:fallback | 94.0% | 0.5 | 0.04172 | 0.01083 | -0.00008 (0.00024) | 0.01091 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 96.7% | 0.4 | 0.04532 | 0.01172 | -0.00008 (0.00024) | 0.01091 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 59.9% | 1.1 | 0.00963 | 0.00247 | -0.00008 (0.00013) | 0.00572 |  |  |
| cohort/rq2/two_way | 93.5% | 0.6 | 0.02127 | 0.00553 | -0.00008 (0.00013) | 0.00572 | 0.0% |  |
| cohort/rq2/pigeonhole | 96.6% | 0.4 | 0.02325 | 0.00603 | -0.00008 (0.00013) | 0.00572 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.6% | 0.5 | 0.02241 | 0.00574 | +0.00007 (0.00013) | 0.00570 |  |  |
| in_population/rq1/two_way:estimated | 98.2% | 0.3 | 0.02846 | 0.00729 | +0.00007 (0.00013) | 0.00570 | 0.0% |  |
| in_population/rq1/two_way:fallback | 98.2% | 0.3 | 0.02846 | 0.00729 | +0.00007 (0.00013) | 0.00570 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.7% | 0.1 | 0.03453 | 0.00884 | +0.00007 (0.00013) | 0.00570 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00996 | 0.00255 | +0.00002 (0.00006) | 0.00256 |  |  |
| in_population/rq2/two_way | 98.8% | 0.2 | 0.01372 | 0.00352 | +0.00002 (0.00006) | 0.00256 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.9% | 0.1 | 0.01722 | 0.00441 | +0.00002 (0.00006) | 0.00256 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 58.4% | 1.1 | 0.00850 | 0.00218 | +0.00007 (0.00012) | 0.00518 |  |  |
| thousand/rq1/two_way:estimated | 94.5% | 0.5 | 0.01938 | 0.00500 | +0.00007 (0.00012) | 0.00518 | 0.0% |  |
| thousand/rq1/two_way:fallback | 94.3% | 0.5 | 0.01938 | 0.00500 | +0.00007 (0.00012) | 0.00518 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 95.9% | 0.4 | 0.02065 | 0.00532 | +0.00007 (0.00012) | 0.00518 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 53.8% | 1.1 | 0.00379 | 0.00097 | +0.00001 (0.00006) | 0.00260 |  |  |
| thousand/rq2/two_way | 95.5% | 0.5 | 0.01014 | 0.00262 | +0.00001 (0.00006) | 0.00260 | 0.0% |  |
| thousand/rq2/pigeonhole | 96.7% | 0.4 | 0.01082 | 0.00280 | +0.00001 (0.00006) | 0.00260 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.0% | 0.5 | 0.04177 | 0.01084 | -0.00008 (0.00024) | 0.01091 |  |  |
| in_population/rq1/two_way:chosen | 98.2% | 0.3 | 0.02845 | 0.00729 | +0.00007 (0.00013) | 0.00570 |  |  |
| thousand/rq1/two_way:chosen | 94.4% | 0.5 | 0.01938 | 0.00500 | +0.00007 (0.00012) | 0.00518 |  |  |

### central/p1.5/rho0.0

2000 corpora; fallback shares in 4.2%; distinct players: cohort 42, in_population 163, thousand 235.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 95.3% | 0.5 | 0.02101 | 0.00538 | -0.00002 (0.00012) | 0.00532 |  |  |
| cohort/rq1/two_way:estimated | 94.8% | 0.5 | 0.02086 | 0.00534 | -0.00002 (0.00012) | 0.00532 | 0.0% |  |
| cohort/rq1/two_way:fallback | 95.1% | 0.5 | 0.02090 | 0.00535 | -0.00002 (0.00012) | 0.00532 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 98.5% | 0.3 | 0.02718 | 0.00694 | -0.00002 (0.00012) | 0.00532 |  | 0.000% (max 0.05%) |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00919 | 0.00235 | -0.00005 (0.00005) | 0.00235 |  |  |
| cohort/rq2/two_way | 93.5% | 0.5 | 0.00897 | 0.00230 | -0.00005 (0.00005) | 0.00235 | 0.0% |  |
| cohort/rq2/pigeonhole | 99.2% | 0.2 | 0.01282 | 0.00327 | -0.00005 (0.00005) | 0.00235 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02153 | 0.00552 | +0.00010 (0.00012) | 0.00540 |  |  |
| in_population/rq1/two_way:estimated | 94.2% | 0.5 | 0.02155 | 0.00551 | +0.00010 (0.00012) | 0.00540 | 0.0% |  |
| in_population/rq1/two_way:fallback | 94.2% | 0.5 | 0.02156 | 0.00551 | +0.00010 (0.00012) | 0.00540 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 98.8% | 0.2 | 0.02787 | 0.00712 | +0.00010 (0.00012) | 0.00540 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00939 | 0.00241 | -0.00001 (0.00005) | 0.00239 |  |  |
| in_population/rq2/two_way | 94.8% | 0.5 | 0.00936 | 0.00239 | -0.00001 (0.00005) | 0.00239 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.4% | 0.2 | 0.01325 | 0.00339 | -0.00001 (0.00005) | 0.00239 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 95.7% | 0.5 | 0.00817 | 0.00209 | +0.00004 (0.00005) | 0.00205 |  |  |
| thousand/rq1/two_way:estimated | 95.7% | 0.5 | 0.00822 | 0.00210 | +0.00004 (0.00005) | 0.00205 | 0.0% |  |
| thousand/rq1/two_way:fallback | 95.9% | 0.4 | 0.00824 | 0.00210 | +0.00004 (0.00005) | 0.00205 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.01062 | 0.00271 | +0.00004 (0.00005) | 0.00205 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 94.2% | 0.5 | 0.00357 | 0.00091 | -0.00000 (0.00002) | 0.00094 |  |  |
| thousand/rq2/two_way | 94.0% | 0.5 | 0.00355 | 0.00091 | -0.00000 (0.00002) | 0.00094 | 0.0% |  |
| thousand/rq2/pigeonhole | 99.2% | 0.2 | 0.00504 | 0.00129 | -0.00000 (0.00002) | 0.00094 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.8% | 0.5 | 0.02084 | 0.00534 | -0.00002 (0.00012) | 0.00532 |  |  |
| in_population/rq1/two_way:chosen | 94.2% | 0.5 | 0.02154 | 0.00551 | +0.00010 (0.00012) | 0.00540 |  |  |
| thousand/rq1/two_way:chosen | 95.7% | 0.5 | 0.00820 | 0.00210 | +0.00004 (0.00005) | 0.00205 |  |  |

### central/p1.5/rho0.02

2000 corpora; fallback shares in 5.9%; distinct players: cohort 42, in_population 163, thousand 235.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 90.6% | 0.7 | 0.02106 | 0.00540 | -0.00006 (0.00014) | 0.00627 |  |  |
| cohort/rq1/two_way:estimated | 94.3% | 0.5 | 0.02424 | 0.00623 | -0.00006 (0.00014) | 0.00627 | 0.0% |  |
| cohort/rq1/two_way:fallback | 94.3% | 0.5 | 0.02426 | 0.00623 | -0.00006 (0.00014) | 0.00627 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 98.0% | 0.3 | 0.02985 | 0.00764 | -0.00006 (0.00014) | 0.00627 |  | 0.000% (max 0.05%) |
| cohort/rq2/game_bootstrap | 88.5% | 0.7 | 0.00922 | 0.00236 | -0.00007 (0.00007) | 0.00292 |  |  |
| cohort/rq2/two_way | 93.7% | 0.5 | 0.01108 | 0.00286 | -0.00007 (0.00007) | 0.00292 | 0.0% |  |
| cohort/rq2/pigeonhole | 98.5% | 0.3 | 0.01440 | 0.00368 | -0.00007 (0.00007) | 0.00292 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.2% | 0.5 | 0.02160 | 0.00553 | +0.00009 (0.00012) | 0.00544 |  |  |
| in_population/rq1/two_way:estimated | 95.1% | 0.5 | 0.02275 | 0.00582 | +0.00009 (0.00012) | 0.00544 | 0.0% |  |
| in_population/rq1/two_way:fallback | 95.1% | 0.5 | 0.02277 | 0.00583 | +0.00009 (0.00012) | 0.00544 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.0% | 0.2 | 0.02891 | 0.00739 | +0.00009 (0.00012) | 0.00544 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.1% | 0.5 | 0.00944 | 0.00242 | -0.00001 (0.00005) | 0.00241 |  |  |
| in_population/rq2/two_way | 96.2% | 0.4 | 0.01018 | 0.00261 | -0.00001 (0.00005) | 0.00241 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01388 | 0.00355 | -0.00001 (0.00005) | 0.00241 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 84.3% | 0.8 | 0.00820 | 0.00210 | +0.00003 (0.00006) | 0.00289 |  |  |
| thousand/rq1/two_way:estimated | 94.8% | 0.5 | 0.01085 | 0.00280 | +0.00003 (0.00006) | 0.00289 | 0.0% |  |
| thousand/rq1/two_way:fallback | 94.8% | 0.5 | 0.01088 | 0.00280 | +0.00003 (0.00006) | 0.00289 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 98.1% | 0.3 | 0.01276 | 0.00328 | +0.00003 (0.00006) | 0.00289 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 81.3% | 0.9 | 0.00359 | 0.00092 | +0.00000 (0.00003) | 0.00137 |  |  |
| thousand/rq2/two_way | 94.5% | 0.5 | 0.00523 | 0.00136 | +0.00000 (0.00003) | 0.00137 | 0.0% |  |
| thousand/rq2/pigeonhole | 97.8% | 0.3 | 0.00633 | 0.00163 | +0.00000 (0.00003) | 0.00137 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.3% | 0.5 | 0.02422 | 0.00622 | -0.00006 (0.00014) | 0.00627 |  |  |
| in_population/rq1/two_way:chosen | 95.2% | 0.5 | 0.02275 | 0.00582 | +0.00009 (0.00012) | 0.00544 |  |  |
| thousand/rq1/two_way:chosen | 94.8% | 0.5 | 0.01085 | 0.00279 | +0.00003 (0.00006) | 0.00289 |  |  |

### central/p1.5/rho0.05

2000 corpora; fallback shares in 7.8%; distinct players: cohort 42, in_population 163, thousand 235.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 83.3% | 0.8 | 0.02114 | 0.00542 | -0.00008 (0.00017) | 0.00748 |  |  |
| cohort/rq1/two_way:estimated | 93.8% | 0.5 | 0.02864 | 0.00740 | -0.00008 (0.00017) | 0.00748 | 0.0% |  |
| cohort/rq1/two_way:fallback | 93.8% | 0.5 | 0.02862 | 0.00740 | -0.00008 (0.00017) | 0.00748 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 97.3% | 0.4 | 0.03353 | 0.00862 | -0.00008 (0.00017) | 0.00748 |  | 0.000% (max 0.05%) |
| cohort/rq2/game_bootstrap | 79.8% | 0.9 | 0.00927 | 0.00237 | -0.00008 (0.00008) | 0.00368 |  |  |
| cohort/rq2/two_way | 93.3% | 0.6 | 0.01370 | 0.00356 | -0.00008 (0.00008) | 0.00368 | 0.0% |  |
| cohort/rq2/pigeonhole | 97.5% | 0.3 | 0.01653 | 0.00425 | -0.00008 (0.00008) | 0.00368 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.2% | 0.5 | 0.02170 | 0.00556 | +0.00009 (0.00012) | 0.00548 |  |  |
| in_population/rq1/two_way:estimated | 96.6% | 0.4 | 0.02452 | 0.00629 | +0.00009 (0.00012) | 0.00548 | 0.0% |  |
| in_population/rq1/two_way:fallback | 96.7% | 0.4 | 0.02454 | 0.00629 | +0.00009 (0.00012) | 0.00548 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.03044 | 0.00779 | +0.00009 (0.00012) | 0.00548 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00950 | 0.00243 | -0.00001 (0.00005) | 0.00243 |  |  |
| in_population/rq2/two_way | 97.6% | 0.3 | 0.01132 | 0.00291 | -0.00001 (0.00005) | 0.00243 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.6% | 0.1 | 0.01480 | 0.00379 | -0.00001 (0.00005) | 0.00243 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 71.5% | 1.0 | 0.00824 | 0.00211 | +0.00002 (0.00009) | 0.00382 |  |  |
| thousand/rq1/two_way:estimated | 93.8% | 0.5 | 0.01398 | 0.00364 | +0.00002 (0.00009) | 0.00382 | 0.0% |  |
| thousand/rq1/two_way:fallback | 93.5% | 0.5 | 0.01400 | 0.00364 | +0.00002 (0.00009) | 0.00382 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 96.6% | 0.4 | 0.01549 | 0.00401 | +0.00002 (0.00009) | 0.00382 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 66.8% | 1.1 | 0.00362 | 0.00093 | +0.00001 (0.00004) | 0.00188 |  |  |
| thousand/rq2/two_way | 94.1% | 0.5 | 0.00709 | 0.00185 | +0.00001 (0.00004) | 0.00188 | 0.0% |  |
| thousand/rq2/pigeonhole | 97.3% | 0.4 | 0.00792 | 0.00206 | +0.00001 (0.00004) | 0.00188 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 93.8% | 0.5 | 0.02862 | 0.00740 | -0.00008 (0.00017) | 0.00748 |  |  |
| in_population/rq1/two_way:chosen | 96.6% | 0.4 | 0.02452 | 0.00629 | +0.00009 (0.00012) | 0.00548 |  |  |
| thousand/rq1/two_way:chosen | 93.7% | 0.5 | 0.01398 | 0.00364 | +0.00002 (0.00009) | 0.00382 |  |  |

### central/p1.5/rho0.1

2000 corpora; fallback shares in 11.0%; distinct players: cohort 42, in_population 163, thousand 235.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 74.9% | 1.0 | 0.02129 | 0.00546 | -0.00011 (0.00021) | 0.00927 |  |  |
| cohort/rq1/two_way:estimated | 93.7% | 0.5 | 0.03520 | 0.00917 | -0.00011 (0.00021) | 0.00927 | 0.0% |  |
| cohort/rq1/two_way:fallback | 93.3% | 0.6 | 0.03509 | 0.00913 | -0.00011 (0.00021) | 0.00927 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 96.7% | 0.4 | 0.03924 | 0.01015 | -0.00011 (0.00021) | 0.00927 |  | 0.000% (max 0.05%) |
| cohort/rq2/game_bootstrap | 67.5% | 1.0 | 0.00936 | 0.00240 | -0.00010 (0.00011) | 0.00477 |  |  |
| cohort/rq2/two_way | 93.1% | 0.6 | 0.01746 | 0.00456 | -0.00010 (0.00011) | 0.00477 | 0.0% |  |
| cohort/rq2/pigeonhole | 96.2% | 0.4 | 0.01977 | 0.00512 | -0.00010 (0.00011) | 0.00477 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.2% | 0.5 | 0.02190 | 0.00561 | +0.00009 (0.00012) | 0.00554 |  |  |
| in_population/rq1/two_way:estimated | 97.7% | 0.3 | 0.02743 | 0.00706 | +0.00009 (0.00012) | 0.00554 | 0.0% |  |
| in_population/rq1/two_way:fallback | 97.8% | 0.3 | 0.02743 | 0.00706 | +0.00009 (0.00012) | 0.00554 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.6% | 0.1 | 0.03304 | 0.00847 | +0.00009 (0.00012) | 0.00554 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00963 | 0.00247 | -0.00000 (0.00006) | 0.00247 |  |  |
| in_population/rq2/two_way | 98.6% | 0.3 | 0.01312 | 0.00339 | -0.00000 (0.00006) | 0.00247 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.6% | 0.1 | 0.01633 | 0.00420 | -0.00000 (0.00006) | 0.00247 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 57.9% | 1.1 | 0.00831 | 0.00213 | +0.00001 (0.00011) | 0.00510 |  |  |
| thousand/rq1/two_way:estimated | 92.7% | 0.6 | 0.01833 | 0.00480 | +0.00001 (0.00011) | 0.00510 | 0.0% |  |
| thousand/rq1/two_way:fallback | 92.7% | 0.6 | 0.01834 | 0.00480 | +0.00001 (0.00011) | 0.00510 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 95.7% | 0.5 | 0.01944 | 0.00507 | +0.00001 (0.00011) | 0.00510 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 53.5% | 1.1 | 0.00366 | 0.00094 | +0.00001 (0.00006) | 0.00256 |  |  |
| thousand/rq2/two_way | 94.0% | 0.5 | 0.00957 | 0.00252 | +0.00001 (0.00006) | 0.00256 | 0.0% |  |
| thousand/rq2/pigeonhole | 96.5% | 0.4 | 0.01015 | 0.00266 | +0.00001 (0.00006) | 0.00256 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 93.7% | 0.5 | 0.03513 | 0.00915 | -0.00011 (0.00021) | 0.00927 |  |  |
| in_population/rq1/two_way:chosen | 97.7% | 0.3 | 0.02742 | 0.00706 | +0.00009 (0.00012) | 0.00554 |  |  |
| thousand/rq1/two_way:chosen | 92.8% | 0.6 | 0.01834 | 0.00480 | +0.00001 (0.00011) | 0.00510 |  |  |

### central/p1.5/rho0.2

2000 corpora; fallback shares in 17.0%; distinct players: cohort 42, in_population 163, thousand 235.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 61.7% | 1.1 | 0.02163 | 0.00554 | -0.00015 (0.00028) | 0.01252 |  |  |
| cohort/rq1/two_way:estimated | 93.2% | 0.6 | 0.04768 | 0.01282 | -0.00015 (0.00028) | 0.01252 | 0.0% |  |
| cohort/rq1/two_way:fallback | 93.0% | 0.6 | 0.04692 | 0.01231 | -0.00015 (0.00028) | 0.01252 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 95.7% | 0.5 | 0.05009 | 0.01309 | -0.00015 (0.00028) | 0.01252 |  | 0.000% (max 0.05%) |
| cohort/rq2/game_bootstrap | 53.4% | 1.1 | 0.00957 | 0.00245 | -0.00012 (0.00015) | 0.00670 |  |  |
| cohort/rq2/two_way | 92.0% | 0.6 | 0.02411 | 0.00633 | -0.00012 (0.00015) | 0.00670 | 0.0% |  |
| cohort/rq2/pigeonhole | 95.1% | 0.5 | 0.02583 | 0.00675 | -0.00012 (0.00015) | 0.00670 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.4% | 0.5 | 0.02235 | 0.00573 | +0.00009 (0.00013) | 0.00568 |  |  |
| in_population/rq1/two_way:estimated | 99.1% | 0.2 | 0.03334 | 0.00867 | +0.00009 (0.00013) | 0.00568 | 0.0% |  |
| in_population/rq1/two_way:fallback | 99.1% | 0.2 | 0.03323 | 0.00861 | +0.00009 (0.00013) | 0.00568 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 100.0% | 0.0 | 0.03843 | 0.00991 | +0.00009 (0.00013) | 0.00568 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 94.8% | 0.5 | 0.00992 | 0.00254 | +0.00000 (0.00006) | 0.00255 |  |  |
| in_population/rq2/two_way | 99.4% | 0.2 | 0.01659 | 0.00432 | +0.00000 (0.00006) | 0.00255 | 0.0% |  |
| in_population/rq2/pigeonhole | 100.0% | 0.0 | 0.01946 | 0.00503 | +0.00000 (0.00006) | 0.00255 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 43.9% | 1.1 | 0.00848 | 0.00217 | -0.00000 (0.00016) | 0.00727 |  |  |
| thousand/rq1/two_way:estimated | 92.8% | 0.6 | 0.02595 | 0.00685 | -0.00000 (0.00016) | 0.00727 | 0.0% |  |
| thousand/rq1/two_way:fallback | 92.7% | 0.6 | 0.02586 | 0.00681 | -0.00000 (0.00016) | 0.00727 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 94.7% | 0.5 | 0.02654 | 0.00698 | -0.00000 (0.00016) | 0.00727 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 41.3% | 1.1 | 0.00377 | 0.00097 | +0.00001 (0.00008) | 0.00370 |  |  |
| thousand/rq2/two_way | 94.3% | 0.5 | 0.01377 | 0.00364 | +0.00001 (0.00008) | 0.00370 | 0.0% |  |
| thousand/rq2/pigeonhole | 95.6% | 0.5 | 0.01409 | 0.00372 | +0.00001 (0.00008) | 0.00370 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 93.0% | 0.6 | 0.04702 | 0.01233 | -0.00015 (0.00028) | 0.01252 |  |  |
| in_population/rq1/two_way:chosen | 99.1% | 0.2 | 0.03325 | 0.00861 | +0.00009 (0.00013) | 0.00568 |  |  |
| thousand/rq1/two_way:chosen | 92.8% | 0.6 | 0.02588 | 0.00681 | -0.00000 (0.00016) | 0.00727 |  |  |

### central/p2.5/rho0.0

2000 corpora; fallback shares in 4.2%; distinct players: cohort 34, in_population 99, thousand 168.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 95.3% | 0.5 | 0.02101 | 0.00538 | -0.00002 (0.00012) | 0.00532 |  |  |
| cohort/rq1/two_way:estimated | 94.7% | 0.5 | 0.02077 | 0.00532 | -0.00002 (0.00012) | 0.00532 | 0.0% |  |
| cohort/rq1/two_way:fallback | 94.9% | 0.5 | 0.02085 | 0.00534 | -0.00002 (0.00012) | 0.00532 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 98.7% | 0.3 | 0.02740 | 0.00699 | -0.00002 (0.00012) | 0.00532 |  | 0.002% (max 0.20%) |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00919 | 0.00235 | -0.00005 (0.00005) | 0.00235 |  |  |
| cohort/rq2/two_way | 93.5% | 0.5 | 0.00882 | 0.00226 | -0.00005 (0.00005) | 0.00235 | 0.0% |  |
| cohort/rq2/pigeonhole | 99.2% | 0.2 | 0.01274 | 0.00325 | -0.00005 (0.00005) | 0.00235 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02153 | 0.00552 | +0.00010 (0.00012) | 0.00540 |  |  |
| in_population/rq1/two_way:estimated | 94.2% | 0.5 | 0.02139 | 0.00548 | +0.00010 (0.00012) | 0.00540 | 0.0% |  |
| in_population/rq1/two_way:fallback | 94.5% | 0.5 | 0.02144 | 0.00549 | +0.00010 (0.00012) | 0.00540 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 98.5% | 0.3 | 0.02807 | 0.00716 | +0.00010 (0.00012) | 0.00540 |  | 0.000% (max 0.05%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00939 | 0.00241 | -0.00001 (0.00005) | 0.00239 |  |  |
| in_population/rq2/two_way | 94.8% | 0.5 | 0.00917 | 0.00235 | -0.00001 (0.00005) | 0.00239 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.1% | 0.2 | 0.01318 | 0.00336 | -0.00001 (0.00005) | 0.00239 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 95.7% | 0.5 | 0.00817 | 0.00209 | +0.00004 (0.00005) | 0.00205 |  |  |
| thousand/rq1/two_way:estimated | 95.7% | 0.5 | 0.00824 | 0.00211 | +0.00004 (0.00005) | 0.00205 | 0.0% |  |
| thousand/rq1/two_way:fallback | 96.2% | 0.4 | 0.00832 | 0.00213 | +0.00004 (0.00005) | 0.00205 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.01084 | 0.00276 | +0.00004 (0.00005) | 0.00205 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 94.2% | 0.5 | 0.00357 | 0.00091 | -0.00000 (0.00002) | 0.00094 |  |  |
| thousand/rq2/two_way | 93.0% | 0.6 | 0.00349 | 0.00089 | -0.00000 (0.00002) | 0.00094 | 0.0% |  |
| thousand/rq2/pigeonhole | 99.3% | 0.2 | 0.00503 | 0.00128 | -0.00000 (0.00002) | 0.00094 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.8% | 0.5 | 0.02075 | 0.00531 | -0.00002 (0.00012) | 0.00532 |  |  |
| in_population/rq1/two_way:chosen | 94.2% | 0.5 | 0.02138 | 0.00547 | +0.00010 (0.00012) | 0.00540 |  |  |
| thousand/rq1/two_way:chosen | 95.7% | 0.5 | 0.00821 | 0.00210 | +0.00004 (0.00005) | 0.00205 |  |  |

### central/p2.5/rho0.02

2000 corpora; fallback shares in 7.5%; distinct players: cohort 34, in_population 99, thousand 168.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 88.0% | 0.7 | 0.02105 | 0.00539 | -0.00009 (0.00015) | 0.00665 |  |  |
| cohort/rq1/two_way:estimated | 93.7% | 0.5 | 0.02538 | 0.00655 | -0.00009 (0.00015) | 0.00665 | 0.0% |  |
| cohort/rq1/two_way:fallback | 93.8% | 0.5 | 0.02541 | 0.00655 | -0.00009 (0.00015) | 0.00665 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 97.6% | 0.3 | 0.03112 | 0.00796 | -0.00009 (0.00015) | 0.00665 |  | 0.002% (max 0.20%) |
| cohort/rq2/game_bootstrap | 85.6% | 0.8 | 0.00921 | 0.00236 | -0.00008 (0.00007) | 0.00317 |  |  |
| cohort/rq2/two_way | 92.6% | 0.6 | 0.01175 | 0.00305 | -0.00008 (0.00007) | 0.00317 | 0.0% |  |
| cohort/rq2/pigeonhole | 98.4% | 0.3 | 0.01500 | 0.00384 | -0.00008 (0.00007) | 0.00317 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02158 | 0.00553 | +0.00011 (0.00012) | 0.00542 |  |  |
| in_population/rq1/two_way:estimated | 96.6% | 0.4 | 0.02404 | 0.00618 | +0.00011 (0.00012) | 0.00542 | 0.0% |  |
| in_population/rq1/two_way:fallback | 96.8% | 0.4 | 0.02410 | 0.00619 | +0.00011 (0.00012) | 0.00542 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.0% | 0.2 | 0.03021 | 0.00772 | +0.00011 (0.00012) | 0.00542 |  | 0.000% (max 0.05%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00943 | 0.00241 | -0.00001 (0.00005) | 0.00240 |  |  |
| in_population/rq2/two_way | 97.0% | 0.4 | 0.01099 | 0.00283 | -0.00001 (0.00005) | 0.00240 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01456 | 0.00372 | -0.00001 (0.00005) | 0.00240 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 71.9% | 1.0 | 0.00819 | 0.00210 | +0.00000 (0.00009) | 0.00381 |  |  |
| thousand/rq1/two_way:estimated | 92.3% | 0.6 | 0.01359 | 0.00356 | +0.00000 (0.00009) | 0.00381 | 0.0% |  |
| thousand/rq1/two_way:fallback | 92.2% | 0.6 | 0.01365 | 0.00357 | +0.00000 (0.00009) | 0.00381 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 96.4% | 0.4 | 0.01528 | 0.00397 | +0.00000 (0.00009) | 0.00381 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 68.0% | 1.0 | 0.00358 | 0.00092 | +0.00002 (0.00004) | 0.00188 |  |  |
| thousand/rq2/two_way | 92.2% | 0.6 | 0.00677 | 0.00178 | +0.00002 (0.00004) | 0.00188 | 0.0% |  |
| thousand/rq2/pigeonhole | 97.0% | 0.4 | 0.00766 | 0.00200 | +0.00002 (0.00004) | 0.00188 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 93.7% | 0.5 | 0.02535 | 0.00654 | -0.00009 (0.00015) | 0.00665 |  |  |
| in_population/rq1/two_way:chosen | 96.6% | 0.4 | 0.02404 | 0.00618 | +0.00011 (0.00012) | 0.00542 |  |  |
| thousand/rq1/two_way:chosen | 92.2% | 0.6 | 0.01359 | 0.00356 | +0.00000 (0.00009) | 0.00381 |  |  |

### central/p2.5/rho0.05

2000 corpora; fallback shares in 11.4%; distinct players: cohort 34, in_population 99, thousand 168.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 79.2% | 0.9 | 0.02111 | 0.00541 | -0.00013 (0.00019) | 0.00829 |  |  |
| cohort/rq1/two_way:estimated | 92.8% | 0.6 | 0.03127 | 0.00814 | -0.00013 (0.00019) | 0.00829 | 0.0% |  |
| cohort/rq1/two_way:fallback | 92.8% | 0.6 | 0.03113 | 0.00810 | -0.00013 (0.00019) | 0.00829 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 96.6% | 0.4 | 0.03605 | 0.00929 | -0.00013 (0.00019) | 0.00829 |  | 0.002% (max 0.20%) |
| cohort/rq2/game_bootstrap | 73.5% | 1.0 | 0.00925 | 0.00237 | -0.00010 (0.00009) | 0.00419 |  |  |
| cohort/rq2/two_way | 92.5% | 0.6 | 0.01518 | 0.00397 | -0.00010 (0.00009) | 0.00419 | 0.0% |  |
| cohort/rq2/pigeonhole | 96.9% | 0.4 | 0.01787 | 0.00462 | -0.00010 (0.00009) | 0.00419 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02167 | 0.00555 | +0.00011 (0.00012) | 0.00544 |  |  |
| in_population/rq1/two_way:estimated | 98.0% | 0.3 | 0.02770 | 0.00717 | +0.00011 (0.00012) | 0.00544 | 0.0% |  |
| in_population/rq1/two_way:fallback | 98.1% | 0.3 | 0.02772 | 0.00717 | +0.00011 (0.00012) | 0.00544 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.6% | 0.1 | 0.03326 | 0.00854 | +0.00011 (0.00012) | 0.00544 |  | 0.000% (max 0.05%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00948 | 0.00243 | -0.00001 (0.00005) | 0.00242 |  |  |
| in_population/rq2/two_way | 98.5% | 0.3 | 0.01328 | 0.00346 | -0.00001 (0.00005) | 0.00242 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.7% | 0.1 | 0.01640 | 0.00422 | -0.00001 (0.00005) | 0.00242 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 53.9% | 1.1 | 0.00823 | 0.00210 | -0.00002 (0.00012) | 0.00552 |  |  |
| thousand/rq1/two_way:estimated | 91.1% | 0.6 | 0.01912 | 0.00507 | -0.00002 (0.00012) | 0.00552 | 0.0% |  |
| thousand/rq1/two_way:fallback | 90.9% | 0.6 | 0.01914 | 0.00507 | -0.00002 (0.00012) | 0.00552 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 94.8% | 0.5 | 0.02025 | 0.00534 | -0.00002 (0.00012) | 0.00552 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 49.4% | 1.1 | 0.00361 | 0.00092 | +0.00003 (0.00006) | 0.00278 |  |  |
| thousand/rq2/two_way | 91.5% | 0.6 | 0.00993 | 0.00264 | +0.00003 (0.00006) | 0.00278 | 0.0% |  |
| thousand/rq2/pigeonhole | 95.0% | 0.5 | 0.01048 | 0.00278 | +0.00003 (0.00006) | 0.00278 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 92.7% | 0.6 | 0.03114 | 0.00810 | -0.00013 (0.00019) | 0.00829 |  |  |
| in_population/rq1/two_way:chosen | 98.0% | 0.3 | 0.02768 | 0.00716 | +0.00011 (0.00012) | 0.00544 |  |  |
| thousand/rq1/two_way:chosen | 91.1% | 0.6 | 0.01912 | 0.00507 | -0.00002 (0.00012) | 0.00552 |  |  |

### central/p2.5/rho0.1

2000 corpora; fallback shares in 16.7%; distinct players: cohort 34, in_population 99, thousand 168.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 68.0% | 1.0 | 0.02122 | 0.00544 | -0.00018 (0.00024) | 0.01062 |  |  |
| cohort/rq1/two_way:estimated | 92.7% | 0.6 | 0.04051 | 0.01154 | -0.00018 (0.00024) | 0.01062 | 0.0% |  |
| cohort/rq1/two_way:fallback | 92.2% | 0.6 | 0.03937 | 0.01032 | -0.00018 (0.00024) | 0.01062 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 95.3% | 0.5 | 0.04347 | 0.01131 | -0.00018 (0.00024) | 0.01062 |  | 0.002% (max 0.20%) |
| cohort/rq2/game_bootstrap | 60.7% | 1.1 | 0.00931 | 0.00239 | -0.00012 (0.00013) | 0.00559 |  |  |
| cohort/rq2/two_way | 91.5% | 0.6 | 0.01992 | 0.00525 | -0.00012 (0.00013) | 0.00559 | 0.0% |  |
| cohort/rq2/pigeonhole | 95.7% | 0.5 | 0.02208 | 0.00576 | -0.00012 (0.00013) | 0.00559 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02182 | 0.00559 | +0.00012 (0.00012) | 0.00548 |  |  |
| in_population/rq1/two_way:estimated | 99.2% | 0.2 | 0.03334 | 0.00874 | +0.00012 (0.00012) | 0.00548 | 0.0% |  |
| in_population/rq1/two_way:fallback | 99.2% | 0.2 | 0.03322 | 0.00867 | +0.00012 (0.00012) | 0.00548 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.9% | 0.1 | 0.03808 | 0.00986 | +0.00012 (0.00012) | 0.00548 |  | 0.000% (max 0.05%) |
| in_population/rq2/game_bootstrap | 95.1% | 0.5 | 0.00958 | 0.00245 | -0.00001 (0.00005) | 0.00244 |  |  |
| in_population/rq2/two_way | 99.2% | 0.2 | 0.01659 | 0.00436 | -0.00001 (0.00005) | 0.00244 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.9% | 0.1 | 0.01923 | 0.00500 | -0.00001 (0.00005) | 0.00244 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 40.8% | 1.1 | 0.00829 | 0.00212 | -0.00005 (0.00017) | 0.00771 |  |  |
| thousand/rq1/two_way:estimated | 90.2% | 0.7 | 0.02644 | 0.00713 | -0.00005 (0.00017) | 0.00771 | 0.0% |  |
| thousand/rq1/two_way:fallback | 90.3% | 0.7 | 0.02630 | 0.00702 | -0.00005 (0.00017) | 0.00771 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 92.8% | 0.6 | 0.02695 | 0.00719 | -0.00005 (0.00017) | 0.00771 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 36.9% | 1.1 | 0.00364 | 0.00093 | +0.00004 (0.00009) | 0.00393 |  |  |
| thousand/rq2/two_way | 91.5% | 0.6 | 0.01393 | 0.00372 | +0.00004 (0.00009) | 0.00393 | 0.0% |  |
| thousand/rq2/pigeonhole | 94.1% | 0.5 | 0.01422 | 0.00381 | +0.00004 (0.00009) | 0.00393 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 92.5% | 0.6 | 0.03943 | 0.01034 | -0.00018 (0.00024) | 0.01062 |  |  |
| in_population/rq1/two_way:chosen | 99.2% | 0.2 | 0.03321 | 0.00867 | +0.00012 (0.00012) | 0.00548 |  |  |
| thousand/rq1/two_way:chosen | 90.4% | 0.7 | 0.02632 | 0.00702 | -0.00005 (0.00017) | 0.00771 |  |  |

### central/p2.5/rho0.2

2000 corpora; fallback shares in 24.3%; distinct players: cohort 34, in_population 99, thousand 168.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 53.2% | 1.1 | 0.02149 | 0.00551 | -0.00026 (0.00033) | 0.01473 |  |  |
| cohort/rq1/two_way:estimated | 92.0% | 0.6 | 0.05709 | 0.02107 | -0.00026 (0.00033) | 0.01473 | 0.0% |  |
| cohort/rq1/two_way:fallback | 91.4% | 0.6 | 0.05403 | 0.01428 | -0.00026 (0.00033) | 0.01473 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 94.5% | 0.5 | 0.05720 | 0.01505 | -0.00026 (0.00033) | 0.01473 |  | 0.002% (max 0.20%) |
| cohort/rq2/game_bootstrap | 45.4% | 1.1 | 0.00947 | 0.00243 | -0.00016 (0.00018) | 0.00801 |  |  |
| cohort/rq2/two_way | 90.0% | 0.7 | 0.02812 | 0.00745 | -0.00016 (0.00018) | 0.00801 | 0.0% |  |
| cohort/rq2/pigeonhole | 93.9% | 0.5 | 0.02971 | 0.00784 | -0.00016 (0.00018) | 0.00801 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.8% | 0.5 | 0.02220 | 0.00569 | +0.00013 (0.00012) | 0.00558 |  |  |
| in_population/rq1/two_way:estimated | 99.9% | 0.1 | 0.04364 | 0.01153 | +0.00013 (0.00012) | 0.00558 | 0.0% |  |
| in_population/rq1/two_way:fallback | 99.9% | 0.1 | 0.04350 | 0.01148 | +0.00013 (0.00012) | 0.00558 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 100.0% | 0.0 | 0.04745 | 0.01244 | +0.00013 (0.00012) | 0.00558 |  | 0.000% (max 0.05%) |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00981 | 0.00251 | -0.00000 (0.00006) | 0.00250 |  |  |
| in_population/rq2/two_way | 99.8% | 0.1 | 0.02255 | 0.00598 | -0.00000 (0.00006) | 0.00250 | 0.0% |  |
| in_population/rq2/pigeonhole | 100.0% | 0.0 | 0.02461 | 0.00648 | -0.00000 (0.00006) | 0.00250 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 29.1% | 1.0 | 0.00843 | 0.00216 | -0.00010 (0.00025) | 0.01132 |  |  |
| thousand/rq1/two_way:estimated | 90.1% | 0.7 | 0.03839 | 0.01030 | -0.00010 (0.00025) | 0.01132 | 0.0% |  |
| thousand/rq1/two_way:fallback | 90.0% | 0.7 | 0.03824 | 0.01025 | -0.00010 (0.00025) | 0.01132 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 92.0% | 0.6 | 0.03839 | 0.01033 | -0.00010 (0.00025) | 0.01132 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 25.8% | 1.0 | 0.00373 | 0.00095 | +0.00006 (0.00013) | 0.00581 |  |  |
| thousand/rq2/two_way | 91.1% | 0.6 | 0.02052 | 0.00550 | +0.00006 (0.00013) | 0.00581 | 0.0% |  |
| thousand/rq2/pigeonhole | 93.8% | 0.5 | 0.02053 | 0.00553 | +0.00006 (0.00013) | 0.00581 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 91.6% | 0.6 | 0.05415 | 0.01431 | -0.00026 (0.00033) | 0.01473 |  |  |
| in_population/rq1/two_way:chosen | 99.9% | 0.1 | 0.04354 | 0.01149 | +0.00013 (0.00012) | 0.00558 |  |  |
| thousand/rq1/two_way:chosen | 90.0% | 0.7 | 0.03831 | 0.01026 | -0.00010 (0.00025) | 0.01132 |  |  |

### informative/k0.3/rho0.05

2000 corpora; fallback shares in 1.0%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 82.3% | 0.9 | 0.02474 | 0.00635 | -0.00027 (0.00021) | 0.00923 |  |  |
| cohort/rq1/two_way:estimated | 92.7% | 0.6 | 0.03352 | 0.00872 | -0.00027 (0.00021) | 0.00923 | 0.0% |  |
| cohort/rq1/two_way:fallback | 93.1% | 0.6 | 0.03385 | 0.00883 | -0.00027 (0.00021) | 0.00923 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 96.5% | 0.4 | 0.03924 | 0.01016 | -0.00027 (0.00021) | 0.00923 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 79.2% | 0.9 | 0.00894 | 0.00229 | -0.00011 (0.00008) | 0.00357 |  |  |
| cohort/rq2/two_way | 92.8% | 0.6 | 0.01314 | 0.00342 | -0.00011 (0.00008) | 0.00357 | 0.0% |  |
| cohort/rq2/pigeonhole | 97.8% | 0.3 | 0.01568 | 0.00405 | -0.00011 (0.00008) | 0.00357 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.7% | 0.5 | 0.02630 | 0.00674 | +0.00013 (0.00015) | 0.00667 |  |  |
| in_population/rq1/two_way:estimated | 96.8% | 0.4 | 0.02922 | 0.00751 | +0.00013 (0.00015) | 0.00667 | 0.0% |  |
| in_population/rq1/two_way:fallback | 96.8% | 0.4 | 0.02940 | 0.00755 | +0.00013 (0.00015) | 0.00667 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.1% | 0.2 | 0.03612 | 0.00926 | +0.00013 (0.00015) | 0.00667 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00913 | 0.00234 | +0.00001 (0.00005) | 0.00233 |  |  |
| in_population/rq2/two_way | 97.0% | 0.4 | 0.01063 | 0.00273 | +0.00001 (0.00005) | 0.00233 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01380 | 0.00354 | +0.00001 (0.00005) | 0.00233 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 73.7% | 1.0 | 0.00996 | 0.00255 | +0.00005 (0.00010) | 0.00452 |  |  |
| thousand/rq1/two_way:estimated | 93.5% | 0.5 | 0.01609 | 0.00419 | +0.00005 (0.00010) | 0.00452 | 0.0% |  |
| thousand/rq1/two_way:fallback | 94.3% | 0.5 | 0.01640 | 0.00428 | +0.00005 (0.00010) | 0.00452 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 96.7% | 0.4 | 0.01814 | 0.00471 | +0.00005 (0.00010) | 0.00452 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 69.2% | 1.0 | 0.00348 | 0.00089 | -0.00015 (0.00004) | 0.00171 |  |  |
| thousand/rq2/two_way | 93.5% | 0.5 | 0.00641 | 0.00168 | -0.00015 (0.00004) | 0.00171 | 0.0% |  |
| thousand/rq2/pigeonhole | 96.5% | 0.4 | 0.00719 | 0.00187 | -0.00015 (0.00004) | 0.00171 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 92.7% | 0.6 | 0.03352 | 0.00872 | -0.00027 (0.00021) | 0.00923 |  |  |
| in_population/rq1/two_way:chosen | 96.8% | 0.4 | 0.02922 | 0.00750 | +0.00013 (0.00015) | 0.00667 |  |  |
| thousand/rq1/two_way:chosen | 93.5% | 0.5 | 0.01609 | 0.00419 | +0.00005 (0.00010) | 0.00452 |  |  |

### informative/k0.3/rho0.1

2000 corpora; fallback shares in 0.4%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 72.0% | 1.0 | 0.02495 | 0.00640 | -0.00041 (0.00026) | 0.01154 |  |  |
| cohort/rq1/two_way:estimated | 91.5% | 0.6 | 0.04114 | 0.01081 | -0.00041 (0.00026) | 0.01154 | 0.0% |  |
| cohort/rq1/two_way:fallback | 92.0% | 0.6 | 0.04155 | 0.01095 | -0.00041 (0.00026) | 0.01154 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 95.5% | 0.5 | 0.04608 | 0.01205 | -0.00041 (0.00026) | 0.01154 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 67.3% | 1.0 | 0.00904 | 0.00232 | -0.00014 (0.00010) | 0.00464 |  |  |
| cohort/rq2/two_way | 91.9% | 0.6 | 0.01670 | 0.00438 | -0.00014 (0.00010) | 0.00464 | 0.0% |  |
| cohort/rq2/pigeonhole | 96.4% | 0.4 | 0.01878 | 0.00489 | -0.00014 (0.00010) | 0.00464 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.8% | 0.5 | 0.02661 | 0.00682 | +0.00013 (0.00015) | 0.00677 |  |  |
| in_population/rq1/two_way:estimated | 98.2% | 0.3 | 0.03236 | 0.00834 | +0.00013 (0.00015) | 0.00677 | 0.0% |  |
| in_population/rq1/two_way:fallback | 98.1% | 0.3 | 0.03259 | 0.00841 | +0.00013 (0.00015) | 0.00677 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.6% | 0.1 | 0.03909 | 0.01005 | +0.00013 (0.00015) | 0.00677 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00927 | 0.00237 | +0.00001 (0.00005) | 0.00237 |  |  |
| in_population/rq2/two_way | 98.2% | 0.3 | 0.01216 | 0.00314 | +0.00001 (0.00005) | 0.00237 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.7% | 0.1 | 0.01516 | 0.00389 | +0.00001 (0.00005) | 0.00237 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 60.8% | 1.1 | 0.01008 | 0.00258 | +0.00004 (0.00013) | 0.00599 |  |  |
| thousand/rq1/two_way:estimated | 92.9% | 0.6 | 0.02086 | 0.00548 | +0.00004 (0.00013) | 0.00599 | 0.0% |  |
| thousand/rq1/two_way:fallback | 93.3% | 0.6 | 0.02120 | 0.00558 | +0.00004 (0.00013) | 0.00599 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 95.0% | 0.5 | 0.02254 | 0.00591 | +0.00004 (0.00013) | 0.00599 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 55.9% | 1.1 | 0.00353 | 0.00090 | -0.00021 (0.00005) | 0.00231 |  |  |
| thousand/rq2/two_way | 93.0% | 0.6 | 0.00856 | 0.00225 | -0.00021 (0.00005) | 0.00231 | 0.0% |  |
| thousand/rq2/pigeonhole | 95.2% | 0.5 | 0.00914 | 0.00240 | -0.00021 (0.00005) | 0.00231 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 91.5% | 0.6 | 0.04115 | 0.01081 | -0.00041 (0.00026) | 0.01154 |  |  |
| in_population/rq1/two_way:chosen | 98.2% | 0.3 | 0.03236 | 0.00834 | +0.00013 (0.00015) | 0.00677 |  |  |
| thousand/rq1/two_way:chosen | 92.9% | 0.6 | 0.02086 | 0.00548 | +0.00004 (0.00013) | 0.00599 |  |  |

### informative/k0.6/rho0.05

2000 corpora; fallback shares in 0.0%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 78.8% | 0.9 | 0.02478 | 0.00636 | -0.00031 (0.00022) | 0.00992 |  |  |
| cohort/rq1/two_way:estimated | 90.0% | 0.7 | 0.03362 | 0.00878 | -0.00031 (0.00022) | 0.00992 | 0.0% |  |
| cohort/rq1/two_way:fallback | 90.5% | 0.7 | 0.03423 | 0.00898 | -0.00031 (0.00022) | 0.00992 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 95.3% | 0.5 | 0.03965 | 0.01031 | -0.00031 (0.00022) | 0.00992 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 78.0% | 0.9 | 0.00894 | 0.00229 | -0.00020 (0.00008) | 0.00365 |  |  |
| cohort/rq2/two_way | 91.8% | 0.6 | 0.01311 | 0.00342 | -0.00020 (0.00008) | 0.00365 | 0.0% |  |
| cohort/rq2/pigeonhole | 96.5% | 0.4 | 0.01568 | 0.00406 | -0.00020 (0.00008) | 0.00365 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.8% | 0.5 | 0.02638 | 0.00676 | +0.00014 (0.00015) | 0.00669 |  |  |
| in_population/rq1/two_way:estimated | 97.0% | 0.4 | 0.02970 | 0.00765 | +0.00014 (0.00015) | 0.00669 | 0.0% |  |
| in_population/rq1/two_way:fallback | 97.2% | 0.4 | 0.03006 | 0.00775 | +0.00014 (0.00015) | 0.00669 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.03665 | 0.00941 | +0.00014 (0.00015) | 0.00669 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00913 | 0.00234 | +0.00000 (0.00005) | 0.00233 |  |  |
| in_population/rq2/two_way | 97.2% | 0.4 | 0.01082 | 0.00279 | +0.00000 (0.00005) | 0.00233 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.4% | 0.2 | 0.01394 | 0.00358 | +0.00000 (0.00005) | 0.00233 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 68.8% | 1.0 | 0.01000 | 0.00256 | +0.00001 (0.00011) | 0.00511 |  |  |
| thousand/rq1/two_way:estimated | 90.0% | 0.7 | 0.01675 | 0.00441 | +0.00001 (0.00011) | 0.00511 | 0.0% |  |
| thousand/rq1/two_way:fallback | 90.8% | 0.6 | 0.01735 | 0.00459 | +0.00001 (0.00011) | 0.00511 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 93.8% | 0.5 | 0.01896 | 0.00498 | +0.00001 (0.00011) | 0.00511 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 66.2% | 1.1 | 0.00347 | 0.00089 | -0.00017 (0.00004) | 0.00185 |  |  |
| thousand/rq2/two_way | 92.0% | 0.6 | 0.00668 | 0.00177 | -0.00017 (0.00004) | 0.00185 | 0.0% |  |
| thousand/rq2/pigeonhole | 95.5% | 0.5 | 0.00742 | 0.00195 | -0.00017 (0.00004) | 0.00185 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 90.0% | 0.7 | 0.03362 | 0.00878 | -0.00031 (0.00022) | 0.00992 |  |  |
| in_population/rq1/two_way:chosen | 97.0% | 0.4 | 0.02970 | 0.00765 | +0.00014 (0.00015) | 0.00669 |  |  |
| thousand/rq1/two_way:chosen | 90.0% | 0.7 | 0.01675 | 0.00441 | +0.00001 (0.00011) | 0.00511 |  |  |

### informative/k0.6/rho0.1

2000 corpora; fallback shares in 0.0%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 69.5% | 1.0 | 0.02504 | 0.00643 | -0.00047 (0.00028) | 0.01266 |  |  |
| cohort/rq1/two_way:estimated | 87.6% | 0.7 | 0.04132 | 0.01091 | -0.00047 (0.00028) | 0.01266 | 0.0% |  |
| cohort/rq1/two_way:fallback | 88.3% | 0.7 | 0.04200 | 0.01116 | -0.00047 (0.00028) | 0.01266 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 92.1% | 0.6 | 0.04658 | 0.01228 | -0.00047 (0.00028) | 0.01266 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 65.8% | 1.1 | 0.00902 | 0.00231 | -0.00028 (0.00011) | 0.00477 |  |  |
| cohort/rq2/two_way | 90.2% | 0.7 | 0.01663 | 0.00439 | -0.00028 (0.00011) | 0.00477 | 0.0% |  |
| cohort/rq2/pigeonhole | 94.5% | 0.5 | 0.01875 | 0.00491 | -0.00028 (0.00011) | 0.00477 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.7% | 0.5 | 0.02678 | 0.00687 | +0.00015 (0.00015) | 0.00681 |  |  |
| in_population/rq1/two_way:estimated | 98.0% | 0.3 | 0.03325 | 0.00862 | +0.00015 (0.00015) | 0.00681 | 0.0% |  |
| in_population/rq1/two_way:fallback | 98.1% | 0.3 | 0.03370 | 0.00875 | +0.00015 (0.00015) | 0.00681 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.5% | 0.2 | 0.03997 | 0.01032 | +0.00015 (0.00015) | 0.00681 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 94.9% | 0.5 | 0.00926 | 0.00237 | +0.00001 (0.00005) | 0.00237 |  |  |
| in_population/rq2/two_way | 98.3% | 0.3 | 0.01248 | 0.00325 | +0.00001 (0.00005) | 0.00237 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.7% | 0.1 | 0.01540 | 0.00397 | +0.00001 (0.00005) | 0.00237 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 56.0% | 1.1 | 0.01015 | 0.00260 | -0.00001 (0.00015) | 0.00691 |  |  |
| thousand/rq1/two_way:estimated | 88.5% | 0.7 | 0.02192 | 0.00584 | -0.00001 (0.00015) | 0.00691 | 0.0% |  |
| thousand/rq1/two_way:fallback | 89.4% | 0.7 | 0.02257 | 0.00603 | -0.00001 (0.00015) | 0.00691 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 91.8% | 0.6 | 0.02375 | 0.00632 | -0.00001 (0.00015) | 0.00691 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 53.0% | 1.1 | 0.00352 | 0.00090 | -0.00024 (0.00006) | 0.00252 |  |  |
| thousand/rq2/two_way | 91.0% | 0.6 | 0.00897 | 0.00239 | -0.00024 (0.00006) | 0.00252 | 0.0% |  |
| thousand/rq2/pigeonhole | 93.5% | 0.5 | 0.00949 | 0.00252 | -0.00024 (0.00006) | 0.00252 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 87.6% | 0.7 | 0.04132 | 0.01091 | -0.00047 (0.00028) | 0.01266 |  |  |
| in_population/rq1/two_way:chosen | 98.0% | 0.3 | 0.03325 | 0.00862 | +0.00015 (0.00015) | 0.00681 |  |  |
| thousand/rq1/two_way:chosen | 88.5% | 0.7 | 0.02192 | 0.00584 | -0.00001 (0.00015) | 0.00691 |  |  |

### trait-asks/rho0.05

2000 corpora; fallback shares in 6.6%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 87.1% | 0.7 | 0.02115 | 0.00542 | -0.00005 (0.00015) | 0.00692 |  |  |
| cohort/rq1/two_way:estimated | 94.4% | 0.5 | 0.02687 | 0.00691 | -0.00005 (0.00015) | 0.00692 | 0.0% |  |
| cohort/rq1/two_way:fallback | 94.3% | 0.5 | 0.02687 | 0.00691 | -0.00005 (0.00015) | 0.00692 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 97.8% | 0.3 | 0.03190 | 0.00818 | -0.00005 (0.00015) | 0.00692 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 83.8% | 0.8 | 0.00928 | 0.00238 | -0.00006 (0.00007) | 0.00332 |  |  |
| cohort/rq2/two_way | 94.3% | 0.5 | 0.01269 | 0.00327 | -0.00006 (0.00007) | 0.00332 | 0.0% |  |
| cohort/rq2/pigeonhole | 98.0% | 0.3 | 0.01567 | 0.00402 | -0.00006 (0.00007) | 0.00332 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.2% | 0.5 | 0.02172 | 0.00556 | +0.00008 (0.00012) | 0.00548 |  |  |
| in_population/rq1/two_way:estimated | 96.0% | 0.4 | 0.02322 | 0.00594 | +0.00008 (0.00012) | 0.00548 | 0.0% |  |
| in_population/rq1/two_way:fallback | 96.0% | 0.4 | 0.02323 | 0.00594 | +0.00008 (0.00012) | 0.00548 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.02938 | 0.00752 | +0.00008 (0.00012) | 0.00548 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.1% | 0.5 | 0.00951 | 0.00244 | +0.00000 (0.00005) | 0.00243 |  |  |
| in_population/rq2/two_way | 96.8% | 0.4 | 0.01048 | 0.00268 | +0.00000 (0.00005) | 0.00243 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.2% | 0.2 | 0.01421 | 0.00363 | +0.00000 (0.00005) | 0.00243 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 82.5% | 0.9 | 0.00824 | 0.00211 | +0.00005 (0.00007) | 0.00302 |  |  |
| thousand/rq1/two_way:estimated | 95.0% | 0.5 | 0.01151 | 0.00295 | +0.00005 (0.00007) | 0.00302 | 0.0% |  |
| thousand/rq1/two_way:fallback | 94.8% | 0.5 | 0.01152 | 0.00295 | +0.00005 (0.00007) | 0.00302 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 97.8% | 0.3 | 0.01336 | 0.00342 | +0.00005 (0.00007) | 0.00302 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 79.1% | 0.9 | 0.00362 | 0.00093 | +0.00000 (0.00003) | 0.00144 |  |  |
| thousand/rq2/two_way | 94.5% | 0.5 | 0.00564 | 0.00145 | +0.00000 (0.00003) | 0.00144 | 0.0% |  |
| thousand/rq2/pigeonhole | 98.0% | 0.3 | 0.00671 | 0.00172 | +0.00000 (0.00003) | 0.00144 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.4% | 0.5 | 0.02686 | 0.00690 | -0.00005 (0.00015) | 0.00692 |  |  |
| in_population/rq1/two_way:chosen | 96.0% | 0.4 | 0.02322 | 0.00594 | +0.00008 (0.00012) | 0.00548 |  |  |
| thousand/rq1/two_way:chosen | 95.0% | 0.5 | 0.01151 | 0.00295 | +0.00005 (0.00007) | 0.00302 |  |  |

### trait-asks/rho0.1

2000 corpora; fallback shares in 8.1%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 80.0% | 0.9 | 0.02132 | 0.00546 | -0.00006 (0.00019) | 0.00831 |  |  |
| cohort/rq1/two_way:estimated | 94.0% | 0.5 | 0.03205 | 0.00827 | -0.00006 (0.00019) | 0.00831 | 0.0% |  |
| cohort/rq1/two_way:fallback | 94.0% | 0.5 | 0.03202 | 0.00826 | -0.00006 (0.00019) | 0.00831 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 97.2% | 0.4 | 0.03644 | 0.00937 | -0.00006 (0.00019) | 0.00831 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 74.0% | 1.0 | 0.00939 | 0.00240 | -0.00007 (0.00009) | 0.00417 |  |  |
| cohort/rq2/two_way | 94.0% | 0.5 | 0.01574 | 0.00408 | -0.00007 (0.00009) | 0.00417 | 0.0% |  |
| cohort/rq2/pigeonhole | 97.2% | 0.4 | 0.01827 | 0.00471 | -0.00007 (0.00009) | 0.00417 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.2% | 0.5 | 0.02193 | 0.00562 | +0.00008 (0.00012) | 0.00555 |  |  |
| in_population/rq1/two_way:estimated | 96.5% | 0.4 | 0.02489 | 0.00637 | +0.00008 (0.00012) | 0.00555 | 0.0% |  |
| in_population/rq1/two_way:fallback | 96.6% | 0.4 | 0.02490 | 0.00637 | +0.00008 (0.00012) | 0.00555 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.4% | 0.2 | 0.03100 | 0.00793 | +0.00008 (0.00012) | 0.00555 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.3% | 0.5 | 0.00965 | 0.00247 | +0.00001 (0.00006) | 0.00247 |  |  |
| in_population/rq2/two_way | 97.7% | 0.3 | 0.01154 | 0.00296 | +0.00001 (0.00006) | 0.00247 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01517 | 0.00388 | +0.00001 (0.00006) | 0.00247 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 72.2% | 1.0 | 0.00832 | 0.00213 | +0.00006 (0.00008) | 0.00379 |  |  |
| thousand/rq1/two_way:estimated | 94.9% | 0.5 | 0.01431 | 0.00368 | +0.00006 (0.00008) | 0.00379 | 0.0% |  |
| thousand/rq1/two_way:fallback | 94.9% | 0.5 | 0.01431 | 0.00368 | +0.00006 (0.00008) | 0.00379 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 97.0% | 0.4 | 0.01588 | 0.00408 | +0.00006 (0.00008) | 0.00379 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 67.7% | 1.0 | 0.00367 | 0.00094 | +0.00001 (0.00004) | 0.00186 |  |  |
| thousand/rq2/two_way | 94.8% | 0.5 | 0.00727 | 0.00188 | +0.00001 (0.00004) | 0.00186 | 0.0% |  |
| thousand/rq2/pigeonhole | 97.3% | 0.4 | 0.00815 | 0.00210 | +0.00001 (0.00004) | 0.00186 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.0% | 0.5 | 0.03203 | 0.00827 | -0.00006 (0.00019) | 0.00831 |  |  |
| in_population/rq1/two_way:chosen | 96.5% | 0.4 | 0.02489 | 0.00637 | +0.00008 (0.00012) | 0.00555 |  |  |
| thousand/rq1/two_way:chosen | 94.8% | 0.5 | 0.01430 | 0.00368 | +0.00006 (0.00008) | 0.00379 |  |  |

### trait-calls/rho0.05

2000 corpora; fallback shares in 6.2%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 87.5% | 0.7 | 0.02126 | 0.00545 | -0.00003 (0.00016) | 0.00694 |  |  |
| cohort/rq1/two_way:estimated | 94.2% | 0.5 | 0.02697 | 0.00693 | -0.00003 (0.00016) | 0.00694 | 0.0% |  |
| cohort/rq1/two_way:fallback | 94.2% | 0.5 | 0.02697 | 0.00693 | -0.00003 (0.00016) | 0.00694 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 97.8% | 0.3 | 0.03213 | 0.00824 | -0.00003 (0.00016) | 0.00694 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 83.9% | 0.8 | 0.00932 | 0.00239 | -0.00006 (0.00007) | 0.00332 |  |  |
| cohort/rq2/two_way | 94.6% | 0.5 | 0.01272 | 0.00328 | -0.00006 (0.00007) | 0.00332 | 0.0% |  |
| cohort/rq2/pigeonhole | 98.0% | 0.3 | 0.01574 | 0.00404 | -0.00006 (0.00007) | 0.00332 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02183 | 0.00559 | +0.00010 (0.00012) | 0.00551 |  |  |
| in_population/rq1/two_way:estimated | 96.0% | 0.4 | 0.02333 | 0.00597 | +0.00010 (0.00012) | 0.00551 | 0.0% |  |
| in_population/rq1/two_way:fallback | 96.1% | 0.4 | 0.02333 | 0.00597 | +0.00010 (0.00012) | 0.00551 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.3% | 0.2 | 0.02962 | 0.00758 | +0.00010 (0.00012) | 0.00551 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 94.8% | 0.5 | 0.00956 | 0.00245 | +0.00001 (0.00005) | 0.00245 |  |  |
| in_population/rq2/two_way | 96.6% | 0.4 | 0.01051 | 0.00269 | +0.00001 (0.00005) | 0.00245 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.3% | 0.2 | 0.01429 | 0.00365 | +0.00001 (0.00005) | 0.00245 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 82.5% | 0.8 | 0.00828 | 0.00212 | +0.00006 (0.00007) | 0.00303 |  |  |
| thousand/rq1/two_way:estimated | 95.0% | 0.5 | 0.01153 | 0.00296 | +0.00006 (0.00007) | 0.00303 | 0.0% |  |
| thousand/rq1/two_way:fallback | 95.0% | 0.5 | 0.01154 | 0.00296 | +0.00006 (0.00007) | 0.00303 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 98.0% | 0.3 | 0.01343 | 0.00344 | +0.00006 (0.00007) | 0.00303 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 79.1% | 0.9 | 0.00363 | 0.00093 | +0.00000 (0.00003) | 0.00145 |  |  |
| thousand/rq2/two_way | 94.4% | 0.5 | 0.00565 | 0.00145 | +0.00000 (0.00003) | 0.00145 | 0.0% |  |
| thousand/rq2/pigeonhole | 98.0% | 0.3 | 0.00674 | 0.00173 | +0.00000 (0.00003) | 0.00145 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.2% | 0.5 | 0.02696 | 0.00693 | -0.00003 (0.00016) | 0.00694 |  |  |
| in_population/rq1/two_way:chosen | 96.0% | 0.4 | 0.02332 | 0.00597 | +0.00010 (0.00012) | 0.00551 |  |  |
| thousand/rq1/two_way:chosen | 95.1% | 0.5 | 0.01153 | 0.00296 | +0.00006 (0.00007) | 0.00303 |  |  |

### trait-calls/rho0.1

2000 corpora; fallback shares in 8.3%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 80.0% | 0.9 | 0.02154 | 0.00552 | -0.00004 (0.00019) | 0.00834 |  |  |
| cohort/rq1/two_way:estimated | 94.0% | 0.5 | 0.03222 | 0.00832 | -0.00004 (0.00019) | 0.00834 | 0.0% |  |
| cohort/rq1/two_way:fallback | 94.0% | 0.5 | 0.03219 | 0.00831 | -0.00004 (0.00019) | 0.00834 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 97.2% | 0.4 | 0.03683 | 0.00948 | -0.00004 (0.00019) | 0.00834 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 74.5% | 1.0 | 0.00947 | 0.00243 | -0.00007 (0.00009) | 0.00417 |  |  |
| cohort/rq2/two_way | 94.1% | 0.5 | 0.01579 | 0.00409 | -0.00007 (0.00009) | 0.00417 | 0.0% |  |
| cohort/rq2/pigeonhole | 97.3% | 0.4 | 0.01840 | 0.00474 | -0.00007 (0.00009) | 0.00417 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02215 | 0.00567 | +0.00011 (0.00013) | 0.00560 |  |  |
| in_population/rq1/two_way:estimated | 96.8% | 0.4 | 0.02510 | 0.00642 | +0.00011 (0.00013) | 0.00560 | 0.0% |  |
| in_population/rq1/two_way:fallback | 96.8% | 0.4 | 0.02510 | 0.00642 | +0.00011 (0.00013) | 0.00560 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.5% | 0.2 | 0.03148 | 0.00805 | +0.00011 (0.00013) | 0.00560 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 94.5% | 0.5 | 0.00974 | 0.00249 | +0.00002 (0.00006) | 0.00250 |  |  |
| in_population/rq2/two_way | 97.8% | 0.3 | 0.01161 | 0.00297 | +0.00002 (0.00006) | 0.00250 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01534 | 0.00392 | +0.00002 (0.00006) | 0.00250 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 72.5% | 1.0 | 0.00841 | 0.00215 | +0.00006 (0.00009) | 0.00381 |  |  |
| thousand/rq1/two_way:estimated | 94.6% | 0.5 | 0.01435 | 0.00369 | +0.00006 (0.00009) | 0.00381 | 0.0% |  |
| thousand/rq1/two_way:fallback | 94.5% | 0.5 | 0.01435 | 0.00369 | +0.00006 (0.00009) | 0.00381 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 96.9% | 0.4 | 0.01600 | 0.00411 | +0.00006 (0.00009) | 0.00381 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 67.3% | 1.0 | 0.00370 | 0.00095 | +0.00000 (0.00004) | 0.00187 |  |  |
| thousand/rq2/two_way | 95.0% | 0.5 | 0.00729 | 0.00188 | +0.00000 (0.00004) | 0.00187 | 0.0% |  |
| thousand/rq2/pigeonhole | 97.3% | 0.4 | 0.00820 | 0.00211 | +0.00000 (0.00004) | 0.00187 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.0% | 0.5 | 0.03220 | 0.00832 | -0.00004 (0.00019) | 0.00834 |  |  |
| in_population/rq1/two_way:chosen | 96.8% | 0.4 | 0.02509 | 0.00642 | +0.00011 (0.00013) | 0.00560 |  |  |
| thousand/rq1/two_way:chosen | 94.5% | 0.5 | 0.01434 | 0.00369 | +0.00006 (0.00009) | 0.00381 |  |  |

### carry/rho0.05

2000 corpora; fallback shares in 8.1%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 78.8% | 0.9 | 0.02133 | 0.00547 | -0.00006 (0.00019) | 0.00846 |  |  |
| cohort/rq1/two_way:estimated | 87.6% | 0.7 | 0.02668 | 0.00685 | -0.00006 (0.00019) | 0.00846 | 0.0% |  |
| cohort/rq1/two_way:fallback | 87.8% | 0.7 | 0.02666 | 0.00685 | -0.00006 (0.00019) | 0.00846 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 94.4% | 0.5 | 0.03180 | 0.00815 | -0.00006 (0.00019) | 0.00846 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 83.8% | 0.8 | 0.00928 | 0.00238 | -0.00006 (0.00007) | 0.00332 |  |  |
| cohort/rq2/two_way | 94.5% | 0.5 | 0.01269 | 0.00327 | -0.00006 (0.00007) | 0.00332 | 0.0% |  |
| cohort/rq2/pigeonhole | 98.0% | 0.3 | 0.01567 | 0.00402 | -0.00006 (0.00007) | 0.00332 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02194 | 0.00562 | +0.00008 (0.00012) | 0.00555 |  |  |
| in_population/rq1/two_way:estimated | 95.9% | 0.4 | 0.02340 | 0.00599 | +0.00008 (0.00012) | 0.00555 | 0.0% |  |
| in_population/rq1/two_way:fallback | 95.9% | 0.4 | 0.02340 | 0.00599 | +0.00008 (0.00012) | 0.00555 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.02958 | 0.00757 | +0.00008 (0.00012) | 0.00555 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.1% | 0.5 | 0.00951 | 0.00244 | +0.00000 (0.00005) | 0.00243 |  |  |
| in_population/rq2/two_way | 96.8% | 0.4 | 0.01047 | 0.00268 | +0.00000 (0.00005) | 0.00243 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.3% | 0.2 | 0.01421 | 0.00363 | +0.00000 (0.00005) | 0.00243 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 71.2% | 1.0 | 0.00832 | 0.00213 | +0.00006 (0.00009) | 0.00388 |  |  |
| thousand/rq1/two_way:estimated | 86.1% | 0.8 | 0.01152 | 0.00295 | +0.00006 (0.00009) | 0.00388 | 0.0% |  |
| thousand/rq1/two_way:fallback | 86.0% | 0.8 | 0.01153 | 0.00295 | +0.00006 (0.00009) | 0.00388 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 92.0% | 0.6 | 0.01339 | 0.00343 | +0.00006 (0.00009) | 0.00388 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 79.0% | 0.9 | 0.00362 | 0.00093 | +0.00000 (0.00003) | 0.00144 |  |  |
| thousand/rq2/two_way | 94.3% | 0.5 | 0.00564 | 0.00145 | +0.00000 (0.00003) | 0.00144 | 0.0% |  |
| thousand/rq2/pigeonhole | 98.0% | 0.3 | 0.00671 | 0.00172 | +0.00000 (0.00003) | 0.00144 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 87.6% | 0.7 | 0.02667 | 0.00685 | -0.00006 (0.00019) | 0.00846 |  |  |
| in_population/rq1/two_way:chosen | 95.9% | 0.4 | 0.02340 | 0.00598 | +0.00008 (0.00012) | 0.00555 |  |  |
| thousand/rq1/two_way:chosen | 86.1% | 0.8 | 0.01151 | 0.00295 | +0.00006 (0.00009) | 0.00388 |  |  |

### carry/rho0.1

2000 corpora; fallback shares in 12.1%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 68.1% | 1.0 | 0.02169 | 0.00556 | -0.00008 (0.00024) | 0.01090 |  |  |
| cohort/rq1/two_way:estimated | 84.0% | 0.8 | 0.03175 | 0.00819 | -0.00008 (0.00024) | 0.01090 | 0.0% |  |
| cohort/rq1/two_way:fallback | 84.0% | 0.8 | 0.03167 | 0.00817 | -0.00008 (0.00024) | 0.01090 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 90.0% | 0.7 | 0.03623 | 0.00931 | -0.00008 (0.00024) | 0.01090 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 73.9% | 1.0 | 0.00939 | 0.00240 | -0.00007 (0.00009) | 0.00417 |  |  |
| cohort/rq2/two_way | 94.0% | 0.5 | 0.01574 | 0.00408 | -0.00007 (0.00009) | 0.00417 | 0.0% |  |
| cohort/rq2/pigeonhole | 97.3% | 0.4 | 0.01827 | 0.00471 | -0.00007 (0.00009) | 0.00417 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02239 | 0.00573 | +0.00007 (0.00013) | 0.00569 |  |  |
| in_population/rq1/two_way:estimated | 96.5% | 0.4 | 0.02525 | 0.00646 | +0.00007 (0.00013) | 0.00569 | 0.0% |  |
| in_population/rq1/two_way:fallback | 96.5% | 0.4 | 0.02525 | 0.00646 | +0.00007 (0.00013) | 0.00569 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.4% | 0.2 | 0.03141 | 0.00804 | +0.00007 (0.00013) | 0.00569 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00964 | 0.00247 | +0.00001 (0.00006) | 0.00247 |  |  |
| in_population/rq2/two_way | 97.7% | 0.3 | 0.01154 | 0.00296 | +0.00001 (0.00006) | 0.00247 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01516 | 0.00388 | +0.00001 (0.00006) | 0.00247 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 58.8% | 1.1 | 0.00849 | 0.00217 | +0.00007 (0.00012) | 0.00518 |  |  |
| thousand/rq1/two_way:estimated | 83.0% | 0.8 | 0.01432 | 0.00368 | +0.00007 (0.00012) | 0.00518 | 0.0% |  |
| thousand/rq1/two_way:fallback | 83.1% | 0.8 | 0.01432 | 0.00368 | +0.00007 (0.00012) | 0.00518 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 87.7% | 0.7 | 0.01593 | 0.00409 | +0.00007 (0.00012) | 0.00518 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 68.0% | 1.0 | 0.00367 | 0.00094 | +0.00001 (0.00004) | 0.00186 |  |  |
| thousand/rq2/two_way | 94.9% | 0.5 | 0.00727 | 0.00188 | +0.00001 (0.00004) | 0.00186 | 0.0% |  |
| thousand/rq2/pigeonhole | 97.3% | 0.4 | 0.00815 | 0.00210 | +0.00001 (0.00004) | 0.00186 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 84.0% | 0.8 | 0.03170 | 0.00818 | -0.00008 (0.00024) | 0.01090 |  |  |
| in_population/rq1/two_way:chosen | 96.5% | 0.4 | 0.02524 | 0.00646 | +0.00007 (0.00013) | 0.00569 |  |  |
| thousand/rq1/two_way:chosen | 83.0% | 0.8 | 0.01432 | 0.00368 | +0.00007 (0.00012) | 0.00518 |  |  |

### carry-0.1/rho0.1

2000 corpora; fallback shares in 8.6%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 77.5% | 0.9 | 0.02138 | 0.00548 | -0.00006 (0.00020) | 0.00880 |  |  |
| cohort/rq1/two_way:estimated | 92.5% | 0.6 | 0.03197 | 0.00825 | -0.00006 (0.00020) | 0.00880 | 0.0% |  |
| cohort/rq1/two_way:fallback | 92.2% | 0.6 | 0.03194 | 0.00824 | -0.00006 (0.00020) | 0.00880 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 96.5% | 0.4 | 0.03637 | 0.00935 | -0.00006 (0.00020) | 0.00880 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 73.9% | 1.0 | 0.00939 | 0.00240 | -0.00007 (0.00009) | 0.00417 |  |  |
| cohort/rq2/two_way | 94.0% | 0.5 | 0.01574 | 0.00408 | -0.00007 (0.00009) | 0.00417 | 0.0% |  |
| cohort/rq2/pigeonhole | 97.3% | 0.4 | 0.01827 | 0.00471 | -0.00007 (0.00009) | 0.00417 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.5% | 0.5 | 0.02200 | 0.00564 | +0.00008 (0.00012) | 0.00557 |  |  |
| in_population/rq1/two_way:estimated | 96.7% | 0.4 | 0.02495 | 0.00639 | +0.00008 (0.00012) | 0.00557 | 0.0% |  |
| in_population/rq1/two_way:fallback | 96.7% | 0.4 | 0.02496 | 0.00639 | +0.00008 (0.00012) | 0.00557 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.4% | 0.2 | 0.03105 | 0.00795 | +0.00008 (0.00012) | 0.00557 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00964 | 0.00247 | +0.00001 (0.00006) | 0.00247 |  |  |
| in_population/rq2/two_way | 97.7% | 0.3 | 0.01154 | 0.00296 | +0.00001 (0.00006) | 0.00247 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01516 | 0.00388 | +0.00001 (0.00006) | 0.00247 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 69.5% | 1.0 | 0.00835 | 0.00214 | +0.00006 (0.00009) | 0.00406 |  |  |
| thousand/rq1/two_way:estimated | 92.9% | 0.6 | 0.01430 | 0.00368 | +0.00006 (0.00009) | 0.00406 | 0.0% |  |
| thousand/rq1/two_way:fallback | 92.8% | 0.6 | 0.01431 | 0.00368 | +0.00006 (0.00009) | 0.00406 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 95.6% | 0.5 | 0.01588 | 0.00408 | +0.00006 (0.00009) | 0.00406 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 68.0% | 1.0 | 0.00367 | 0.00094 | +0.00001 (0.00004) | 0.00186 |  |  |
| thousand/rq2/two_way | 94.9% | 0.5 | 0.00727 | 0.00188 | +0.00001 (0.00004) | 0.00186 | 0.0% |  |
| thousand/rq2/pigeonhole | 97.3% | 0.4 | 0.00815 | 0.00210 | +0.00001 (0.00004) | 0.00186 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 92.5% | 0.6 | 0.03196 | 0.00825 | -0.00006 (0.00020) | 0.00880 |  |  |
| in_population/rq1/two_way:chosen | 96.7% | 0.4 | 0.02495 | 0.00638 | +0.00008 (0.00012) | 0.00557 |  |  |
| thousand/rq1/two_way:chosen | 93.0% | 0.6 | 0.01430 | 0.00368 | +0.00006 (0.00009) | 0.00406 |  |  |

### carry-0.2/rho0.1

2000 corpora; fallback shares in 9.6%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 74.9% | 1.0 | 0.02144 | 0.00550 | -0.00007 (0.00021) | 0.00930 |  |  |
| cohort/rq1/two_way:estimated | 90.8% | 0.6 | 0.03190 | 0.00823 | -0.00007 (0.00021) | 0.00930 | 0.0% |  |
| cohort/rq1/two_way:fallback | 90.7% | 0.6 | 0.03186 | 0.00822 | -0.00007 (0.00021) | 0.00930 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 95.5% | 0.5 | 0.03631 | 0.00934 | -0.00007 (0.00021) | 0.00930 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 73.9% | 1.0 | 0.00939 | 0.00240 | -0.00007 (0.00009) | 0.00417 |  |  |
| cohort/rq2/two_way | 94.0% | 0.5 | 0.01574 | 0.00408 | -0.00007 (0.00009) | 0.00417 | 0.0% |  |
| cohort/rq2/pigeonhole | 97.3% | 0.4 | 0.01827 | 0.00471 | -0.00007 (0.00009) | 0.00417 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.6% | 0.5 | 0.02209 | 0.00566 | +0.00008 (0.00013) | 0.00560 |  |  |
| in_population/rq1/two_way:estimated | 96.7% | 0.4 | 0.02501 | 0.00640 | +0.00008 (0.00013) | 0.00560 | 0.0% |  |
| in_population/rq1/two_way:fallback | 96.7% | 0.4 | 0.02502 | 0.00640 | +0.00008 (0.00013) | 0.00560 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.4% | 0.2 | 0.03111 | 0.00796 | +0.00008 (0.00013) | 0.00560 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00964 | 0.00247 | +0.00001 (0.00006) | 0.00247 |  |  |
| in_population/rq2/two_way | 97.7% | 0.3 | 0.01154 | 0.00296 | +0.00001 (0.00006) | 0.00247 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.5% | 0.2 | 0.01516 | 0.00388 | +0.00001 (0.00006) | 0.00247 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 66.4% | 1.1 | 0.00838 | 0.00214 | +0.00006 (0.00010) | 0.00433 |  |  |
| thousand/rq1/two_way:estimated | 90.8% | 0.6 | 0.01431 | 0.00368 | +0.00006 (0.00010) | 0.00433 | 0.0% |  |
| thousand/rq1/two_way:fallback | 90.8% | 0.6 | 0.01431 | 0.00368 | +0.00006 (0.00010) | 0.00433 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 94.1% | 0.5 | 0.01588 | 0.00408 | +0.00006 (0.00010) | 0.00433 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 68.0% | 1.0 | 0.00367 | 0.00094 | +0.00001 (0.00004) | 0.00186 |  |  |
| thousand/rq2/two_way | 94.9% | 0.5 | 0.00727 | 0.00188 | +0.00001 (0.00004) | 0.00186 | 0.0% |  |
| thousand/rq2/pigeonhole | 97.3% | 0.4 | 0.00815 | 0.00210 | +0.00001 (0.00004) | 0.00186 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 90.8% | 0.6 | 0.03188 | 0.00823 | -0.00007 (0.00021) | 0.00930 |  |  |
| in_population/rq1/two_way:chosen | 96.7% | 0.4 | 0.02501 | 0.00640 | +0.00008 (0.00013) | 0.00560 |  |  |
| thousand/rq1/two_way:chosen | 90.8% | 0.6 | 0.01430 | 0.00368 | +0.00006 (0.00010) | 0.00433 |  |  |

### mix/rho0.0

2000 corpora; fallback shares in 6.0%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 94.2% | 0.5 | 0.02190 | 0.00563 | -0.00003 (0.00013) | 0.00564 |  |  |
| cohort/rq1/two_way:estimated | 94.0% | 0.5 | 0.02191 | 0.00562 | -0.00003 (0.00013) | 0.00564 | 0.0% |  |
| cohort/rq1/two_way:fallback | 94.2% | 0.5 | 0.02199 | 0.00564 | -0.00003 (0.00013) | 0.00564 | 0.0% |  |
| cohort/rq1/pigeonhole:estimated | 98.8% | 0.2 | 0.02818 | 0.00742 | -0.00003 (0.00013) | 0.00564 |  | 0.033% (max 21.26%) |
| cohort/rq1/pigeonhole:fallback | 98.8% | 0.2 | 0.02812 | 0.00720 | -0.00003 (0.00013) | 0.00564 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 94.5% | 0.5 | 0.00925 | 0.00237 | -0.00004 (0.00005) | 0.00237 |  |  |
| cohort/rq2/two_way | 94.5% | 0.5 | 0.00908 | 0.00233 | -0.00004 (0.00005) | 0.00237 | 0.0% |  |
| cohort/rq2/pigeonhole | 99.4% | 0.2 | 0.01297 | 0.00332 | -0.00004 (0.00005) | 0.00237 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 95.0% | 0.5 | 0.02244 | 0.00575 | +0.00012 (0.00013) | 0.00562 |  |  |
| in_population/rq1/two_way:estimated | 95.1% | 0.5 | 0.02248 | 0.00575 | +0.00012 (0.00013) | 0.00562 | 0.0% |  |
| in_population/rq1/two_way:fallback | 95.2% | 0.5 | 0.02248 | 0.00575 | +0.00012 (0.00013) | 0.00562 | 0.0% |  |
| in_population/rq1/pigeonhole:estimated | 98.9% | 0.2 | 0.02876 | 0.00736 | +0.00012 (0.00013) | 0.00562 |  | 0.000% (max 0.15%) |
| in_population/rq1/pigeonhole:fallback | 98.8% | 0.2 | 0.02876 | 0.00736 | +0.00012 (0.00013) | 0.00562 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.3% | 0.5 | 0.00946 | 0.00243 | -0.00001 (0.00005) | 0.00240 |  |  |
| in_population/rq2/two_way | 94.8% | 0.5 | 0.00947 | 0.00242 | -0.00001 (0.00005) | 0.00240 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.4% | 0.2 | 0.01343 | 0.00343 | -0.00001 (0.00005) | 0.00240 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 95.2% | 0.5 | 0.00850 | 0.00218 | +0.00006 (0.00005) | 0.00213 |  |  |
| thousand/rq1/two_way:estimated | 95.3% | 0.5 | 0.00856 | 0.00219 | +0.00006 (0.00005) | 0.00213 | 0.0% |  |
| thousand/rq1/two_way:fallback | 95.7% | 0.5 | 0.00856 | 0.00218 | +0.00006 (0.00005) | 0.00213 | 0.0% |  |
| thousand/rq1/pigeonhole:estimated | 99.1% | 0.2 | 0.01093 | 0.00280 | +0.00006 (0.00005) | 0.00213 |  | 0.000% (max 0.05%) |
| thousand/rq1/pigeonhole:fallback | 99.0% | 0.2 | 0.01093 | 0.00279 | +0.00006 (0.00005) | 0.00213 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 94.2% | 0.5 | 0.00361 | 0.00092 | -0.00000 (0.00002) | 0.00094 |  |  |
| thousand/rq2/two_way | 94.2% | 0.5 | 0.00360 | 0.00092 | -0.00000 (0.00002) | 0.00094 | 0.0% |  |
| thousand/rq2/pigeonhole | 99.5% | 0.2 | 0.00512 | 0.00131 | -0.00000 (0.00002) | 0.00094 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 94.0% | 0.5 | 0.02189 | 0.00562 | -0.00003 (0.00013) | 0.00564 |  |  |
| in_population/rq1/two_way:chosen | 95.1% | 0.5 | 0.02247 | 0.00575 | +0.00012 (0.00013) | 0.00562 |  |  |
| thousand/rq1/two_way:chosen | 95.3% | 0.5 | 0.00854 | 0.00218 | +0.00006 (0.00005) | 0.00213 |  |  |

### shift-proportional/rho0.0

2000 corpora; fallback shares in 4.2%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 95.3% | 0.5 | 0.02101 | 0.00538 | -0.00002 (0.00012) | 0.00532 |  |  |
| cohort/rq1/two_way:estimated | 95.1% | 0.5 | 0.02108 | 0.00539 | -0.00002 (0.00012) | 0.00532 | 0.0% |  |
| cohort/rq1/two_way:fallback | 95.1% | 0.5 | 0.02112 | 0.00541 | -0.00002 (0.00012) | 0.00532 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 98.6% | 0.3 | 0.02713 | 0.00693 | -0.00002 (0.00012) | 0.00532 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00919 | 0.00235 | -0.00005 (0.00005) | 0.00235 |  |  |
| cohort/rq2/two_way | 94.2% | 0.5 | 0.00906 | 0.00232 | -0.00005 (0.00005) | 0.00235 | 0.0% |  |
| cohort/rq2/pigeonhole | 99.2% | 0.2 | 0.01283 | 0.00328 | -0.00005 (0.00005) | 0.00235 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02153 | 0.00552 | +0.00010 (0.00012) | 0.00540 |  |  |
| in_population/rq1/two_way:estimated | 94.5% | 0.5 | 0.02160 | 0.00552 | +0.00010 (0.00012) | 0.00540 | 0.0% |  |
| in_population/rq1/two_way:fallback | 94.3% | 0.5 | 0.02160 | 0.00553 | +0.00010 (0.00012) | 0.00540 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 98.5% | 0.3 | 0.02785 | 0.00712 | +0.00010 (0.00012) | 0.00540 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00939 | 0.00241 | -0.00001 (0.00005) | 0.00239 |  |  |
| in_population/rq2/two_way | 95.0% | 0.5 | 0.00940 | 0.00240 | -0.00001 (0.00005) | 0.00239 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.2% | 0.2 | 0.01326 | 0.00339 | -0.00001 (0.00005) | 0.00239 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 95.7% | 0.5 | 0.00817 | 0.00209 | +0.00004 (0.00005) | 0.00205 |  |  |
| thousand/rq1/two_way:estimated | 95.8% | 0.4 | 0.00820 | 0.00209 | +0.00004 (0.00005) | 0.00205 | 0.0% |  |
| thousand/rq1/two_way:fallback | 95.9% | 0.4 | 0.00821 | 0.00210 | +0.00004 (0.00005) | 0.00205 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.01057 | 0.00270 | +0.00004 (0.00005) | 0.00205 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 94.2% | 0.5 | 0.00357 | 0.00091 | -0.00000 (0.00002) | 0.00094 |  |  |
| thousand/rq2/two_way | 93.7% | 0.5 | 0.00357 | 0.00091 | -0.00000 (0.00002) | 0.00094 | 0.0% |  |
| thousand/rq2/pigeonhole | 99.5% | 0.2 | 0.00505 | 0.00129 | -0.00000 (0.00002) | 0.00094 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 95.2% | 0.5 | 0.02106 | 0.00539 | -0.00002 (0.00012) | 0.00532 |  |  |
| in_population/rq1/two_way:chosen | 94.4% | 0.5 | 0.02160 | 0.00552 | +0.00010 (0.00012) | 0.00540 |  |  |
| thousand/rq1/two_way:chosen | 95.8% | 0.5 | 0.00819 | 0.00209 | +0.00004 (0.00005) | 0.00205 |  |  |

### shift-by-kind/rho0.0

2000 corpora; fallback shares in 4.2%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 95.3% | 0.5 | 0.02101 | 0.00538 | -0.00002 (0.00012) | 0.00532 |  |  |
| cohort/rq1/two_way:estimated | 95.2% | 0.5 | 0.02108 | 0.00539 | -0.00002 (0.00012) | 0.00532 | 0.0% |  |
| cohort/rq1/two_way:fallback | 95.1% | 0.5 | 0.02112 | 0.00541 | -0.00002 (0.00012) | 0.00532 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 98.6% | 0.3 | 0.02713 | 0.00693 | -0.00002 (0.00012) | 0.00532 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00919 | 0.00235 | -0.00005 (0.00005) | 0.00235 |  |  |
| cohort/rq2/two_way | 94.2% | 0.5 | 0.00906 | 0.00232 | -0.00005 (0.00005) | 0.00235 | 0.0% |  |
| cohort/rq2/pigeonhole | 99.2% | 0.2 | 0.01283 | 0.00328 | -0.00005 (0.00005) | 0.00235 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02153 | 0.00552 | +0.00010 (0.00012) | 0.00540 |  |  |
| in_population/rq1/two_way:estimated | 94.5% | 0.5 | 0.02160 | 0.00552 | +0.00010 (0.00012) | 0.00540 | 0.0% |  |
| in_population/rq1/two_way:fallback | 94.3% | 0.5 | 0.02160 | 0.00553 | +0.00010 (0.00012) | 0.00540 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 98.5% | 0.3 | 0.02785 | 0.00712 | +0.00010 (0.00012) | 0.00540 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.2% | 0.5 | 0.00939 | 0.00241 | -0.00001 (0.00005) | 0.00239 |  |  |
| in_population/rq2/two_way | 95.0% | 0.5 | 0.00940 | 0.00240 | -0.00001 (0.00005) | 0.00239 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.2% | 0.2 | 0.01326 | 0.00339 | -0.00001 (0.00005) | 0.00239 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 95.7% | 0.5 | 0.00817 | 0.00209 | +0.00004 (0.00005) | 0.00205 |  |  |
| thousand/rq1/two_way:estimated | 95.8% | 0.4 | 0.00820 | 0.00209 | +0.00004 (0.00005) | 0.00205 | 0.0% |  |
| thousand/rq1/two_way:fallback | 95.9% | 0.4 | 0.00821 | 0.00210 | +0.00004 (0.00005) | 0.00205 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.01057 | 0.00270 | +0.00004 (0.00005) | 0.00205 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 94.2% | 0.5 | 0.00357 | 0.00091 | -0.00000 (0.00002) | 0.00094 |  |  |
| thousand/rq2/two_way | 93.7% | 0.5 | 0.00357 | 0.00091 | -0.00000 (0.00002) | 0.00094 | 0.0% |  |
| thousand/rq2/pigeonhole | 99.5% | 0.2 | 0.00505 | 0.00129 | -0.00000 (0.00002) | 0.00094 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 95.2% | 0.5 | 0.02105 | 0.00539 | -0.00002 (0.00012) | 0.00532 |  |  |
| in_population/rq1/two_way:chosen | 94.4% | 0.5 | 0.02160 | 0.00552 | +0.00010 (0.00012) | 0.00540 |  |  |
| thousand/rq1/two_way:chosen | 95.8% | 0.5 | 0.00819 | 0.00209 | +0.00004 (0.00005) | 0.00205 |  |  |

### stress/mix/rho0.0

2000 corpora; fallback shares in 6.7%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 94.8% | 0.5 | 0.02202 | 0.00571 | -0.00009 (0.00013) | 0.00571 |  |  |
| cohort/rq1/two_way:estimated | 95.1% | 0.5 | 0.02226 | 0.00580 | -0.00009 (0.00013) | 0.00571 | 0.0% |  |
| cohort/rq1/two_way:fallback | 97.1% | 0.4 | 0.02502 | 0.00652 | -0.00009 (0.00013) | 0.00571 | 0.0% |  |
| cohort/rq1/pigeonhole:estimated | 98.6% | 0.3 | 0.02992 | 0.20865 | -0.00009 (0.00013) | 0.00571 |  | 0.258% (max 37.62%) |
| cohort/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.03239 | 0.00874 | -0.00009 (0.00013) | 0.00571 |  | 0.059% (max 28.56%); 10 corpora over 2.5%, covered 100.0% |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00957 | 0.00245 | -0.00004 (0.00005) | 0.00243 |  |  |
| cohort/rq2/two_way | 93.7% | 0.5 | 0.00920 | 0.00237 | -0.00004 (0.00005) | 0.00243 | 0.0% |  |
| cohort/rq2/pigeonhole | 99.3% | 0.2 | 0.01359 | 0.00348 | -0.00004 (0.00005) | 0.00243 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02269 | 0.00584 | +0.00020 (0.00013) | 0.00587 |  |  |
| in_population/rq1/two_way:estimated | 94.6% | 0.5 | 0.02277 | 0.00585 | +0.00020 (0.00013) | 0.00587 | 0.0% |  |
| in_population/rq1/two_way:fallback | 95.7% | 0.5 | 0.02364 | 0.00609 | +0.00020 (0.00013) | 0.00587 | 0.0% |  |
| in_population/rq1/pigeonhole:estimated | 98.6% | 0.3 | 0.02889 | 0.00743 | +0.00020 (0.00013) | 0.00587 |  | 0.008% (max 5.90%) |
| in_population/rq1/pigeonhole:fallback | 98.9% | 0.2 | 0.03022 | 0.00775 | +0.00020 (0.00013) | 0.00587 |  | 0.001% (max 0.25%) |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00986 | 0.00253 | -0.00002 (0.00006) | 0.00251 |  |  |
| in_population/rq2/two_way | 94.7% | 0.5 | 0.00981 | 0.00251 | -0.00002 (0.00006) | 0.00251 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.6% | 0.1 | 0.01419 | 0.00363 | -0.00002 (0.00006) | 0.00251 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 94.6% | 0.5 | 0.00861 | 0.00221 | +0.00003 (0.00005) | 0.00218 |  |  |
| thousand/rq1/two_way:estimated | 94.9% | 0.5 | 0.00877 | 0.00225 | +0.00003 (0.00005) | 0.00218 | 0.0% |  |
| thousand/rq1/two_way:fallback | 98.2% | 0.3 | 0.01060 | 0.00274 | +0.00003 (0.00005) | 0.00218 | 0.0% |  |
| thousand/rq1/pigeonhole:estimated | 98.8% | 0.2 | 0.01107 | 0.00285 | +0.00003 (0.00005) | 0.00218 |  | 0.004% (max 4.95%) |
| thousand/rq1/pigeonhole:fallback | 99.6% | 0.1 | 0.01276 | 0.00328 | +0.00003 (0.00005) | 0.00218 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 94.7% | 0.5 | 0.00377 | 0.00097 | -0.00000 (0.00002) | 0.00097 |  |  |
| thousand/rq2/two_way | 94.3% | 0.5 | 0.00374 | 0.00096 | -0.00000 (0.00002) | 0.00097 | 0.0% |  |
| thousand/rq2/pigeonhole | 99.5% | 0.2 | 0.00544 | 0.00139 | -0.00000 (0.00002) | 0.00097 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 95.2% | 0.5 | 0.02238 | 0.00583 | -0.00009 (0.00013) | 0.00571 |  |  |
| in_population/rq1/two_way:chosen | 94.6% | 0.5 | 0.02280 | 0.00586 | +0.00020 (0.00013) | 0.00587 |  |  |
| thousand/rq1/two_way:chosen | 95.1% | 0.5 | 0.00885 | 0.00228 | +0.00003 (0.00005) | 0.00218 |  |  |

### stress/shift-proportional/rho0.0

2000 corpora; fallback shares in 6.7%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 94.8% | 0.5 | 0.02202 | 0.00571 | -0.00009 (0.00013) | 0.00571 |  |  |
| cohort/rq1/two_way:estimated | 95.2% | 0.5 | 0.02248 | 0.00586 | -0.00009 (0.00013) | 0.00571 | 0.0% |  |
| cohort/rq1/two_way:fallback | 97.7% | 0.3 | 0.02711 | 0.00708 | -0.00009 (0.00013) | 0.00571 | 0.0% |  |
| cohort/rq1/pigeonhole:estimated | 98.6% | 0.3 | 0.03018 | 0.21310 | -0.00009 (0.00013) | 0.00571 |  | 0.258% (max 37.62%) |
| cohort/rq1/pigeonhole:fallback | 99.4% | 0.2 | 0.03430 | 0.00930 | -0.00009 (0.00013) | 0.00571 |  | 0.059% (max 28.56%); 10 corpora over 2.5%, covered 100.0% |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00957 | 0.00245 | -0.00004 (0.00005) | 0.00243 |  |  |
| cohort/rq2/two_way | 93.7% | 0.5 | 0.00920 | 0.00237 | -0.00004 (0.00005) | 0.00243 | 0.0% |  |
| cohort/rq2/pigeonhole | 99.3% | 0.2 | 0.01359 | 0.00348 | -0.00004 (0.00005) | 0.00243 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02269 | 0.00584 | +0.00020 (0.00013) | 0.00587 |  |  |
| in_population/rq1/two_way:estimated | 94.6% | 0.5 | 0.02277 | 0.00585 | +0.00020 (0.00013) | 0.00587 | 0.0% |  |
| in_population/rq1/two_way:fallback | 95.7% | 0.5 | 0.02364 | 0.00609 | +0.00020 (0.00013) | 0.00587 | 0.0% |  |
| in_population/rq1/pigeonhole:estimated | 98.6% | 0.3 | 0.02889 | 0.00743 | +0.00020 (0.00013) | 0.00587 |  | 0.008% (max 5.90%) |
| in_population/rq1/pigeonhole:fallback | 98.9% | 0.2 | 0.03022 | 0.00775 | +0.00020 (0.00013) | 0.00587 |  | 0.001% (max 0.25%) |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00986 | 0.00253 | -0.00002 (0.00006) | 0.00251 |  |  |
| in_population/rq2/two_way | 94.7% | 0.5 | 0.00981 | 0.00251 | -0.00002 (0.00006) | 0.00251 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.6% | 0.1 | 0.01419 | 0.00363 | -0.00002 (0.00006) | 0.00251 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 94.6% | 0.5 | 0.00861 | 0.00221 | +0.00003 (0.00005) | 0.00218 |  |  |
| thousand/rq1/two_way:estimated | 94.9% | 0.5 | 0.00877 | 0.00225 | +0.00003 (0.00005) | 0.00218 | 0.0% |  |
| thousand/rq1/two_way:fallback | 98.2% | 0.3 | 0.01060 | 0.00274 | +0.00003 (0.00005) | 0.00218 | 0.0% |  |
| thousand/rq1/pigeonhole:estimated | 98.8% | 0.2 | 0.01107 | 0.00285 | +0.00003 (0.00005) | 0.00218 |  | 0.004% (max 4.95%) |
| thousand/rq1/pigeonhole:fallback | 99.6% | 0.1 | 0.01276 | 0.00328 | +0.00003 (0.00005) | 0.00218 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 94.7% | 0.5 | 0.00377 | 0.00097 | -0.00000 (0.00002) | 0.00097 |  |  |
| thousand/rq2/two_way | 94.3% | 0.5 | 0.00374 | 0.00096 | -0.00000 (0.00002) | 0.00097 | 0.0% |  |
| thousand/rq2/pigeonhole | 99.5% | 0.2 | 0.00544 | 0.00139 | -0.00000 (0.00002) | 0.00097 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 95.4% | 0.5 | 0.02269 | 0.00593 | -0.00009 (0.00013) | 0.00571 |  |  |
| in_population/rq1/two_way:chosen | 94.6% | 0.5 | 0.02280 | 0.00586 | +0.00020 (0.00013) | 0.00587 |  |  |
| thousand/rq1/two_way:chosen | 95.1% | 0.5 | 0.00885 | 0.00228 | +0.00003 (0.00005) | 0.00218 |  |  |

### stress/shift-by-kind/rho0.0

2000 corpora; fallback shares in 6.7%; distinct players: cohort 44, in_population 203, thousand 252.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 94.8% | 0.5 | 0.02201 | 0.00571 | -0.00010 (0.00013) | 0.00573 |  |  |
| cohort/rq1/two_way:estimated | 95.0% | 0.5 | 0.02250 | 0.00587 | -0.00010 (0.00013) | 0.00573 | 0.0% |  |
| cohort/rq1/two_way:fallback | 97.0% | 0.4 | 0.02500 | 0.00652 | -0.00010 (0.00013) | 0.00573 | 0.0% |  |
| cohort/rq1/pigeonhole:estimated | 98.5% | 0.3 | 0.03018 | 0.21890 | -0.00010 (0.00013) | 0.00573 |  | 0.258% (max 37.62%) |
| cohort/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.03238 | 0.00898 | -0.00010 (0.00013) | 0.00573 |  | 0.059% (max 28.56%); 10 corpora over 2.5%, covered 100.0% |
| cohort/rq2/game_bootstrap | 94.8% | 0.5 | 0.00957 | 0.00245 | -0.00004 (0.00005) | 0.00243 |  |  |
| cohort/rq2/two_way | 93.7% | 0.5 | 0.00920 | 0.00237 | -0.00004 (0.00005) | 0.00243 | 0.0% |  |
| cohort/rq2/pigeonhole | 99.3% | 0.2 | 0.01359 | 0.00348 | -0.00004 (0.00005) | 0.00243 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 94.3% | 0.5 | 0.02269 | 0.00584 | +0.00020 (0.00013) | 0.00587 |  |  |
| in_population/rq1/two_way:estimated | 94.6% | 0.5 | 0.02277 | 0.00585 | +0.00020 (0.00013) | 0.00587 | 0.0% |  |
| in_population/rq1/two_way:fallback | 95.7% | 0.5 | 0.02364 | 0.00609 | +0.00020 (0.00013) | 0.00587 | 0.0% |  |
| in_population/rq1/pigeonhole:estimated | 98.6% | 0.3 | 0.02889 | 0.00743 | +0.00020 (0.00013) | 0.00587 |  | 0.008% (max 5.90%) |
| in_population/rq1/pigeonhole:fallback | 98.9% | 0.2 | 0.03022 | 0.00775 | +0.00020 (0.00013) | 0.00587 |  | 0.001% (max 0.25%) |
| in_population/rq2/game_bootstrap | 95.0% | 0.5 | 0.00986 | 0.00253 | -0.00002 (0.00006) | 0.00251 |  |  |
| in_population/rq2/two_way | 94.7% | 0.5 | 0.00981 | 0.00251 | -0.00002 (0.00006) | 0.00251 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.6% | 0.1 | 0.01419 | 0.00363 | -0.00002 (0.00006) | 0.00251 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 94.6% | 0.5 | 0.00861 | 0.00221 | +0.00003 (0.00005) | 0.00218 |  |  |
| thousand/rq1/two_way:estimated | 94.9% | 0.5 | 0.00877 | 0.00225 | +0.00003 (0.00005) | 0.00218 | 0.0% |  |
| thousand/rq1/two_way:fallback | 98.2% | 0.3 | 0.01060 | 0.00274 | +0.00003 (0.00005) | 0.00218 | 0.0% |  |
| thousand/rq1/pigeonhole:estimated | 98.8% | 0.2 | 0.01107 | 0.00285 | +0.00003 (0.00005) | 0.00218 |  | 0.004% (max 4.95%) |
| thousand/rq1/pigeonhole:fallback | 99.6% | 0.1 | 0.01276 | 0.00328 | +0.00003 (0.00005) | 0.00218 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 94.7% | 0.5 | 0.00377 | 0.00097 | -0.00000 (0.00002) | 0.00097 |  |  |
| thousand/rq2/two_way | 94.3% | 0.5 | 0.00374 | 0.00096 | -0.00000 (0.00002) | 0.00097 | 0.0% |  |
| thousand/rq2/pigeonhole | 99.5% | 0.2 | 0.00544 | 0.00139 | -0.00000 (0.00002) | 0.00097 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 95.1% | 0.5 | 0.02259 | 0.00590 | -0.00010 (0.00013) | 0.00573 |  |  |
| in_population/rq1/two_way:chosen | 94.6% | 0.5 | 0.02280 | 0.00586 | +0.00020 (0.00013) | 0.00587 |  |  |
| thousand/rq1/two_way:chosen | 95.1% | 0.5 | 0.00885 | 0.00228 | +0.00003 (0.00005) | 0.00218 |  |  |

### fresh/rho0.2

2000 corpora; fallback shares in 7.2%; distinct players: cohort 900, in_population 858, thousand 6000.

| Cell | Coverage | MC SE | Mean width | RMS SE | Bias | RMSE | V < 0 | Cancelled |
|---|---|---|---|---|---|---|---|---|
| cohort/rq1/game_bootstrap | 95.1% | 0.5 | 0.02193 | 0.00562 | +0.00001 (0.00013) | 0.00559 |  |  |
| cohort/rq1/two_way:estimated | 95.5% | 0.5 | 0.02206 | 0.00564 | +0.00001 (0.00013) | 0.00559 | 0.0% |  |
| cohort/rq1/two_way:fallback | 95.5% | 0.5 | 0.02206 | 0.00564 | +0.00001 (0.00013) | 0.00559 | 0.0% |  |
| cohort/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.02928 | 0.00749 | +0.00001 (0.00013) | 0.00559 |  | 0.000% (max 0.00%) |
| cohort/rq2/game_bootstrap | 94.9% | 0.5 | 0.00975 | 0.00250 | -0.00004 (0.00006) | 0.00249 |  |  |
| cohort/rq2/two_way | 95.2% | 0.5 | 0.00981 | 0.00251 | -0.00004 (0.00006) | 0.00249 | 0.0% |  |
| cohort/rq2/pigeonhole | 99.6% | 0.1 | 0.01421 | 0.00363 | -0.00004 (0.00006) | 0.00249 |  | 0.000% (max 0.00%) |
| in_population/rq1/game_bootstrap | 95.2% | 0.5 | 0.02241 | 0.00574 | -0.00001 (0.00012) | 0.00555 |  |  |
| in_population/rq1/two_way:estimated | 95.2% | 0.5 | 0.02255 | 0.00576 | -0.00001 (0.00012) | 0.00555 | 0.0% |  |
| in_population/rq1/two_way:fallback | 95.2% | 0.5 | 0.02255 | 0.00576 | -0.00001 (0.00012) | 0.00555 | 0.0% |  |
| in_population/rq1/pigeonhole:fallback | 99.0% | 0.2 | 0.02995 | 0.00766 | -0.00001 (0.00012) | 0.00555 |  | 0.000% (max 0.00%) |
| in_population/rq2/game_bootstrap | 95.6% | 0.5 | 0.01000 | 0.00256 | +0.00007 (0.00005) | 0.00244 |  |  |
| in_population/rq2/two_way | 95.7% | 0.5 | 0.01006 | 0.00257 | +0.00007 (0.00005) | 0.00244 | 0.0% |  |
| in_population/rq2/pigeonhole | 99.7% | 0.1 | 0.01456 | 0.00372 | +0.00007 (0.00005) | 0.00244 |  | 0.000% (max 0.00%) |
| thousand/rq1/game_bootstrap | 94.6% | 0.5 | 0.00852 | 0.00218 | +0.00005 (0.00005) | 0.00218 |  |  |
| thousand/rq1/two_way:estimated | 94.8% | 0.5 | 0.00854 | 0.00218 | +0.00005 (0.00005) | 0.00218 | 0.0% |  |
| thousand/rq1/two_way:fallback | 94.8% | 0.5 | 0.00854 | 0.00218 | +0.00005 (0.00005) | 0.00218 | 0.0% |  |
| thousand/rq1/pigeonhole:fallback | 99.2% | 0.2 | 0.01136 | 0.00290 | +0.00005 (0.00005) | 0.00218 |  | 0.000% (max 0.00%) |
| thousand/rq2/game_bootstrap | 93.9% | 0.5 | 0.00380 | 0.00097 | +0.00000 (0.00002) | 0.00101 |  |  |
| thousand/rq2/two_way | 94.1% | 0.5 | 0.00381 | 0.00097 | +0.00000 (0.00002) | 0.00101 | 0.0% |  |
| thousand/rq2/pigeonhole | 99.5% | 0.2 | 0.00553 | 0.00141 | +0.00000 (0.00002) | 0.00101 |  | 0.000% (max 0.00%) |
| cohort/rq1/two_way:chosen | 95.5% | 0.5 | 0.02206 | 0.00564 | +0.00001 (0.00013) | 0.00559 |  |  |
| in_population/rq1/two_way:chosen | 95.2% | 0.5 | 0.02255 | 0.00576 | -0.00001 (0.00012) | 0.00555 |  |  |
| thousand/rq1/two_way:chosen | 94.8% | 0.5 | 0.00854 | 0.00218 | +0.00005 (0.00005) | 0.00218 |  |  |
