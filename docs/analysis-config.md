# The analysis configuration

Everything about B3 and its scoring that could be tuned to flatter a result, fixed before any test set
is opened (MMA13, D162, D173). Rows marked **open** depend on B3 and are filled in by T5.5 from training and
validation games only. The page is signed off before T6.4, when no row is open (§8).

The confirmatory tests, the margin formula and the splits are registered elsewhere (Research Questions
§5 and §6; D141 to D151, D160) and do not change here.

## 1. Games

| Use | Games |
|---|---|
| pretraining; choosing its settings | `mixed-train`; `mixed-validation` ([synthetic.md](synthetic.md)) |
| fine-tuning | the primary-set games of the training split |
| choosing between configurations, early stopping | the primary-set games of the validation split |
| the placebo | `placebo-train`, `placebo-validation`, scored once on `placebo-test` |
| results | the primary-set games of the cohort test set, which decides, and of the in-population test set |

- **Fine-tuning uses the kind of game that is scored:** finished, all people, solo, no notes. The other
  training games would add positions unlike those scored, and bots' actions.
- **The final models come from the frozen export** (D144). Work before it may shorten the list of
  configurations tried. The choice among them is made again on the frozen export.
- **Training and validation games are not pooled** for a last fit: nothing would be left to stop it on.

## 2. Models

| Item | Value |
|---|---|
| inputs | `fish_research.features` ([features.md](features.md)) and nothing else |
| B3 and B3-no-time | the same pretrained weights, then fine-tuned apart, with and without waits |
| hand-blind head | a separate model, pretrained and fine-tuned on the same games |
| placebo B3 | B3's configuration, trained on the placebo's games, with drawn waits |
| architecture and size | **open** |
| exact chances (Layer 2) as an input | **open**: decided by cost and validation loss, the same for every model |
| weight of each helper loss | **open** |
| share of waits hidden in training (D161) | **open**: the same share is hidden in B3 and the hand-blind head |

## 3. Choosing a configuration

- **One list for all.** The configurations are written down before the first is fine-tuned. B3,
  B3-no-time and the hand-blind head each try every one, in the same order. Its length is **open**: as
  many as fit the time T5.5 measures, and at least 8.
- **Each model takes its own best**, by validation loss. For B3 and B3-no-time that is bits per card of
  belief plus bits per ask of the policy head; for the hand-blind head, bits per ask. The placebo takes
  B3's.
- **For the choice gain, the policy head is chosen as the hand-blind head is** (D173): by bits per ask alone,
  among the same runs, for the configuration and the check kept. This model is used for H2a, its checks, its
  MDE and the figures beside it, and for nothing else.
- **Stopping rule, the same for all:** stop when that loss has not improved for a set number of checks
  (**open**), and keep the best check. A B3 run goes on until both its losses have stopped, and keeps the best
  check of each.
- **Every configuration tried is reported**, with its validation loss.

## 4. Seeds

- **Five training runs of each final model**, seeds 1 to 5, from pretraining on. A seed sets the starting
  weights and the order of the games. Configurations are chosen with seed 0.
- **A model's probability is the mean of its five runs' probabilities.** That one model gives every result.
- **Each run's own result is reported beside it**, so readers can see how much depends on training. The
  tests and intervals treat the trained models as given: they cover new games and players, not new
  training runs.
- **No run is dropped** for its result. A run that fails for a technical reason is repeated with the same
  seed and recorded.

## 5. Scoring

- **When.** RQ1 scores beliefs just after every numbered event, as Research Questions §1 says. **The deal
  is not scored.** Every model gives each other seat 1 in 5 there, so scoring it only shrinks the gain
  per card. The bot results in [l1.md](l1.md) and [b2.md](b2.md) and the pre-launch figures in
  [mde.md](mde.md) included the deal and stay as recorded; the figures T6.4 adds do not include it.
- **What.** `features.scored_cards`, the same cards for every model.
- **Floors.** B3's beliefs, in every version, are mixed with 0.001 spread evenly over the seats Layer 1
  allows, so no true holder can score infinitely badly. The two heads of H2a are mixed with 0.001 spread
  evenly over the legal asks (D160). Both are applied in scoring only, not in training, after the five
  runs are averaged. B2 is exact and has no floor. The leakage score has none either (D165).
- **Leakage.** How many alternative hands to average over is set by the rule in [leakage.md](leakage.md) §10,
  from training-split games: one number for people's leakage and one for B2's (D165).
