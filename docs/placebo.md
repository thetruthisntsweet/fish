# The placebo: what random play gives away

H1c says a B3 trained on random games "gains little over B2" (Research Questions §2). This page works out
what a perfect model would gain there, so that "little" can be given a number (MMA4).

In short:

- **Even random play gives cards away.** A perfect model of six B0s gains **0.027 bits per card** over B2
  (95% interval 0.025 to 0.028).
- **That is about twice RQ1's equivalence margin**, ±0.0140. So a sound placebo can fail to look like "no
  gain", and a gain above the margin does not by itself show skill or signalling.
- **It grows through the game**, from 0.007 early to 0.113 at the end (§3).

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
- **The figure is for random play.** People reach other positions, in longer games, so it cannot be
  subtracted from the gain on people's games (MMA4; Research Questions §2 already says so).

What counts as a pass is set next.

**Its limits.** The method needs the drawn deals to keep some weight. On these games they are worth about 40%
of their number on average, and under 100 deals at 5% of positions. After the hundred or more asks of a game between good players, nearly all the weight falls on one
deal, and the answer is noise. So this code does not answer the same question for people's games.

## 5. Checks

`test_randomplay.py`:

- at every ask of eight B0 games, some with an opponent out of cards, the chance used is one over the engine's own number of legal actions;
- a call by the player to move counts both ways, and other calls say nothing;
- 40,000 windows of real B0s come out as q and w say;
- the even draws give B2's exact chances, and the weighing agrees with one done by hand;
- the correction for a finite number of draws comes closer than the plain figure, and the gain on real cards
  averages to the expected one.
