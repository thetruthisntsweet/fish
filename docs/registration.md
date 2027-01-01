# The registration

The research and analysis plan is registered on OSF: **[osf.io/xldfr](https://osf.io/xldfr)**, deposited on
29 December 2026 and public (D181). Dr. Hany approved it that day.

## What it is, and what it is not

It fixes the research questions, hypotheses, primary measures, data splits, confirmatory tests and equivalence rule
before any test set is opened.

**It is not a preregistration.** Eligible games began on 13 December 2026, 16 days before the deposit. The paper says
"registered after collection began and before any test set was opened", and never "preregistered". The registration's
§1 says what had been accessed by then: counts, exports, copy checks and integrity replays. No model had been fitted to
a corpus game and no research measure computed on one. Its §7 lists 23 amendments made since 13 December, A1 to A23.

## What was deposited

| File | SHA-256 |
| --- | --- |
| `fish-registration.pdf`, the registration | `d7020c48fcda88362f4dcfbc8f5ea6c3bedaf71a38acf3825508fcb23f20c523` |
| `fish-registration-attachments.zip`, its sources | `0bef885d984e58a583ee9a559e979e96227f92e01af73351e4ca00a913312d07` |

The zip holds the protocol (Research Questions) as it stood on 29 December, two earlier versions of it (18 October, as
approved at M1, and 16 December), the ruleset, the research plan, the methodology audit, and documents from this
repository at commit `290dc4d`. Its `MANIFEST.md` lists every document with its hash.

Private details were left out of the public copies: the research plan's ethics appendix, the names of the invited
groups, the contact email address, and one private person's full name. Each place is marked.

To check a downloaded copy:

```bash
shasum -a 256 fish-registration.pdf fish-registration-attachments.zip
```

## Changes since the deposit

| Amendment | Date | What changed |
| --- | --- | --- |
| A24 (D182) | 29 December 2026 | A limitation in Research Questions §5.4 was wrong and is withdrawn: under informative participation the family-wise error is 0.038 and not about 0.20. No hypothesis, measure, test or margin changes |
| A25 (D183) | 30 December 2026 | A main test supports a confirmatory conclusion only for as much influence between players as it has been shown to stand, and with at least 29 people in the held-out group; otherwise its result is reported as not confirmed and enters Holm's correction as p = 1. The tests themselves do not change |
| A26 (D186) | 31 December 2026 | H1a, H2a and H2c take their standard error, degrees of freedom, p-values and intervals from a model that allows for players who affect each other's scores, shown to work for influence up to 0.5. The two-way test stands in when the model gives no variance. Hypotheses, measures, estimates, Holm's correction and the margin do not change. The tests have much less power |
| A27 (D187, D188) | 1 January 2027 | A25 asked for the largest upper end over five kinds of influence to be inside one range. That could not be met, because what two particular people share can hardly be measured. Now each kind has its own range: 0 to 0.5 for four, and 0 to 3 for lasting pairs, the largest size that one more simulated batch showed the test to stand |
| A28 (D189, D190) | 1 January 2027 | Replaces A25, A26 and A27. H1a, H2a and H2c are confirmed only if two standard errors that allow for players who affect each other both say so: A26's model, and leaving one person out. The influence is no longer measured, because that measurement failed its own test. At least 29 people with scores are needed, and an effective number of at least 13. An earlier rule against a further round was set aside for this, with the research advisor's approval. Hypotheses, measures, estimates, Holm's correction and the margin do not change. At the planned effects at least one of the three is confirmed in 17% of simulated studies |
| A29 (D191) | 1 January 2027 | One condition is added to A28's tests, because games of one evening may be alike and the tests do not allow for it. H1a, H2a and H2c can be confirmed only if the evening's share of a score's variance, estimated from the training games, is safely small for all three scores: the upper end of its 95% interval at most half of what the tests are shown to tolerate with the held-out group's real evenings. Otherwise all three are reported as not confirmed, and no equivalence is claimed in the cohort. The whole procedure is simulated before the freeze, and if that fails no formal confirmatory claim is made. It rests on an assumption that cannot be checked: that the share in the held-out group is at most twice that in the training group. The tests, hypotheses, measures, estimates, Holm's correction and the margin do not change |

A24 to A26 went on OSF as its first update and A27 and A28 as its second, both on 1 January 2027. A29 is to be its third. The next is A30.

## When the plan changes

The registration cannot be edited. A change to a registered analysis is recorded in the decision log, gets the next
amendment number, and is added on OSF as an update, before any test set it affects is opened. D143's freeze still
decides which changes are allowed. After the S11 analysis, a change is reported as a deviation.
