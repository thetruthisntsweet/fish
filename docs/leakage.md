# What the leakage score measures

RQ2's leakage (Research Questions §3.1) says how much a player's actions reveal about their own
hand. This page proves what the score is, when it can be negative, and what a wrong policy model
can do to it (MMA2, the conceptual part; D140). What it showed led to H2a's change in D160 (§8).

In short:

- **The score is a belief update.** It is how much better an observer who knows the player's
  policy places the true hand than one who knows only that the action was legal. Both start from
  the rules-only distribution of hands (§2).
- **It is not mutual information.** It equals the mutual information, plus a term for how far the
  rules-only distribution is from the truth, less what legality reveals (§3).
- **It can be negative** once earlier actions have carried information, even with a perfect
  policy model (§4).
- **A wrong policy model cannot push it above a fixed ceiling.** Below that, it can push the score
  either way, and can make play that reveals nothing look like leakage (§5).
- **A player who asks at random scores well above zero**, 0.18 to 0.26 bits an ask at decisions
  from bot games (§6), so "above zero" alone is not evidence of anything human.

## 1. Setting

At one decision, fix the public information s: everything all six players could see before the
action. All of what follows is given s, which is left out.

| Symbol | Meaning |
|---|---|
| H, h | the acting player's hand |
| A, a | the action taken |
| q(h) | the rules-only distribution: h's share of the deals consistent with s (Layer 2, [b2.md](b2.md)) |
| p(h) | the true distribution of the hand given s, over games as people play them |
| π(a given h) | the player's true policy; π̂ is a model of it |
| L_a | the hands with which a is legal |

A hand's own cards and s decide whether an action is legal, so L_a is a set of hands. A true
policy gives illegal actions probability 0. Write

- q̄(a) = Σ_h q(h) π(a given h), the chance of a if hands followed q;
- q(L_a) = the share of rules-only hands with which a is legal;
- m(a) = q̄(a) / q(L_a), the average of π(a given h′) over rules-only hands h′ in L_a.

The registered score of an action a taken with hand h, in bits, is

```
score(h, a) = log2 [ π(a given h) / m(a) ]
```

