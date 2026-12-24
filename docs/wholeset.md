# Whole sets: the chance that all six cards are where a model says

Research Questions §2 reports "the probability each model assigns to the exactly correct assignment of
a whole set", and §5.3 calls it the exact-set probability. This page says what that is for each model,
and what may be claimed from it and from call accuracy (MMA7, D163).

In short:

- **Multiplying six card chances does not give the chance of the set.** On average 23% of the product
  went to combinations the rules exclude (§4).
- **B2 has the real thing**, by counting deals.
- **B3's is B2's, moved as little as possible to agree with B3's card chances** (§2). If those card chances
  are right, the result is never worse than B2 on average. The product has no such promise.
- **The mean chance given to the truth rewards overconfidence**, so models are compared by log loss (§5).
- **B2's best chance on a call is not a ceiling on people** (§6).

## 1. Why not the product

Two cards must be split between two seats, and either split is as likely. Each card is 1/2 at each seat.
The chance of the true split is 1/2. The product says 1/4, and gives the other half to both cards being
together, which cannot happen. The product can also be too large: if two cards are together only one time
in five, it still says 1/4 for one way of being together that has chance 1/10.

## 2. B3's whole-set chances

For one set and one seat's view, let U(h) be B2's chance that the six cards have holders h = (h₁, …, h₆):
the share of the fitting deals that put them there (`layer2.assignments`). Let b_c(s) be B3's chance that
card c is with seat s. Among all laws on the combinations with U(h) > 0 whose card chances are b, take

```
Q  =  the one with the smallest KL(Q ‖ U)
```

**It has a simple form.** Q(h) = U(h) · f₁(h₁) · … · f₆(h₆) / Z, with one factor for each card's holder. It
is unique, and `fish_research.wholeset.fit` finds it by Newton's method on the logarithms of the factors, in
well under a second.

**If no law has B3's card chances**, for instance when they put more cards with a seat than it has room
for, they are first moved in a straight line towards B2's, which always fit. They stop just inside the
edge (99.9% of the way to it), so no possible combination gets chance 0. How much of B3's chances was kept is reported.
How often this happens is [coherence.md](coherence.md)'s question.

## 3. What it guarantees

**Result 1.** B2's own card chances give back B2's law. *Proof.* KL(U ‖ U) = 0. ∎

**Result 2.** Let P be the true law of the holders, given what the seat knows, and R the fit of P's own
card chances. For the fit Q of any model's card chances,

```
B2's mean log loss − Q's  =  KL(R ‖ U) − KL(R ‖ Q)
```

So if the model's card chances are right (Q = R), it does better than B2 by KL(R ‖ U), which is at least 0,
whatever P is.

*Proof.* The left side is the mean of log₂ [Q(h) / U(h)] over P. That is a sum of one term for each card's
holder and a constant, so its mean depends only on the card chances. P and R have the same ones, so the
mean is the same over R, where it is KL(R ‖ U) − KL(R ‖ Q). ∎

So a whole-set gain over B2 comes only from better card chances. It cannot show that B3 knows how cards go
*together* beyond the rules, because B3 has no output for that.

## 4. Tried where the truth is known

In games of six random players, a deal's true chance follows from the rules and the asks. At 1,367 sets in
60 such games, a perfect model of the single cards was given to each method (`scripts/whole_set.py`,
[whole-set.json](whole-set.json)):

| Whole-set chances | Mean log loss, bits | Sets where it is worse than B2 |
|---|---|---|
| B2, no model of play | 8.37 | |
| **fitted (§2)** | **8.10** | **0** |
| product | 8.61 | 838 |
| product, rescaled to the possible combinations | 8.17 | 446 |

Even with perfect card chances, the plain product is worse than ignoring them.

## 5. The exact-set probability

| Item | Value |
|---|---|
| when | at each call by a person, just before the cards are assigned |
| whose view | the caller's: their hand, and the events before the call |
| which set | the one called |
| what | the chance given to the six true holders, on either team |
| models | B2; B3 and B3-no-time by §2. Layer 1 alone has no law of whole sets, so it is left out |
| reported | log loss in bits per call, which compares the models; and the mean chance (0 to 1), as registered |

- **The mean chance describes; it does not compare.** Where one way has chance 0.6 and another 0.4, a model
  that says so averages 0.52. One that is certain of the first averages 0.6, though it is worse.
- **These are moments callers chose,** often because they knew something. No model is told that the caller
  is about to call, so their chances need not match how often the calls are right.

## 6. Call accuracy

Call accuracy is the share of people's calls that are correct (R.4.4). It is reported with why the others
failed, since these are different skills:

| Wrong because | |
|---|---|
| the other team held a card of the set | the wrong set, or too early |
| the team held it all, but a card was given to the wrong teammate | a wrong assignment |
| the caller ran out of time (R.4.3) | no assignment |

Run-out calls are reported apart: the rules make that player call (R.6.2). Votes and lost presses play no
part.

**Beside it: B2's best chance.** For each call, the chance of the likeliest assignment to the caller's team
under B2 (`best_call`).

**Result 3.** Suppose the holders really follow a law U, given what the caller knows. Then no way of assigning
the set from that knowledge is right more often than the largest U(h) over assignments to the team. *Proof.* A
given assignment h is right with chance U(h). Any rule picks one, or mixes several. ∎

**People do not play under B2's law.** B2 ignores how anyone plays. A caller who reads a teammate's asks knows
more, and can be right more often than B2's best chance. So:

- **May be said:** "people were right on x% of calls, where counting deals alone gives at best y%".
- **May not be said:** that y is the most a person could reach, or that beating it proves reading. They also
  choose when to call.

The same holds for P1's call ceiling: it is a ceiling for a caller who uses the rules alone.

## 7. Checks

`test_wholeset.py`, on real positions of bot games and on small laws written out by hand:

- the audit's example, and a product that is too large;
- B2's card chances give B2's law back, and a fit has the model's card chances and no impossible
  combination;
- Result 2 for right card chances and for wrong ones, against true laws that are not of the fitted form;
- card chances that fit no law are moved exactly as far as they must be, and ones close to certain still
  fit;
- the overconfidence example, and what is refused.