- **Every belief table is checked** before it is scored ([coherence.md](coherence.md) §1). Plain B3 is
  primary; B3 scaled to the hand sizes is reported beside it, with the bits it spares (D163).
- **Whole sets** are scored at each call, as [wholeset.md](wholeset.md) §5 says (D163).
- **Asks for H2a.** Every ask in the set, those with one legal choice included. The two heads'
  probabilities are over asks only. B3's own choice gain is reported beside it (D173).
- **Missing answers.** A model that gives no number, or one that is not a probability, stops the analysis
  until the fault is found. No card or ask is dropped (D143).
- **Scoring runs on the CPU**, from saved weights (D17).

## 6. Numbers that need B3 on the training split

The cohort's margin, the recomputed minimum detectable effects and H2a's checks all use training-split
games (D147, D160). B3 will have been fitted to those games, and a model's gain on its own training games
is not its gain on new ones.

**So they are computed by cross-fitting.** The training split's games are cut into five parts by the order
of their deal seeds. Each part is scored by models fine-tuned on the other four, with the final
configuration and seed 1. The five parts together give one gain for every game. The number of alternative
hands for leakage comes from the same models (D165). The models that give the
results are still fitted to the whole training split.

## 7. Secondary results

**The secondary family**, Holm-corrected on its own at 0.05, in the held-out cohort, one-sided in the
direction each names:

| Hypothesis | Quantity |
|---|---|
| H1b | B3's gain with 18 or fewer cards in play, less its gain with 37 or more |
| H1d | B3-no-time's loss less B3's, bits per card |
| H2b | leakage of asks, less that of calls and after-call choices |
| H2d | as [timing.md](timing.md) §8 |
| H2e | as MMA5 will specify |

- The variance is the cohort's two-way one (D151). H1b and H2b are differences of two ratios, so theirs
  comes from each observation's effect on the difference. T6.4 tests this on synthetic data first.
- **H1c is a check, not a member.** Its pass mark is [placebo.md](placebo.md) §5 (D164).
- **Beside H1a**, on the same cards: the random-asking reference's gain over B2, and B3's gain over the
  reference ([placebo.md](placebo.md) §7, D164). One seat at every 25th event: for a game whose deal seed
  is d, the events numbered d mod 25, d mod 25 + 25 and so on, and at the event numbered n the seat
  (d + n) mod 6.
- **Beside H1a and H2a**, in both test sets: the same gain with each person counting about the same. Each of a
  person's games in the set weighs 1 over their number of games there. RQ1's gain is credited to people by
  the shares of [ss1.md](ss1.md) §1, the choice gain to the asker. Intervals, no p-value (D167;
  [selection.md](selection.md) §5).
- **Beside H1b**, on the same cards: the random-asking reference's rise and B3's rise less it. Early cards come
  from the positions above. Late ones come from every event with 18 or fewer cards in play, at the seat
  (d + n) mod 6. H1b's figure is also given over only the games that reach 18 or fewer cards before
  their last event, with how many games and cards that is (D167; [selection.md](selection.md) §6). At each
  stage, B2's loss per card and B3's gain as a share of it are shown too (D168; [budget.md](budget.md) §4).
- **Everything else has intervals and no p-value:** Brier score, calibration, whole-set probability, call
  accuracy, how far beliefs fit together, results by stage
  (54 to 37, 36 to 19 and 18 to 0 cards in play), the shuffled control, the current-wait gain and each run's own result.
- **People beside bots** (T6.7): [platforms.md](platforms.md) §6 says which calls are compared and what is
  shown with them (D166).
- **An interval that includes 0 is reported as inconclusive**, never as no effect. Only RQ1's
  equivalence rule can say an effect is small.

**Sensitivity runs**, reported whatever they show, with the same trained models: group-joined games added;
games with a "yes" on notes added; games with unanswered or declined notes left out; games with a
handover (RQ1 only). One refits: the ten players with the most training games are left out of training.

## 8. Signing off

1. T5.5 fills every open row here, from training and validation games, and says where each came from.
2. The cross-fitted numbers of §6 are computed and recorded, and H2a's checks pass or their failure is
   recorded. So is the evening's share of each main test's score in the training games, whether or not D191's
   condition is met ([confirmatory.md](confirmatory.md) §10).
3. A decision entry signs the page off, naming its commit, the frozen export's SHA-256 and the weights'
   hashes.
4. Only then is the S11 script added, the one place allowed to unlock the test sets. It runs once. Any
   change after that is a deviation and is reported.
