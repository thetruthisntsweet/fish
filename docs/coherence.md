# Do B3's chances fit together?

B3 gives each hidden card a chance at each seat, one card at a time. Nothing makes the whole table
possible: it may expect ten cards with a player who holds seven. This page says how that is measured, what
it costs, and what is done about it (MMA8, D163).

In short:

- **RQ1 keeps B3 as registered:** Layer 1's zeros, everything else learned. The scaled version (goal L2) is
  reported beside it.
- **Scaling to the hand sizes always lowers the loss,** at every position, by an amount known without
  seeing the cards (§2). So B3's gain over B2 is, if anything, understated, and we can say by how much.
- **Right hand sizes do not make a table possible.** L1 has them, and still breaks more than half of
  what asks reveal (§3, §4).
- **Calibration error cannot rank models.** The model that knows least scores a perfect 0 (§5).

## 1. What is required of every table

Checked at every position (`fish_research.coherence.check`); a failure is a fault and stops the analysis.

- A chance only where Layer 1 allows the seat, and some chance wherever it does. The 0.001 floor (D162) sees
  to the second.
- Each card in play sums to 1. A card whose holder is known is 1 there, by Layer 1 and not by the model.
- **Order:** average the five runs, apply the floor, and only then scale, where a scaled table is wanted. A
  floor put on last would spoil the hand sizes. An average of tables with the right sizes has them too.

## 2. Hand sizes

The **gap** of a seat is the cards expected with it less the cards it holds.

The scaled table Q is the closest one to B3's table b (least total KL divergence over the cards) that gives
each seat its hand size. It is b times one factor for each card and one for each seat:
Q_c(s) = a_c · b_c(s) · β_s.

**Result 1.** Whoever holds the cards, b's total log loss less Q's is Σ_c KL(Q_c ‖ b_c), which is at least 0.

*Proof.* Let card c be with seat h_c. The difference is Σ_c log₂ [Q_c(h_c) / b_c(h_c)] = Σ_c log₂ a_c +
Σ_s n_s log₂ β_s, where n_s is how many of the open cards seat s holds. The hand sizes fix n_s, so the
difference is the same for every possible deal. It is therefore also its mean under Q, whose expected
numbers are the same n_s. That mean is Σ_c KL(Q_c ‖ b_c). ∎

This is not an average: it holds at each position. So:

- **L2 is not a question about data.** Its improvement is exactly how far B3 is from the hand sizes. A
  measured worsening would be a bug.
- **RQ1's gain with plain B3 is too small by exactly that much.** The figure is reported beside it. Plain B3
  stays primary, as registered, so no one can say the model was mended to pass.

## 3. What asks reveal, and whole deals

An ask shows that the asker held a card of the set (R.3.2). When Layer 1 cannot place it, that is a
**fact**: "seat s holds at least one of these cards". A possible table expects at least 1 of them with s.

Hand sizes do not ensure this. Say four cards are split two and two between seats A and B, and A asked
holding the first or the second. Chances 0.4, 0.4, 0.6, 0.6 for A have the right sizes, but expect only 0.8 of
the first two with A.

A stricter test is whether a set's six card chances come from *any* law on the combinations the rules
allow. [wholeset.md](wholeset.md) §2 computes it. When they do not, B3's whole-set chances move towards B2's
until they do, and how much was kept is reported.

**Neither is forced on B3.** Reported for B3 and B3-no-time: the hand-size gap, facts broken, sets that fit no
law, and the bits scaling would spare.

## 4. How simple models do

898 positions of 40 games between six full-memory B1s (`scripts/coherence.py`,
[coherence.json](coherence.json)):

| | Floor | L1 | B2 |
|---|---|---|---|
| bits per card | 2.2004 | 2.1692 | 1.9912 |
| bits per card scaling spares | 0.0312 | 0 | 0 |
| largest hand-size gap, mean (most) | 1.6 (3.6) cards | 0 | 0 |
| facts broken | 48% | 59% | 0 |
| sets that fit no law | 60% | 58% | 0 |
| calibration error, everyone | **0.0000** | 0.0012 | 0.0264 |
| calibration error, teammates | 0.0015 | 0.0012 | 0.0243 |
| calibration error, opponents | 0.0010 | 0.0023 | 0.0278 |

L1 is the floor, scaled, and its loss is lower by exactly the 0.0312 Result 1 gives. B2 is an average over
real deals, so it always fits together.

## 5. Calibration

The registered calibration error uses ten equal bins of chance (`Calibration`). Every chance that a hidden
card is with a seat the rules allow is counted against whether it was there.

**It says whether a model's numbers can be taken at face value. It does not say which model knows more.**

- **The floor scores 0 by construction.** It gives a card the same chance at each seat, so these all fall in
  one bin and add up to the one seat that has the card, whatever happens.
- **B2 scores worst here and predicts best.** It assumes every fitting deal is as likely, and B1s do not
  play that way. B2 failing this test on real play is expected, and is what B3 is there to learn.

So calibration error is always shown with log loss, for everyone, teammates, opponents and by stage, and no
claim that one model is better rests on it.

**P2**, the stretch goal on how beliefs move, has two conditions of its own. It must follow a fixed fact, such
as who was dealt a card, since the present holder changes. And beliefs that do not drift on average need not
be right: one that never moves passes.

## 6. Checks

`test_coherence.py`, on real positions of bot games:

- **Result 1** for models that know nothing of hand sizes, on the true deal and on five others drawn at each
  position;
- scaling the floor gives L1, and leaves B2 alone;
- B2 has no gaps, breaks no facts and fits in every set;
- an average of tables with the right sizes has them; the example in §3; calibration by hand; the floor's
  perfect score; and what is refused.
