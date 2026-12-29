# The placebo: what random play gives away

H1c says a B3 trained on random games "gains little over B2" (Research Questions §2). This page works out
what a perfect model would gain there, so that "little" can be given a number (MMA4, D164).

In short:

- **Even random play gives cards away.** A perfect model of six B0s gains **0.027 bits per card** over B2
  (95% interval 0.025 to 0.028).
- **That is about twice RQ1's equivalence margin**, ±0.0140. So a sound placebo can fail to look like "no
  gain", and a gain above the margin does not by itself show skill or signalling.
- **It grows through the game**, from 0.007 early to 0.106 at the end (§3).
- **H1c passes if the placebo gains no more than the perfect model** (§5).
- **On people's games the same effect could be nine times larger.** A perfect model gains **0.23 bits per card**
  on careful players whose asks are pure chance (§7). So RQ1's gain is shown beside a model that assumes
  only that, and is not called skill or signalling unless B3 beats it.

## 1. Why random play says anything

B0 picks evenly among its legal actions. If one hand allows 2 of them and another 8, an action both allow is
four times as likely from the first. Seen once, it makes the first hand 80% likely if the two were even
before. Nothing was meant by it, and nothing beyond legality was used.

B2 does not count this. It knows an asker holds a card of the set, but gives every deal that fits the same
weight, however many other asks that player could have made.

## 2. The perfect model

On a turn a B0 has T·m + K legal actions: m cards it may ask for, T opponents who have cards, and a call on
each of the K sets in play. An ask therefore has chance 1 / (T·m + K), and **m is the only part that depends
on the hand.**

| What is seen | Its chance under a deal, up to what all deals share |
|---|---|
| an ask | 1 / (T·m + K) |
| a call by the player to move | w/K + q / (T·m + K) |
| anyone else's call; a call in run-out | the same for every deal |
| an assignment, a choice, a declaration | the same for every deal |

- B0 declares in a window one time in 100, whatever its hand. So q = 0.99⁶ is the chance that nobody does,
  and w = (1 − q) / 6 the chance that a given seat's call comes out of the window.
- The player to move can call from the window or from the turn. The table is not shown which
  ([features.md](features.md) §4), so both are counted.

**The perfect belief weighs each deal that fits by the product of these chances**
(`fish_research.randomplay`). It is the best any model can do from what B3 is shown. The placebo's waits are
drawn without looking at the hand or the action, so they add nothing.

It is computed by drawing 4,000 deals evenly at each position and weighing them. A finite number of draws
makes a gain look too large. That bias goes as one over their number, so it is taken out by comparing the
whole with its halves.

## 3. What it gains

1,000 of the placebo's validation games, one seat at every sixth event: 8,198 positions, 212,563 cards
(`scripts/placebo.py`, [placebo.json](placebo.json)). In bits per card, over the cards RQ1 scores
([features.md](features.md) §6), with 95% intervals over games:

| | Gain over B2 |
|---|---|
| **averaged over the perfect belief** | **0.0266** (0.0251 to 0.0281) |
| on the cards really held | 0.0263 (0.0238 to 0.0289) |
| the first less the second | 0.0002 (−0.0018 to 0.0023) |

The two agree, which checks the model: if B0's chances were wrong, the belief would promise more than it
delivers on the real cards.

| Cards in play | Gain |
|---|---|
| 54 to 37 | 0.0069 (0.0059 to 0.0081) |
| 36 to 19 | 0.0445 (0.0418 to 0.0474) |
| 18 to 0 | 0.1063 (0.0973 to 0.1153) |

**Corrected on 24 December 2026.** These figures and §7's first left out the cards a player had placed and the
table had not. RQ1 scores those too, with nothing to gain on them. The gain here was 0.0269, and §7's was 0.247.
The test in §5 is unchanged: it always compared the two models on the same cards.

## 4. What follows

- **"Little" cannot mean "near zero".** A placebo B3 that learned its games perfectly would gain about 0.027.
- **Two failures look different.** A placebo that gains clearly *more* than this has seen something it should
  not have. One that gains less has not learned all there is, which is no sign of a leak.
- **The figure is for B0's games.** People reach other positions, in longer games, so it cannot be subtracted
  from the gain on theirs. §7 measures the same effect there directly.

## 5. The pass mark for H1c