with π̂ in place of π throughout when it is estimated. The average of m(a) is over all hands in L_a
here; sampling a finite number of them is a separate matter (MMA2's numerical part). "Mean" is
over the hand and action as they really occur: h from p, then a from π.

## 2. The score is a belief update

An observer who starts from q, knows the policy and sees a believes

```
q(h given a) = q(h) π(a given h) / q̄(a)
```

by Bayes' rule. An observer who starts from q and is told only that a was legal believes
q(h) / q(L_a) on L_a. Divide the first by the second:

```
q(h given a) / [ q(h) / q(L_a) ] = π(a given h) q(L_a) / q̄(a) = π(a given h) / m(a)
```

**Result 1.** `score(h, a) = log2 q(h given a) − log2 q(h given L_a)`, for every h, every a and
every p. The same holds with π̂ in place of π, for the observer who believes π̂.

So a mean score is a reduction in log loss about the whole hand, from the second observer to the
first. It has the same form as RQ1's gain, but it is about a whole hand rather than single cards,
and about one action.

## 3. How it relates to mutual information

Let P(a) = Σ_h p(h) π(a given h) be how often a really occurs. Split the ratio in the score:

```
π / m = [ π / P(a) ] × [ P(a) / q̄(a) ] × q(L_a)
```

and take means of the logarithms.

**Result 2.** With the true policy,

```
mean score = I(H; A) + KL(P ‖ q̄) − mean of log2 1/q(L_A)
```

- I(H; A) is the mutual information between hand and action, given s.
- KL(P ‖ q̄) ≥ 0 is how far the actions that occur are from those expected if hands followed q. It
  is 0 when p = q.
- log2 1/q(L_a) ≥ 0 is what learning "a was legal" reveals to someone starting from q.

If p = q, the middle term goes and the score is the mutual information less what legality reveals,
as D140 says. Legality can be all of it. Two equally likely hands, each with one legal action and
those different: the mutual information is 1 bit and the score is 0. That is intended, since the
rules forced both actions.

## 4. When it can be negative

Let p(h given a) be the true posterior. Putting it above and below in Result 1 and taking means
gives

**Result 3.** With the true policy,

```
mean score = mean KL( p(H given A) ‖ q(H given L_A) ) − mean KL( p(H given A) ‖ q(H given A) )
```

The first term is how far what is really known after the action is from rules and legality alone.
Call it the **ceiling**. The second is how wrong the policy-knowing observer still is, because it
started from q.

- **If p = q**, the second term is 0, so the mean score is the ceiling and **cannot be negative**.
- **If p ≠ q**, it can be. p = q holds before anyone's action has carried information. After that,
  earlier actions have told people things that q leaves out.

*Example.* Hand 1 allows actions a and b and picks each half the time. Hand 2 allows only a. The
rules-only distribution is even.

| Hand, action | π | m | Score |
|---|---|---|---|
| 1, a | 1/2 | 3/4 | −0.585 |
| 1, b | 1/2 | 1/2 | 0 |
| 2, a | 1 | 3/4 | 0.415 |

The mean is 0.061 bits if the two hands are equally likely, −0.222 if earlier play has made hand 1
nine times in ten, and 0.344 if it has made hand 2 nine times in ten. The policy is the same and
known exactly each time.

So a negative mean is not an error by itself, and a mean over a whole game mixes the three terms
of Result 2.

**It does not add up over a game.** Each action is scored from q, which contains the rules'
consequences of earlier actions but not what they suggested. If two actions suggest the same
thing, both are credited with it. The sum over a game is not the information the game revealed;
IT3 is about that.

## 5. When the policy model is wrong

Result 1 holds for π̂, and Result 3's steps go through unchanged:

**Result 4.** With any policy model that gives the action taken a positive probability,

```
mean estimated score = ceiling − mean KL( p(H given A) ‖ q̂(H given A) )
```

where q̂(h given a) is proportional to q(h) π̂(a given h) on L_a, and the ceiling is the same as in
Result 3, whatever the model.

1. **No model can score above the ceiling**, on average over new games. On the games it was fitted
   to, it can. So leakage is reported only on held-out games.
2. **If p = q, a wrong model can only lower the score**, because the ceiling is the true score.
3. **If p ≠ q, it can go either way.** The model errs upwards when its mistakes happen to make up
   for q's.

*Example of 3.* Every hand allows a and b, and the player always tosses a fair coin, so nothing is
revealed and the true score is 0. A model believes hand 1 tosses fairly and hand 2 plays a nine
times in ten. If earlier play has made hand 1 nine times in ten, the model's mean score is +0.052
bits.

**What a positive held-out mean shows.** The ceiling is then positive: after the action, more is
known about the hand than the rules and legality give. By itself it does not show that this action
revealed it, since the ceiling also counts what earlier actions revealed. That reading needs the
policy model to be right, which is why §3.1 reports the score as model-based, with the policy
head's calibration and the hand-count model beside it.

**For H2c.** B2's policy is known exactly and people's is estimated, so only the human side carries
this error. Where p is close to q the error can only understate human leakage. Elsewhere its sign
is not known. D143 already takes MMA2's check on B2 as an indication of this bias, not a measure.

## 6. A random player leaks

Take a player who picks uniformly among N(h) legal actions. Then π(a given h) = 1/N(h), and hands
with fewer legal actions make each of theirs likelier. B0 asks this way.

**Result 5.** At the first ask of a game, a uniformly random asker's mean score is
log2 E[N] − E[log2 N], which is **0.029 bits**.

*Proof.* The first asker is drawn without regard to the hands, so p = q. All three opponents hold
nine cards. A hand that touches k sets can ask for the 6k − 9 cards of those sets it does not
hold, from any of three opponents: N = 3(6k − 9). By the symmetry of the cards every ask is legal
equally often, so among the hands with which a given ask is legal, those touching k sets have
weight q(k) N(k) / E[N]. So m(a) = Σ_k [q(k) N(k) / E[N]] × [1 / N(k)] = 1 / E[N], and the score is
log2 (E[N] / N(h)). Its mean over h is log2 E[N] − E[log2 N], positive by Jensen's inequality.
Nine cards from 54 touch 3, 4, 5, 6, 7, 8 or 9 sets with probabilities 0.001, 0.026, 0.196, 0.426,
0.293, 0.057 and 0.002 (2 sets, fewer than once in 10,000 hands), which gives 0.029. ∎

**Later asks score far more.** `scripts/random_leakage.py` takes the asks of 100 bot games of each
kind, every tenth one, and works out what an asker choosing at random with the same hand would
score there, on average over the asks they might make. Alternative hands are drawn from the public
view as §3.1 says. Beside it is an asker who prefers the sets they hold most of
(`hand_count_asks`). Bits per ask, with 95% intervals over games
([random-leakage.json](random-leakage.json)):

| Decisions from | Asks | At random | Prefers fuller sets | At random, by cards in play: 54–37 | 36–19 | 18–0 |
|---|---|---|---|---|---|---|
| six B0s | 408 | 0.178 (0.136 to 0.222) | 0.318 (0.269 to 0.369) | 0.155 | 0.227 | 0.127 |
| six B1s, full memory | 1,347 | 0.245 (0.216 to 0.276) | 0.312 (0.283 to 0.341) | 0.185 | 0.340 | 0.324 |
| six B2s, full memory | 1,068 | 0.260 (0.221 to 0.301) | 0.335 (0.299 to 0.374) | 0.171 | 0.367 | 0.409 |
| drawn tables ([synthetic.md](synthetic.md) §2) | 1,252 | 0.256 (0.221 to 0.289) | 0.298 (0.266 to 0.329) | 0.202 | 0.335 | 0.346 |

- **Random asking scores 56% to 86% of what a real preference for fuller sets does.** Most of the
  score here is not about how the asker chooses.
- **Why it is so much more than at the first ask.** A random asker scores above zero when their
  hand offers fewer legal asks than the rules-only hands do. These askers' hands do, on average:
  the rules-only distribution does not know that play gathers sets together. That is p ≠ q (§4):
  most of the score is what earlier play has done to the hand, not what this ask reveals.

**What it means for H2a.** H2a asks only whether human leakage is above zero. Its pre-launch MDE is
0.0062 bits ([mde.md](mde.md) §3), and a random asker scores 29 to 42 times that at these decisions.
If people's decisions are like the bots', **play that is random would pass H2a**. H2a's test is
right about what it tests, but passing it would not show that people reveal their hands through
how they choose. H2c does not have this problem, since it compares people with another policy at
the same decisions.

These are asks only, at bots' decisions. Calls and after-call choices are not scored, and no
human game was read.

## 7. What these results allow

| Claim | Allowed? |
|---|---|
| "Leakage is the mutual information between action and hand" | No (Result 2) |
| "Leakage is what an action tells an observer who starts from the rules and knows how people play, beyond its being legal" | Yes, with the policy model named (Results 1 and 4) |
| "Leakage above zero means people reveal their hands by choice" | No: random asking scores above zero too (§6) |
| "Negative leakage is an error" | No (Result 3) |
| "Leakage above a random asker's means the same" | No: a public habit can move it either way (§8) |
| "Total leakage over a game is what the game revealed" | No (§4) |
| "The true leakage is at least the estimate" | Only where the rules-only distribution is the true one (Result 4) |

The proofs assume that s holds everything public, that the policy depends only on the hand and s,
and that means are over held-out games. People also act on private things, such as what they have
forgotten. That is part of π: the policy is the average over them.

## 8. The choice gain: a question random play cannot pass

*This is the evidence for H2a as D160 changed it. The registered wording is in Research Questions
§3.1 and §5.4, and the rule is in [decisions.md](decisions.md), D160.*

**Comparing with a random asker is not enough.** The natural repair is to ask whether people's
leakage is above a random asker's at the same decisions. But a player can favour some asks for
reasons that have nothing to do with their hand. Someone who chases the set asked for last, 50 times
as likely as another, uses their hand only for what is legal. At the decisions of §6 they score
0.083 bits more than random asking where B0s play (95% interval 0.045 to 0.123), and 0.027 less
where B1s do (0.004 to 0.051 less). So a difference from random asking can be a public habit.

**The question to ask instead.** Does the hand help to predict which ask is made, beyond saying
which asks are legal? A player is **hand-blind** if their hand does only that. The simplest such
player has a weight w(a) for each ask, the same for every hand, and

```
π(a given h) = w(a) / W(h) on h's legal asks,   W(h) = the sum of w over them
```

Others choose a set first, by weights over the sets they may ask for, then a card of it. The
weights may depend on anything public. Random play is hand-blind. Let π̂ be a policy model that sees
the hand and π̂₀ a hand-blind one, both giving illegal asks probability 0.

```
choice gain = mean of log2 [ π̂(a given h) / π̂₀(a given h) ],  in bits per ask
```

**Result 6.** For any history (any p), and whatever q is:

1. If the player plays π̂₀, the choice gain is at most 0, whatever π̂ is.
2. If the player plays π̂, the choice gain is at least 0, and is 0 only if every hand that occurs
   plays as π̂₀.

*Proof.* For one hand h, the mean of log2 (π̂ / π̂₀) over the asks it makes is
KL(π(h) ‖ π̂₀(h)) − KL(π(h) ‖ π̂(h)). In case 1 the first divergence is 0, and in case 2 the second
is. Divergences are at least 0, and 0 only when the two are equal. Average over h with weights
p(h). ∎

The rules-only distribution plays no part, so nothing here depends on how far it is from the truth.
A positive gain with the right π̂ says the player is not that π̂₀. It rules out every hand-blind
player only if π̂₀ is the best hand-blind predictor of the asks.

**What it does at real decisions.** `scripts/choice_gain.py` takes 20,377 asks of 160 six-B1 games
and, at each, samples a choice from eight known ways of asking. Two small models are fitted on 90
games and compared on 70 others ([choice-gain.json](choice-gain.json)). Both are nested logits, which
can choose among all cards at once, a set first, or anything between. Both see the same public
features; one sees the hand's too.

| Asker | Uses the hand beyond legality | Choice gain, bits per ask | 95% interval |
|---|---|---|---|
| random | no | −0.0002 | −0.0007 to 0.0003 |
| a random set, then a random card | no | −0.0005 | −0.0013 to 0.0003 |
| the last set asked for, 5 times as likely | no | −0.0003 | −0.0006 to 0.0001 |
| the last set asked for, 50 times as likely | no | −0.0007 | −0.0012 to −0.0003 |
| sets asked for more often | no | −0.0002 | −0.0004 to 0.0001 |
| two favourite sets, 5 times as likely | no | −0.0003 | −0.0008 to 0.0001 |
| the sets they hold most of | yes | 0.079 | 0.068 to 0.090 |
| the ask likeliest to succeed (B1) | yes | 0.403 | 0.375 to 0.433 |

**What it needs.** An independent review of the first version found the first two:

- **The hand-blind model must be able to choose a set first.** With models in which every card
  competes with every other, a random set and then a random card shows a gain of 0.025 bits (0.019
  to 0.032), though it uses the hand only for legality.
- **The legal asks may only be the list of what can be chosen.** They are the missing cards of every
  set the hand touches, so as an input they give most of the hand away. Averaging a feature over the
  askable cards of a set is enough to leak it; `test_choice.py` swaps the hand and checks that
  nothing the hand-blind model sees changes.
- **It must see every public habit the other model can.** With the last ask's set and card hidden from
  both, the askers who chase the last set show gains of 0.007 and 0.043 bits. With every feature
  about earlier asks hidden they show 0.010 and 0.133, and the one who prefers sets asked for more
  often 0.012. The hand stands in for what the hand-blind model misses. Differences between players,
  and habits it represents less well than the other model does, can do the same.
- **Asks only.** When a player calls, every assignment is legal whatever their hand, so a random player
  who places only their own cards correctly would show a large gain.

**Whole asks, and who is asked first.** The table above is about the card alone. An outside review of
the models found that this hides a fault. Somebody can pick an opponent and then a card, with
favourite sets that depend on the opponent. Their hand decides only what is legal. But the chance of
each of their asks depends on what else was legal against that opponent, and a model that can choose
a set first, or all asks at once, cannot follow that. `scripts/ask_gain.py` tries 36 players of whole
asks, opponent and card, at the decisions of six-B1 games: 28 who are hand-blind and 8 who are not.
Models are fitted on 200 games (25,659 asks) and compared on 150 others ([ask-gain.json](ask-gain.json)).
*Narrow* is the model above. *Wide* mixes two trees, one that picks the opponent first and one that
picks the set first, each of which can merge its levels. Choice gain in bits per ask, with 95%
intervals over games:

| Asker | Uses the hand beyond legality | Narrow | Wide |
|---|---|---|---|
| opponent first, favourite sets 3 times as likely | no | **0.020** (0.017 to 0.023) | −0.0002 (−0.0006 to 0.0001) |
| opponent, set, card, 3 times | no | **0.022** (0.019 to 0.026) | −0.0002 (−0.0006 to 0.0002) |
| opponent first, 10 times | no | **0.085** (0.079 to 0.093) | −0.0001 (−0.0003 to 0.0000) |
| opponent, set, card, 10 times | no | **0.078** (0.071 to 0.085) | 0.0009 (0.0000 to 0.0019) |
| opponent first or set first, 10 times | no | **0.027** (0.024 to 0.031) | 0.0019 (0.0007 to 0.0031) |
| opponent first or all at once, 10 times | no | **0.026** (0.023 to 0.029) | −0.0001 (−0.0005 to 0.0004) |
| the other 22 hand-blind players, worst | no | 0.0027 (0.0011 to 0.0043) | 0.0026 (0.0011 to 0.0042) |
| the ask likeliest to succeed (B1) | yes | 0.487 (0.466 to 0.508) | 0.405 (0.388 to 0.422) |
| the sets they hold most of | yes | 0.021 (0.017 to 0.024) | 0.020 (0.016 to 0.024) |
| the likeliest ask one time in 10, else even | yes | 0.0032 (0.0018 to 0.0046) | 0.0068 (0.0051 to 0.0085) |
| the fullest sets half the time, else even | yes | 0.0022 (0.0005 to 0.0040) | 0.0018 (0.0000 to 0.0036) |
| the fullest sets one time in 4, else even | yes | −0.0004 (−0.0012 to 0.0003) | −0.0001 (−0.0011 to 0.0009) |

- **Six hand-blind players fail D160's limit of 0.01 with the narrow model, and none with the wide
  one.** The same six fail with 90 games to fit on. The highest upper end of a one-sided 95% interval
  is 0.004 with the wide model.
- **That holds for any model that sees the hand.** Since the players are known, the gain of a perfect
  one can be worked out. Against the wide hand-blind model it is at most 0.0045 for any of the 28, and
  0.147 against the narrow one.
- **Use of the hand still shows,** if it is plain. Who plays the likeliest ask loses a sixth of the
  gain, because more of it can be foreseen in public. Who favours full sets loses almost none.
- **Slight use of the hand is hard to see with either.** Nobody who uses it only half the time or less
  reaches 0.01.

**What it does not show.** A gain is not evidence that anyone meant to reveal anything, nor of how
much was revealed. No gain is not evidence of a hand-blind player.

## 9. Checks

`test_leakage.py` states each result as a property of `fish_research.leakage.Decision`, a decision
with its hands, actions and probabilities as exact fractions, and tests it on random ones: any
legal sets, any history and any policy model. Each side of each result is computed from its own
definition. Result 6 is tested the same way. The examples above are tests too. At real positions, `ask_leakage` equals §3.1's
definition written out over every remaining deal with the rules engine's legal asks, agrees with
Result 5 at the first ask, and with few draws is right on average once corrected. `test_choice.py`
checks that the choice gain is near 0 for the hand-blind askers and not for the others, that the
hand-blind model sees the same whatever the hand, that hiding a habit or leaving out the choice of a
set makes a gain, and that the fit has the right slope and recovers known weights.

## 10. How many alternative hands

The score divides by an average over alternative hands. With n of them drawn at random, the score comes
out too high by about r / (2n ln 2) bits, where r is the variance of their probabilities over their
squared mean. Research Questions §3.1 takes that off, and asks for an n that makes it less than a tenth of
RQ2's minimum detectable effect to begin with: 0.00062 bits, on average over actions.

`scripts/leakage_draws.py` checks both. It takes 138 asks from 25 games of six full-memory B1s, and at each
one an ask sampled from four ways of asking. "As B1" and "as B2" choose evenly among the likeliest cards,
so most hands would never make a given ask: they are the sharpest players here. It draws 2,000
alternative hands for each (1,000 as B2), takes those as the truth, and draws samples of n from them
([leakage-draws.json](leakage-draws.json)).

| Way of asking | r: median | r: mean | r: largest | Hands needed | Error there, before correction | After |
|---|---|---|---|---|---|---|
| At random | 0.04 | 0.05 | 0.7 | 58 | 0.0006 | 0.0000 |
| Prefers fuller sets | 0.14 | 0.19 | 0.5 | 225 | 0.0006 | 0.0000 |
| As B1 | 0.13 | 17.8 | 1,999 | 20,693 | 0.0007 | 0.0000 |
| As B2 | 0.11 | 5.3 | 499 | 6,176 | 0.0007 | 0.0000 |

- **The registered rule works.** At the number it asks for, the error is a tenth of the effect before
  correction, and under 0.0001 bits after it, for all four.
- **With too few hands, the correction hurts sharp players' scores.** At 300 hands the error as B1 is
  −0.016 bits before correction and −0.030 after, five times the effect RQ2 looks for. At 30 it is −0.042
  and −0.103. The formula is for samples that show the action's usual share, and a rare ask is
  sometimes not in the sample at all. So n has to come from the rule, not from the correction.
- **A few asks decide n.** The largest r here is an ask that one hand in 2,000 would make. The median ask
  needs about 150 hands. So the two sharp figures are rough: another 25 games could give half or double.
  What B3's policy needs is measured on B3. It learns from people, and its softmax spreads some chance
  over every ask, so it should need fewer than these.
- **Setting n for each ask would save most of the work.** If each ask's r were known, giving more hands
  to the asks that need them would do the same with 1,923 a decision on average as B1 and 1,075 as B2.
  In practice r is guessed from a first small sample, which must then be thrown away.

**Asks the model thinks almost impossible.**

- **B3's policy** is a softmax, so no legal action has probability zero except by rounding. T6.5 has to
  average in 64-bit from the policy's logarithms (log-sum-exp), so that nothing rounds to zero.
- **B2's policy** has zeros. For 1 of the 138 asks, none of the 1,000 hands drawn would make it. D143 already covers
  this: B2's term keeps the true hand among the draws, so its average is never zero.
- **Keeping the true hand costs something.** It lowers the score, by 0.0013 bits as B2 at the number above.
  That is a fifth of RQ2's effect, and it halves when n doubles. In H2c it would make B2 look a little less
  revealing than it is.

**The rule (D165).** It says how T6.5 chooses the numbers, with no test game read:

1. **Where.** Training-split games only, scored by the cross-fitted policies
   ([analysis-config.md](analysis-config.md) §6), at every action the leakage score covers.
2. **How many for people's leakage.** Draw 2,000 alternative hands for each action and take r. The number is
   the fewest that make r / (2n ln 2) less than 0.00062, with r at the upper end of the 95% interval of its
   mean over games, since a few actions decide it. If that is more than were drawn, draw that many
   and work it out again, until it is not.
3. **How many for B2's.** The same, from B2's policy at the same decisions, and at least the mean of p/m − 1 over
   0.00062 ln 2, where p is B2's chance of the action with the true hand and m its average over the others. That is
   what keeping the true hand costs. Here it is about 2.1 times the first number.
4. **One number each**, for every action in both test sets, recorded with D165's rule before the test sets
   are opened. It is not changed afterwards.
5. **Reported with the results:** both numbers, the mean first-order bias and the noise from the draws. If
   the bias in a test set turns out above 0.00062 bits, that is said beside the result.
6. **No floor.** The 0.001 of D162 is for beliefs and for H2a's two heads. The leakage score uses the policy's
   own probabilities, the mean of the five runs, from logarithms in 64-bit.
7. **The seed is fixed** for each decision, so a second run gives the same score.

If one number for all takes too long, the numbers may be set for each action from a separate first
sample, but only if that is recorded before the test sets are opened.

**Noise from the draws does not matter.** Over the 12,000 or so asks of 150 games it averages out to
about 0.0004 bits at the number the rule gives.

**Time.** B2's policy takes about 4 ms for each alternative hand here. At 13,000 hands (2.1 times 6,176) for each of
12,000 asks, that is about 17 hours on ten cores for one candidate action a decision.

These are asks only, by bots, and no human game was read. T5.5 makes the same check on calls and after-call
choices, with B3's policy.

**Checks** (`test_alternatives.py`): the alternatives and how often each comes up equal a list of every
deal that fits the public view, kept if the hand could make the ask; the correction takes off the exact
bias of a case that can be summed by hand; the standard error matches the spread of repeated samples;
and the best asks of a hand are B2's own exactly, and include the one B1 made.
