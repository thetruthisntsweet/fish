# Shared tables: when a player's habits show in other people's scores

The held-out group is about 30 people who keep meeting each other. Suppose one person's habits change what everyone at
their table gives away. Then two games that share that person are alike, in the scores of the others too. The main tests
([confirmatory.md](confirmatory.md)) group scores by the player who acted and by the game, so they cannot see it. An
external statistician pointed this out on 29 December 2026 (his scripts: [reviews](../reviews/2026-12-29-statistics/README.md)).

**So far:** the registered tests work when there is no such influence, and stop working soon after there is some. How
much there is when people play Fish is not known. Nothing here uses a human game.

The plan, the rule for choosing a repair and what each result would mean are in the planning document (SS1 Shared Tables
Plan). This page has its subtask 2: how badly the registered tests do.

## 1. What is simulated

SS1's corpora ([ss1.md](ss1.md)), with one thing added. A player's score carries their own habit, and also a
**coefficient** times what the others at the table add:

| Kind | What is added |
| --- | --- |
| table | the average habit of the other five |
| teammates | of the two teammates |
| opponents | of the three opponents |
| opposite | the teammates' average less the opponents' |
| pairs | the average of something that each two players share only with each other |

At coefficient 0.5, the others' average habit counts half as much as a player's own. The habits average 0 over people, so
**every true effect is exactly 0** and every claim a test makes is false. Teams are drawn at random: the simulator's
seats run from the most active player to the least, so teams by seat would put the busiest three together.

756 settings: 20, 29 and 45 players; participation shapes 0.5, 1.0 and 1.5; player shares (ρ) 0.02, 0.05, 0.1 and 0.2;
each kind at 0.1, 0.25, 0.5 and 1, and none. 150 games and 2,000 simulated groups each.

## 2. What the registered tests do

The worst over the twelve combinations of shape and ρ, for influence from the whole table:

| Players | | None | 0.1 | 0.25 | 0.5 | 1 |
| --- | --- | --- | --- | --- | --- | --- |
| 20 | false positives, worst test | 0.059 | 0.076 | 0.106 | 0.172 | 0.306 |
| | any false claim, after Holm | 0.054 | 0.065 | 0.106 | 0.171 | 0.323 |
| | 95% intervals that cover | 0.944 | 0.926 | 0.893 | 0.828 | 0.684 |
| 29 | false positives, worst test | 0.061 | 0.073 | 0.105 | 0.167 | 0.305 |
| | any false claim, after Holm | 0.052 | 0.067 | 0.104 | 0.171 | 0.324 |
| | 95% intervals that cover | 0.941 | 0.927 | 0.895 | 0.834 | 0.686 |
| 45 | false positives, worst test | 0.065 | 0.080 | 0.115 | 0.177 | 0.310 |
| | any false claim, after Holm | 0.055 | 0.061 | 0.097 | 0.166 | 0.320 |
| | 95% intervals that cover | 0.935 | 0.920 | 0.885 | 0.823 | 0.690 |

By test, the middle of the 24 designs with 29 or 45 players:

| | None | 0.1 | 0.25 | 0.5 | 1 |
| --- | --- | --- | --- | --- | --- |
| H1a | 0.050 | 0.059 | 0.074 | 0.098 | 0.153 |
| H2a | 0.058 | 0.068 | 0.085 | 0.120 | 0.184 |
| H2c (two-sided) | 0.050 | 0.065 | 0.097 | 0.156 | 0.280 |

- **It starts early.** At 0.1 some designs already cover less than 93% of the time, and at 0.25 all 24 do.
- **Who does the influencing makes no difference.** Teammates only and opponents only give the whole table's figures, to
  within 0.006.
- **Two kinds do next to nothing:** opposite signs, and pairs. (Pairs reach 0.071 with 20 players at 1.)
- **More people do not help.** 20, 29 and 45 players do about equally badly.
- **It is the standard error.** At 0.5 the estimates spread 1.3 to 1.5 times as far as the tests think they do (the
  middle design of each test). The fallback for a negative variance was never used.

## 3. Why

Add up a table's scores when every player acts equally much. Each person's habit is in the sum once for themself, and then
in the scores of those they influence, for the coefficient in all. So a person moves the total by 1 + c times their habit,
and the true variance from habits grows by (1 + c)². That is so whether the influence falls on two teammates, three
opponents or all five. With opposite signs it cancels to nothing.

