# The placebo: what random play gives away

H1c says a B3 trained on random games "gains little over B2" (Research Questions §2). This page works out
what a perfect model would gain there, so that "little" can be given a number (MMA4, D164).

In short:

- **Even random play gives cards away.** A perfect model of six B0s gains **0.027 bits per card** over B2
  (95% interval 0.025 to 0.028).
- **That is about twice RQ1's equivalence margin**, ±0.0140. So a sound placebo can fail to look like "no
  gain", and a gain above the margin does not by itself show skill or signalling.
- **It grows through the game**, from 0.007 early to 0.113 at the end (§3).
- **H1c passes if the placebo gains no more than the perfect model** (§5).
- **On people's games the same effect could be ten times larger.** A perfect model gains **0.25 bits per card**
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

1,000 of the placebo's validation games, one seat at every sixth event: 8,139 positions, 210,082 cards
(`scripts/placebo.py`, [placebo.json](placebo.json)). In bits per card, with 95% intervals over games:

| | Gain over B2 |
|---|---|
| **averaged over the perfect belief** | **0.0269** (0.0254 to 0.0284) |
| on the cards really held | 0.0266 (0.0241 to 0.0292) |
| the first less the second | 0.0002 (−0.0019 to 0.0023) |

The two agree, which checks the model: if B0's chances were wrong, the belief would promise more than it
delivers on the real cards.

| Cards in play | Gain |
|---|---|
| 54 to 37 | 0.0069 (0.0059 to 0.0081) |
| 36 to 19 | 0.0453 (0.0425 to 0.0482) |
| 18 to 0 | 0.1134 (0.1035 to 0.1232) |

## 4. What follows

- **"Little" cannot mean "near zero".** A placebo B3 that learned its games perfectly would gain about 0.027.
- **Two failures look different.** A placebo that gains clearly *more* than this has seen something it should
  not have. One that gains less has not learned all there is, which is no sign of a leak.
- **The figure is for B0's games.** People reach other positions, in longer games, so it cannot be subtracted
  from the gain on theirs. §7 measures the same effect there directly.

## 5. The pass mark for H1c

Fixed before the placebo is trained. On the placebo's test games, at the positions §3 describes (1,000 games,
one seat at every sixth event), take the placebo B3's gain over B2 and the perfect model's on the same cards.

| Outcome | Reading |
|---|---|
| the placebo does not gain more than the perfect model (one-sided test at 5%, games resampled) | **H1c passes.** "Little" means no more than the rules and random choice explain |
| it gains more | **H1c fails.** Nothing can honestly beat the perfect model, so something hidden reached B3. The inputs are searched and nothing is reported until it is found |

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
| **careful, asking at random** | **0.247** (0.222 to 0.273) | 0.244 (0.224 to 0.265) |
| B1 | −0.022 (−0.058 to 0.010) | 0.155 (0.143 to 0.169) |
| B2 | −0.104 (−0.132 to −0.077) | 0.161 (0.148 to 0.174) |

The first are B1s in every way but one: each ask is an even pick among the legal ones.

- **Asking at random gives away a great deal,** about 18 times the 0.0140 effect RQ1 is planned to detect. The
  gain is larger than in B0's games because these games are longer, and every ask adds a little.
- **So H1a can pass if people ask at random.** Its claim stays true: how people play does carry information that
  counting deals leaves out. But a pass alone does not show skill, habit or signalling.
- **The reference is wrong about players who choose.** On B1 it promises 0.155 and gives nothing. On B2 it does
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