Fixed before the placebo is trained. On the placebo's test games, at the positions §3 describes (1,000 games,
one seat at every sixth event), take the placebo B3's gain over B2 and the perfect model's on the same cards.
**The mark is the second of those two gains.** The 0.0266 of §3 comes from other games, and only says about how
large to expect it to be.

| Outcome | Reading |
|---|---|
| the placebo does not gain more than the perfect model (one-sided test at 5%, games resampled) | **H1c passes.** "Little" means no more than the rules and random choice explain |
| it gains more | **H1c fails.** Nothing can honestly beat the perfect model on average, so it is treated as a leak. The inputs are searched and nothing is reported until the cause is found. A sound model fails by chance at most about 1 time in 20 |

**The share it recovers** (the placebo's gain over the perfect model's) is reported whichever way it goes. It
says how much of a known, faint signal a B3 of this size and training can learn. If it is under a half, a null
result on RQ1 is read as "B3 may have missed it", not as "people give nothing away". The half is a judgement,
fixed now so that it cannot be chosen later.

## 6. Longer games

Weighing evenly drawn deals works on B0's short games. There the draws are worth about 40% of their number on
average, and under 100 deals at 5% of positions. After a hundred asks nearly all the weight falls on a few deals,
and the answer is noise.

`fish_research.walk` goes by stages instead. A crowd of 1,000 deals is drawn evenly. The chances of what was
seen are brought in a little at a time. At each stage likelier deals are copied, others dropped, and each walks
on by swapping cards between seats. Two crowds are run apart, and their difference shows the error. Where at
most 3,000 deals fit, all are weighed and the answer is exact. Walking without copying is not enough: at some
positions no swap connects the likely deals, and it was wrong by up to 0.79.

## 7. A reference for people's games

**The reference** assumes one thing: when a player asks, every ask the rules allow them is as likely. Calls say
nothing. It has nothing to fit.

80 games of each kind, all with full memory, one seat at every 25th event (`scripts/random_reference.py`,
[random-reference.json](random-reference.json)). Gains over B2 in bits per card, with 95% intervals over games:

| Players | On the cards really held | What the reference expects |
|---|---|---|
| **careful, asking at random** | **0.232** (0.208 to 0.256) | 0.229 (0.210 to 0.249) |
| B1 | −0.022 (−0.058 to 0.010) | 0.154 (0.143 to 0.167) |
| B2 | −0.103 (−0.130 to −0.076) | 0.159 (0.147 to 0.173) |

The first are B1s in every way but one: each ask is an even pick among the legal ones.

- **Asking at random gives away a great deal,** about 17 times the 0.0140 effect RQ1 is planned to detect. The
  gain is larger than in B0's games because these games are longer, and every ask adds a little.
- **So H1a can pass if people ask at random.** Its claim stays true: how people play does carry information that
  counting deals leaves out. But a pass alone does not show skill, habit or signalling.
- **The reference is wrong about players who choose.** On B1 it promises 0.154 and gives nothing. On B2 it does
  harm. So beating it is a real test, and losing to it is possible.

**What is reported.** H1a and its test do not change. Beside them, on the same cards of both test sets:

1. the reference's gain over B2;
2. **B3's gain over the reference**, with its interval.

| B3 beats | May be said |
|---|---|
| neither | B3 found nothing beyond counting deals |
| B2 only | how people play carries information, and random choice among legal asks could account for it |
| B2 and the reference | people's play carries information that neither counting deals nor random choice accounts for |

Even the last does not show intent. RQ2's H2a asks the sharper question: whether the hand helps to predict the
ask beyond which asks are legal.

**Its cost** is about 1 s a position on one core, so it is scored on a sample of positions fixed beforehand: one
seat at every 25th event ([analysis-config.md](analysis-config.md) §7).

## 8. Checks

`test_randomplay.py`:

- at every ask of eight B0 games, some with an opponent out of cards, the chance used is one over the engine's
  own number of legal actions;
- a call by the player to move counts both ways, and other calls say nothing;
- 40,000 windows of real B0s come out as q and w say;
- the even draws give B2's exact chances, and the weighing agrees with one done by hand;
- the correction for a finite number of draws comes closer than the plain figure, and the gain on real cards
  averages to the expected one.

`test_walk.py`:

- the chances agree with `randomplay` for B0s, and with a slow count by hand for asks alone;
- the crowds find the exact belief at positions with 200 to 8,000 fitting deals, and at four where walking
  alone was wrong by up to 0.65;
- with none of the chances brought in, an even crowd stays even;
- after many swaps every deal still fits, and every running total equals a fresh count;
- the random askers ask evenly and call right.

## 9. The reference from its definition, in ProbLog (LG23)

§7's reference turns one idea into a formula: an ask picked evenly among the legal ones is likelier from a hand with
few legal asks. ProbLog is a language where a program can hold chance. [languages/problog](../languages/problog/README.md)
tells it the story only: the cards are dealt evenly, and whoever has the turn picks evenly among its legal asks. It
works the chances out from what was seen. `scripts/random_asker.py` compares them with ours.

**The smallest case.** Four players hold two cards each, of two sets of four. Seat 0 asks for a card of one set and
misses. Are both its cards of that set? Counting deals says 1/5. If the ask was random it is 3/7: such a hand has 2 cards
to ask for and a mixed hand has 6, so the ask was three times as likely from it. This was worked out by hand first, and
ProbLog says the same.

**Miniatures** ([miniature.md](miniature.md)). All 4,146 chances at 461 positions are the same fractions:

| Miniature | Positions | Where asks say more than counting does |
| --- | --- | --- |
| B, every history of up to 4 asks | 288 | 0 |
| C, random play of 1 to 6 asks | 129 | 74 |
| D and E, the same | 44 | 0 |

Only C tests the idea. In the others everybody is dealt one card. A player can ask only in the set of that card, so
everybody can count its legal asks, and a random ask says nothing.

**Whole games of Fish,** against `fish_research.walk`, the code that scores the reference on people's games: 20 late
positions, 10 of careful bots that ask at random and 10 of B1s, after 120 to 295 events, with 2 to 6 deals that fit, and
all where the reference differs from counting. The largest difference is 2 × 10⁻¹⁵, which is rounding.

**The sampling.** With more than 3,000 fitting deals `walk` samples them. It was made to sample at 120 positions
where the exact answer is known:

| Deals that fit | Mean error of a chance, one crowd | Mean difference of the two crowds | Bits per card lost |
| --- | --- | --- | --- |
| 2 to 8 | 0.0004 to 0.0006 | 0.0006 to 0.0008 | 0.0005 to 0.0006 |
| 50 to 500 | 0.0017 to 0.0024 | 0.0024 to 0.0040 | 0.0004 to 0.0006 |
| 501 to 3,000 | 0.0020 to 0.0030 | 0.0027 to 0.0035 | 0.0005 to 0.0008 |

So the crowds' difference is a fair sign of the error, and the loss is small beside RQ1's margin of 0.0140. The bits
include the floor of 0.001 that is spread over the seats a card may be with. A single chance was off by up to 0.050.

**How ProbLog was used.** It writes out every way things can have gone, and a few lines of ours add them up as
fractions, which is right because no two of them can both have happened. Its own method for the whole sum was too slow
for C (over four minutes for one position). On two smaller cases it gives the same answers.

**Ten kinds of mistake were planted** on a copy, and eight were noticed:

| Plant | What happened |
| --- | --- |
| ProbLog: a player may ask for a card it holds | 293 of 306 positions differ |
| ProbLog: a hit does not move the card | it stops, since what was seen cannot have happened |
| ProbLog: the legal asks are counted before the last hit | 3 of 306 differ |
| ProbLog: an ask counts once for each reason it is legal | 10 of 306 differ, the case by hand among them. An early version had this |
| ProbLog: an opponent without cards can be asked | **not noticed**, and nothing is wrong: who has cards is public, so it is the same for every deal |
| our lines for the miniatures: one seat's asks left out | 7 of 306 differ |
| `walk` and our lines: the number of opponents left out | **not noticed**, for the same reason |
| `walk`: a hit does not add to the asker's cards of the set | off by up to 0.1 |
| `walk`: sets that were called can still be asked in | off by up to 0.002 |
| `walk`: one seat's asks left out | 3 to 10 of the 20 positions differ, for each seat |

**Limits.** ProbLog reaches only small positions. In whole games it is told where the hidden cards may have been dealt,
which is Layers 1 and 2's work. Beyond 3,000 deals there is no exact answer to hold the sampling to. And this checks
the sum: whether people ask at random is another question.