The tests keep the products of two scores by the same person or from the same game. They miss a person's own score in
one game times someone else's, moved by them, in another. More games do not cure that, and neither do more people. A test
in the suite shows both facts exactly, in fractions, on three games among seven people.

## 4. Two reservations

- **2,000 groups are enough to see this and not to pass a test.** An error of 0.05 is measured to about ±0.01. With no
  influence the worst figures here, 0.059 to 0.065, are within what noise and 36 designs give, and the settings share their
  random draws, so they err together. H2a's middle figure of 0.058 is one to watch in the larger batches.
- **What was expected and what came.** Written down before: the registered way fails from about 0.25 at 29 players. It
  falls short of the plan's coverage of 0.93 at 0.1.

## 5. The reviewer's simulation and this one

His script draws its own rosters and scores and passes them to this repository's estimator. The same design through this
repository's own model code, 3,000 groups each:

| Coefficient | False positives, his | here | Coverage, his | here |
| --- | --- | --- | --- | --- |
| 0 | 0.055 | 0.052 | 0.946 | 0.945 |
| 0.5 | 0.116 | 0.116 | 0.858 | 0.850 |
| 1 | 0.169 | 0.167 | 0.761 | 0.750 |

His is one set of rosters used throughout with even play, and this draws them anew.

## 6. What it means for the study

Nothing changes in how the tests are computed. What changes is **when they may support a conclusion** (D183): only for as
much influence as they have been shown to stand, measured on the training games before any test set is opened, and with at
least 29 people. Otherwise the estimates are reported as not confirmed. Other ways of getting the standard error
come next.

## 7. Three other ways, and how one is chosen

`confirmatory/shared.py` has three other ways of getting the standard error. The estimate stays the same. All three need
to know who sat in each game.

| Way | What it does |
| --- | --- |
| members | groups all of a game's scores under each of its six players, whoever acted |
| leave-out | drops each player's games in turn and sees how far the estimate moves |
| model | estimates how much of the scores' variation comes from the player acting, from the others, from the game and from noise, and adds up what those imply |

**The order is fixed** (plan, section 5, as amended on 30 December 2026), and the script enforces it:

1. **limit**: 4,000 groups in each of 504 settings (24 designs with 29 or 45 players, 21 cases of influence), the
   registered way only. The largest error rate a sound test would show by chance comes from these, by D148's method. It is
   committed before any other way is run.
2. **try**: 1,000 groups, every way, to find faults. It decides nothing.
3. **selection**: 8,000 fresh groups, every way. The rule picks one way or keeps the registered one.
4. **validation**: 8,000 fresh groups for the way picked and the registered one. There is no further round.

`ss1x/ways.py` has the rule as code, written before any other way was run on a simulated group whose errors were counted.

**The limit is 0.0588** ([shared-tables-limit.json](shared-tables-limit.json), 30 December 2026): 470 false positives in
8,000 groups. It covers 2,520 checks, five in each of the 504 settings. A sound test would keep to it in all of them at
once with a chance of 95%. The SS1 extension's 0.05725 covered fewer. It is committed before any other way is run in a
batch.

**The trial led to two faults (D184).** The members way fell back on the registered result in up to every group of a
setting. It was scaled by a single factor meant to make it right for independent scores. With about 30 people whose
clusters overlap this much, that factor is negative, and it turned every variance round. Each cluster now has its own
factor, as in the registered test. And if one person sat in every game, the leave-out way divided by a rounding error
in place of 0. Now the registered result stands in. The trial's figures before the repairs (1,000 groups, which decide
nothing; the members way is left out, as its figures were mostly the registered test's or wrong):

| Way | Worst error at 0 | 0.1 | 0.25 | 0.5 | 1 | Power at 0, set to 5% | All three at once | Most stand-ins |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| registered | 0.063 | 0.070 | 0.103 | 0.167 | 0.312 | 0.763 | 0.465 | 0 |
| leave-out | 0.032 | 0.034 | 0.041 | 0.040 | 0.039 | 0.614 | 0.059 | 0.106 |
| model | 0.034 | 0.039 | 0.039 | 0.044 | 0.062 | 0.624 | 0.063 | 0.393 |

A stand-in is a group in which a way's variance came out at or below 0 and the registered result was used. It counts in
that way's errors like any other group. "All three at once" is the chance of confirming H1a, H2a and H2c together.

**Two shortcuts, both exact.** The same group is used for all 21 cases, since influence is only added to the scores. And
adding the same effect to every score moves the estimate and leaves the standard error alone. So power needs no groups of
its own. Nor does false equivalence: a true effect at the margin's edge can be called negligible no more often than H1a's
test errs in the tail on that side. Both tails are judged, in every setting. That is stricter than simulating a margin.

