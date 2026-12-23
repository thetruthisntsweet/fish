# What the leakage score measures

RQ2's leakage (Research Questions §3.1) says how much a player's actions reveal about their own
hand. This page proves what the score is, when it can be negative, and what a wrong policy model
can do to it (MMA2, the conceptual part; D140). It changes nothing registered.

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
| "Total leakage over a game is what the game revealed" | No (§4) |
| "The true leakage is at least the estimate" | Only where the rules-only distribution is the true one (Result 4) |

The proofs assume that s holds everything public, that the policy depends only on the hand and s,
and that means are over held-out games. People also act on private things, such as what they have
forgotten. That is part of π: the policy is the average over them.

## 8. Checks

`test_leakage.py` states each result as a property of `fish_research.leakage.Decision`, a decision
with its hands, actions and probabilities as exact fractions, and tests it on random ones: any
legal sets, any history and any policy model. Each side of each result is computed from its own
definition. The examples above are tests too. At real positions, `ask_leakage` equals §3.1's
definition written out over every remaining deal with the rules engine's legal asks, agrees with
Result 5 at the first ask, and with few draws is right on average once corrected.