### What came out

31 December 2026: [selection](shared-tables-selection.json), then [validation](shared-tables-validation.json), on separate
seeds. Worst error over the 24 designs, five kinds and five checks. The limit is 0.0588.

| Way | Batch | 0 | 0.1 | 0.25 | 0.5 | 1 | Passes up to | Power, set to 5% | All three at once |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| registered | selection | 0.055 | 0.074 | 0.112 | 0.181 | 0.329 | 0 | 0.742 | 0.458 |
| members | selection | 0.084 | 0.095 | 0.111 | 0.134 | 0.166 | never | 0.614 | 0.154 |
| leave-out | selection | 0.031 | 0.033 | 0.033 | 0.034 | 0.039 | 1 | 0.588 | 0.066 |
| model | selection | 0.038 | 0.040 | 0.039 | 0.049 | 0.074 | 0.5 | 0.601 | 0.064 |
| registered | validation | 0.057 | 0.072 | 0.108 | 0.174 | 0.333 | 0 | 0.734 | 0.460 |
| model | validation | 0.038 | 0.039 | 0.041 | 0.052 | 0.074 | 0.5 | 0.588 | 0.065 |

- **The rule's answer is the model**, with a proven range of 0 to 0.5. It was picked over leave-out by 1.3 points of power.
  Within one point they would have been tied, and leave-out would have been picked for its lower error.
- **The registered way's proven range is 0.** It is sound if nobody influences anyone, and not at 0.1.
- **The price is power.** With effects of the size the study was planned for and no influence, the chance of confirming at
  least one of the three falls from 83% to 38%, and each of them from 60% to 68% down to 19% to 21%
  (`validation --each`, all 8,000 groups of each design).
- **Why:** the model's standard errors are about as large as the registered ones, but it has only about 3 degrees of
  freedom against about 22. How much people influence each other is hard to tell from about 30 of them.
- **In up to 43% of a setting's groups the model had no usable variance** and the registered result stood in. Its error
  rates include those groups.

Dr. Hany agreed to the change on 31 December 2026 (D186, registration amendment A26). The main tests now use the model's
standard error ([confirmatory.md](confirmatory.md) §10).

### One more batch, for lasting pairs

1 January 2027 (D187). A main test may confirm something only if the training games show that influence is inside the
range where the test works. The rule took the largest upper end over the five kinds, and needed it at 0.5 or less. That
cannot be met. Two people seldom sit together, so what a pair shares can hardly be measured. In 36 simulated groups
without any influence, pairs of 0.5 were never ruled out, and the upper end was mostly between 1 and 3.

Pairs also do next to no harm: at 1 the registered test's worst error in section 3's grid was 0.065, as without
influence. So each kind now has a range of its own, and one batch sets that of pairs. **Fixed before it is run:** the
model with its stand-in, the same 24 designs, 8,000 fresh groups in each, no influence and pairs at 1, 1.5, 2 and 3, the
same checks and the same limit. The range is the largest size up to which the model passes. If it does not pass at 1, the
range stays 0.5. There is no further round.

**What came out** ([shared-tables-pairs.json](shared-tables-pairs.json), D188). Worst error:

| Way | None | Pairs at 1 | 1.5 | 2 | 3 | Passes up to |
| --- | --- | --- | --- | --- | --- | --- |
| registered | 0.058 | 0.060 | 0.065 | 0.070 | 0.084 | 0 |
| model | 0.038 | 0.036 | 0.035 | 0.033 | 0.030 | 3 |

**The range for pairs is 0 to 3**, the largest size tried. The model's error falls as pairs grow. The registered test does
err more from 1.5 on, so pairs are harmless to it only when they are small. At 0 the other figures agree with the earlier
batches.

### Measuring the influence

`confirmatory/influence.py` measures it on the training games. A score is taken to be a player's own habit, plus the
coefficient times the others' habits, plus the game, plus noise. Each kind is fitted alone by restricted likelihood, and
the upper end is that of the 95% profile-likelihood interval. If people's habits are too alike to tell, there is no upper
end, and the test is outside its range.

**It is tried on SS1's simulator before it is fixed** (`scripts/influence_measured.py`, subtask 6b), which does not follow
that model exactly. 225 people outside the held-out group, as on 1 January 2027; 350 or 650 training games; two
participation shapes; habits that make up 2%, 5%, 10% or 20% of a score's variation. 200 groups in each of the 16
settings, 40 for pairs.

**Fixed before it is run:** with a true coefficient at the end of its range, the upper end should fall below it in 2.5% of
groups. The 95% interval is kept if that is at most 3.5% for each kind and measure, pooled over the settings. If not, the
level becomes the first of 97.5%, 99% and 99.5% for which it is. If none does, the measurement is not used. How often the
step is passed is reported and decides nothing.

**It failed** ([influence-measured.json](influence-measured.json), 1 January 2027), so it is not used. For lasting pairs on
RQ1's score the upper end fell below the truth in 45% of groups, and in 26% with the 99.5% interval. The other 14
combinations were between 0.4% and 3.0%. The cause was not found. And the step would seldom be passed: without influence,
with 650 games and the milder uneven play, in 2.5%, 23% and 85% of groups for RQ1 and 7.5%, 53% and 100% for RQ2, as
habits make up 5%, 10% and 20% of a score. At 2% never.

### Confirming only if both repairs agree

**An exception** (D189). D187 had said that there would be no further round. A test that holds whatever the influence needs
no measurement of it, so one more is tried: a hypothesis is confirmed only if the model and leaving one person out both
reject (`confirmatory/agreed.py`). An external statistician reviewed the idea and it was changed to meet his points. The
whole specification was approved by Dr. Hany before the batch was built.

- **The test.** Each tail is combined by itself, as the larger of the two p-values. Intervals reach as far as the wider of
  the two on each side. If one repair has no variance the other is used alone, and if neither has, p = 1. The registered
  test never stands in.
- **Who has to be there.** At least 29 people with scores, and an effective number of at least 13: the sum of the games
  each played, squared, over the sum of the squares.
- **The batch** (`scripts/shared_tables_agreed.py`). The 24 designs, 8,000 fresh groups in each, 38 cases: no influence;
  the whole table, teammates, opponents and opposite signs at 0.1, 0.25, 0.5, 1, 2, 4 and 10; pairs at 1, 3 and 10; others'
  habits only, for each of the four kinds; and pairs at 3 with the table at 1 or teammates at 2.
- **It passes** if in every one of them each test's false positives, H1a's error in its lower tail and the chance of any
  false claim are at most 0.0588, and 95% intervals cover in at least 93% of groups. Any false claim is checked when all
  three hypotheses are null and when only some are.
- **If it fails,** no main test confirms anything, and no other is tried.

**What it cannot show.** That the test is right for every influence: only for the kinds tried. That nothing moves the whole
held-out group at once, which would escape both repairs. That the two do not go wrong together elsewhere, since both take
their degrees of freedom from one model.

**It passed** ([shared-tables-agreed.json](shared-tables-agreed.json), 1 January 2027), so it is the main test (D190).
Over the 38 cases and 24 designs the worst error was 0.0465 against 0.0588, and the lowest coverage 95.9% against 93%.

| Case | Worst error | Lowest coverage |
| --- | --- | --- |
| no influence | 0.030 | 97.2% |
| whole table at 0.1, 0.5, 2, 10 | 0.031, 0.036, 0.041, 0.047 | 95.9% |
| pairs at 1, 3, 10 | 0.027, 0.018, 0.009 | 97.7% |
| the whole table's habits only | 0.046 | 95.9% |
| pairs at 3 with the table at 1 | 0.031 | 97.2% |
| pairs at 3 with teammates at 2 | 0.038 | 96.6% |
| *an effect shared by an evening (not judged)* | *0.088* | *91.2%* |

- **It confirms little.** At the effects the study was planned for and with no influence, at least one of the three is
  confirmed in 17.3% of groups, all three in 2.9%, and each in 7% to 10%. To be found 80% of the time an effect has to be
  14 to 26 registered standard errors, averaged over the designs, where the plan had 2.5 to 2.8.
- **An evening that moves all its games is a real weakness.** The stress setting has ten games an evening, and an effect as
  large as the one that each game has of its own. People do play on fixed evenings. The specification says that this is
  reported and not judged, and it is a limitation of the main tests.
- **In up to 5% of a design's groups without influence neither standard error could be had,** and nothing was confirmed.

**The judging of the earlier batches** took one tail of a p-value to be one minus the other. That is right for a single
test, as they were, and wrong for two combined. Here each tail is worked out by itself.

### Do evenings matter?

The stress setting above is the reason for one more condition (D191), approved by Dr. Hany on 1 January 2027, before any
of it was counted, measured or simulated. The code for measuring the evening's share is `confirmatory/evenings.py`. The
simulated evenings are `ss1x/nights.py`, and finding the tolerated size is `ss1x/tolerated.py`, and the two
batches are `ss1x/evening_interval.py` and `ss1x/whole.py`. The condition is `Evenings` in `confirmatory/evenings.py`, and
`procedure.analyse` cannot be called without saying what it is given for it.

**An evening** is the day on which a game started, Eastern time, and a day runs from 6 am to 6 am. Games outside the
scheduled nights count by the same rule. The released corpus does not say which games share an evening. A private file
does (`fish_server.evenings`, D192), so this check cannot be run again from the released corpus.

**The scale** is the evening's share of the variance of one score, for a score of average denominator: the evening's part
divided by the sum of the player's habit, the evening, the game and the noise. One piece of code estimates it, by
restricted likelihood, in the real games and in the simulator. It is worked out for three scores: RQ1's information gain,
RQ2's choice gain and H2c's difference.

**The simulated evenings.** Each group plays on evenings with a given number of games on each. A person comes to half of
them on average, and a table is filled from those who came, in proportion to how much they play. Coming can go with
playing much. Partners can tend to come together. An evening moves every score of its games by one effect times the
score's size, as a game's own effect does, and that includes the part of a game's gain that no player carries. D189's
stress setting left that part out and had no attendance. An effect can also be one of the positions, which moves people's
leakage and B2's alike: it counts for H2a and cancels in H2c. That is how an effect can be tolerable for some scores and
too large for others. That half come is a judgement, written down before any evening was counted.

**The fit.** Denominators are in units of their average size, and the noise of a score goes with its denominator. With h, e
and g the variances of habits, evenings and games against a noise of 1, the share is e / (h + e + g + 1). At each share the
best h and g are found. The upper end of the interval is the largest share whose best fit is within half of chi-squared's
95% point of the best of all. If nothing can be ruled out, as with one evening only, it is 1.

**The tolerated size**

1. After the last game night, the held-out group's evenings and the games on each are counted, and no score is looked at.
2. D190's test is simulated with them, at evening effects of 0, 0.1, 0.25, 0.5 and 1 times the variance of each game's own
   effect: with no influence, with the whole table's at 1, with pairs at 3, and with pairs at 3 and teammates at 2. People
   attend some evenings and not others, and the same pairs tend to attend together.
3. The marks are D189's: errors at most 0.0588, coverage at least 93%.
4. The tolerated size is the largest for which it and every smaller size tried pass. Three sizes evenly spaced between the
   last pass and the first failure are then tried, once, by the same rule.

   This is done in D189's 24 designs, with 8,000 groups in each.

**As a share.** A size s is the share s·o / (1 + s·o) of a score's variance. The odds o are what the measurement finds at
size 1 in simulated groups with 250 evenings. They depend a little on how strong habits are, which is not known, so the
tolerated share is the smallest over the designs' habits and shapes. A true share below it then means a size below the
tolerated one, whatever the habits.

**The order of the steps.** The evenings are counted on the server from 17 February, when no more games can leave the corpus
(`fish_server.evenings --counts`: numbers of games, without seeds or dates). Then come the tolerated size and the two
batches, and only then the frozen export and the private file. The counts are made again with the frozen export and have
to be the same.

**The condition.** For each of the three scores, the upper end of the 95% interval of the evening's share, from the training
games, is at most half the tolerated share. If any score does not meet it, or cannot be worked out, p = 1 for H1a, H2a and
H2c, no equivalence is claimed, and each result is reported as not confirmed with its estimate and interval.

**Two batches, each once, on fresh seeds, before the corpus is frozen (by 28 February 2027)**

| Batch | What it checks | Mark |
| --- | --- | --- |
| The interval | how often its upper end falls below the true share, with even and uneven evenings and attendance, effects at 0, close to 0 and larger, and the real number of evenings | at most 3.5% for each score, pooled over the settings; the worst setting is reported. If not, the level becomes the first of 97.5%, 99% and 99.5% that meets it. If none does, the condition counts as not met |
| The whole procedure | false claims at the end, from the training games to Holm's correction: effects from 0 to above the tolerated size, the held-out group's share equal to the training group's and twice it, effects tolerable for some scores only, and the shared Sundays with one effect for both groups and with two | at most 0.0588 in every setting, for each hypothesis, for any of the three, and for false equivalence |

**The first batch** has 48 settings: the designs' habits and shapes (12), the evenings as they were or the same games spread
evenly, and coming that goes with playing much or does not. Each has effects of 0, 0.05, 0.25 and 1, and 200 groups of 225
people. Settings without an effect are left out of the pooled rate. No upper end is below a share of 0, so they could only
make the interval look better than it is.

**The second batch** has the eight corners of D189's designs (29 or 45 people, the flattest or steepest participation, the
weakest or strongest habits) and 8,000 simulated studies in each. The evening's share in the held-out group is 0, 0.5, 1,
1.5, 2 or 3 times the tolerated share for all scores, or 1 for some and 3 for others: the gain too large, both of RQ2's
scores, or leakage alone. In the training group it is the same or half. That is 33 cases, and six more are reported, with a
held-out share three and four times the training group's. A study is measured only if something would be wrongly claimed in
it, which changes no error rate. The first 100 in each design are measured in every case, for the power.

If the first batch changes the level, the procedure is fixed with the new one before the second is run. If the second
fails, no formal confirmatory claim is made for any of the three, and no other test, margin or mark is tried. The evening's share in people's training games is estimated after the
freeze, and before any test set is opened.

**The assumption.** The training group is other people. The rule holds only if the evening's share in the held-out group is
at most twice that in the training group, which is why half is asked for. Two is a judgement. Ten of each group's 14
scheduled nights are the same Sundays, which speaks for it. It cannot be checked without the held-out scores.

**How the errors add up.** If the effect is tolerable for every score, D190's test holds the chance of falsely confirming
any of the three to 0.0588. If it is too large for any score, every confirmation needs that score to meet the condition
wrongly, which should happen at most 2.5% of the time. So the ceiling is the larger of the two and not their sum. This needs
the interval to be right, the assumption above, and D190's test to hold when the effect differs in size between the scores.
The second batch tests it. The 3.5% and the 0.0588 are marks for accepting a simulation, not proven bounds.

**Equivalence has its own limit,** beside Holm's correction (D137, D143). If RQ1's true gain is at the margin's edge and
H2a's or H2c's effect is zero, a false equivalence and a false confirmation are both possible, and the chance of at least
one can be as high as the sum.

**Reported and not judged:** that combined chance; factors of three and four in place of two; how often the condition is met;
and the power with it and without it.

**A first look** at whether the condition can be met at all, in made-up training games over 14 evenings and with no
evening effect: the upper end was at most 2% of a score's variance in 58% to 95% of groups with 350 training games, and in
92% to 100% with 650. Those figures are for one score; all three have to meet the condition. So it can be met if the tests
tolerate a share of about 4% or more, and whether they do is not known.

## 8. Running it

```bash
uv run python scripts/shared_tables.py --out ~/FishSS1x --time      # section 2: how long it will take
caffeinate -dims uv run python scripts/shared_tables.py --out ~/FishSS1x
uv run python scripts/shared_tables_ways.py limit --out ~/FishSS1x --time      # section 7, one batch at a time
caffeinate -dims uv run python scripts/shared_tables_ways.py limit --out ~/FishSS1x
```

Section 7's parts each carry a fingerprint of the code that made them (`codeprint.py`: the code of `ss1x/ways.py` and all
it imports from this project, without comments, and the versions of Python, numpy and scipy). The script does not add up
parts from different code. `--check` makes the first group of each unmatched part again and takes the part over only if
every figure is the same.

```bash
caffeinate -dims uv run python scripts/influence_measured.py --out ~/FishSS1x      # measuring the influence
caffeinate -dims uv run python scripts/shared_tables_agreed.py --out ~/FishSS1x    # if both repairs agree
caffeinate -dims uv run python scripts/evenings_tolerated.py --counts docs/evening-counts.json --out ~/FishSS1x
caffeinate -dims uv run python scripts/evenings_interval.py --counts docs/evening-counts.json --out ~/FishSS1x
caffeinate -dims uv run python scripts/evenings_whole.py --counts docs/evening-counts.json --out ~/FishSS1x
```

Section 2 takes about two hours on an M5. [shared-tables.json](shared-tables.json) has every setting's figures, rounded
to four places. `tests/test_ss1x_tables.py` in fish-research has the checks: what the others add against its words; true
effects of 0; the exact variances; and, planted in a copy, a player who counts as influencing themself, teams swapped,
teams by seat, a null moved off 0, the leakage left out, an average over the wrong number and pairs counted once. Each was
caught. `tests/test_shared_ways.py` checks the three ways against whole matrices written from the model's words, the
model's variance for being exactly right on average, leaving out against exact fractions, influence added afterwards
against influence simulated, and the choosing rule by hand.
