# Baselines

What the rules alone predict about hands, before anyone plays well or badly (C3, D153): how
many cards of a set a dealt hand holds, how often a team is dealt a whole set, how often an ask
succeeds, and which sets a random legal asker names. Every number is exact, a fraction computed
with whole numbers by `fish_research.baselines`, and derived a second way from generating
functions by `fish_research.baselines_gf` (X1, the appendix). `scripts/baselines.py` prints
them all, with `--json`.

## 1. The model

A number quoted without its model is where baselines go wrong: "the chance an ask succeeds"
means one thing at the deal and another after twenty events. Every figure here assumes:

- **The deal is uniform** (R.1.4): every split of the 54 cards into six hands of nine is
  equally likely. That is the shuffle's job, tested in test_rng.py; §5 checks the deal against
  these numbers.
- **Only what is named is known.** A deal-time figure conditions on nothing, or on the
  observer's own hand (R.2.1). A mid-game figure conditions on the observer's hand and the
  public hand sizes (R.2.2), every placement of the unseen cards that fits them equally
  likely. It ignores the history, so it is the floor Layer 1 and B2 improve on, not what they
  say.
- **No strategy.** Where a choice is involved, it is uniform among the legal ones (R.3.2), as
  B0 makes it. Nothing here describes people or B1.

## 2. The numbers

| Quantity | Exact | Decimal |
| --- | --- | --- |
| A dealt hand holds none of a given set | 77,572 / 245,973 | 0.3154 |
| ... one card of it | 174,537 / 409,955 | 0.4257 |
| ... two | 17,028 / 81,991 | 0.2077 |
| ... three | 3,784 / 81,991 | 0.0462 |
| ... four | 396 / 81,991 | 0.0048 |
| ... five | 18 / 81,991 | 0.00022 |
| ... all six | 4 / 1,229,865 | 0.0000033 |
| A dealt hand holds some whole set | 12 / 409,955 | 0.000029 |
| A given team is dealt a given whole set | 506 / 44,149 | 0.0115 |
| Whole sets dealt to the two teams, expected | 9,108 / 44,149 | 0.2063 |
| Some team is dealt at least one whole set | 44,811,360,849,939 / 243,367,428,206,014 | 0.1841 |
| The first ask succeeds, any legal target | 1 / 5 | 0.2 |
| The first ask's card is with some opponent, not a teammate | 3 / 5 | 0.6 |

A hand holds one card of a set on average (6 × 9 / 54), and at least one card of 6.16 of the
nine sets. How many sets are dealt whole, from X1: none in 81.6% of deals, one in 16.3%, two
in 2.0%, three or more in 0.1%.

**Mid-game**, given only the asker's hand and the hand sizes, an ask for a card the asker lacks
succeeds with probability n_t / U: n_t the target's hand size, U the cards the asker cannot see
(54, less its own hand, less the scored sets' cards). That is exact only under §1's model; a
real game's history shapes where the cards are, which is why §5 checks only the first ask.

## 3. The ask-direction null

An ask needs a card of the set and names a card the asker lacks (R.3.2), so a hand holding h of
a set has 6 − h asks for it per opponent with cards. Asking uniformly among legal asks names a
set with probability proportional to 6 − h, for every set held in part: **a random asker leans
toward the sets it holds fewer of.** A set held whole has nothing left to ask for and cannot be
named.

At the first ask, averaged over all 23,905 ways a hand can split across the sets:

| Asker | Cards held of the set it names, expected | h = 1 | h = 2 | h = 3 | h = 4 | h = 5 |
| --- | --- | --- | --- | --- | --- | --- |
| Uniform among legal asks (B0) | 5,227,902,117 / 3,727,769,045 = 1.402 | 0.660 | 0.283 | 0.053 | 0.004 | 0.0001 |
| Uniform among the sets it can ask for | 94,616,916 / 63,308,765 = 1.495 | 0.601 | 0.314 | 0.076 | 0.009 | 0.0005 |
| In proportion to h: RQ2's hand-count policy | 6,761,577 / 3,853,577 = 1.755 | 0.426 | 0.415 | 0.139 | 0.019 | 0.001 |

So "people ask for sets they hold more of" means more than 1.402, not more than 1.495 or the
deal's average of 1. Against the wrong null a real lean can vanish or a missing one appear.
Later in a game the null depends on the hand: `ask_null(held)` gives, for any hand, the chance
each set would be named at random.

This is context, and changes nothing registered. RQ2's model and test stay as D143 froze them;
the hand-count policy in [mde.md](mde.md) is a leakage model, not this null. A comparison of
people's asks with the per-ask null is exploratory and labelled so wherever it appears.

## 4. How the numbers are computed and checked

`fish_research.baselines` takes the deck's shape (sets, cards per set, seats per team, hand
size) as parameters, Fish's 9, 6, 3 and 9 by default, and works in whole numbers and `Fraction`
throughout. Each function is checked exactly against brute force on six small decks: the
smallest has 720 deals, enumerated whole; the others enumerate whatever the quantity depends
on, every hand or every team split, and include a deck where a hand can hold two whole sets and
one with a single seat per team. The brute force found one limitation at once: a set larger
than a hand made a binomial negative, now zero. "Some team is dealt a whole set" is by
inclusion–exclusion over sets whole to either team; the ask-direction null averages over every
hand composition, weighted by its multivariate hypergeometric chance.

## 5. The engine and B0 against them

These checks are statistical smoke tests: a pass fails to reject. They are marked
`statistical`, left out of the default run and run nightly with A1's, each at level 0.001
(`fish-research/tests/test_baselines_statistical.py`, about 35 seconds).

| Check | Data | Result (seeds from 0) | Detects, about |
| --- | --- | --- | --- |
| Cards of one set in one hand, the pair rotating with the seed | 20,000 deals | 6,312 / 8,527 / 4,131 / 921 / 106 / 3 / 0, p = 0.94 | a shift of 0.011 in the chance of none |
| Some team is dealt a whole set | 20,000 deals | 3,593 (0.180), p = 0.10 | 0.009 |
| B0's choice of set at every ask, against each ask's own null | 2,000 games, 72,843 asks | p = 0.30 | 0.006 in the share naming a set held once |
| The first ask, before any call, succeeds 1 time in 5 | 8,427 games of 10,000 | 1,714 (0.203), p = 0.44 | 0.014 |

"Detects" is the shift that sits 3.3 standard errors out, where a two-sided test at 0.001 has
even odds of rejecting.

Two of these need care to stay exact. B0's set choice is tested at every ask, not just the
first, because given its hand B0 chooses uniformly among its legal asks, and the number of
opponents with cards multiplies every set's count alike. And the first ask is exact even though
whether B0 asks or calls depends on its hand: given the asker's hand, the card is with a given
opponent with chance 9/45 whatever the hand. About 16% of games have a call first (B0's first
turn includes calls, and each seat declares 1 time in 100 in the opening window), and are left
out. One exact check runs by default: at every ask in 20 games, B0's view lists exactly
(6 − h) asks per opponent with cards for each set held h times, 0 < h < 6, the assumption the
null rests on.

**Planted mistakes.** Each check was run against a deliberate bug on a copy never merged:

| Plant | Caught by |
| --- | --- |
| C3: a hypergeometric term off by one card | the brute-force counts |
| C3: a sign wrong in the inclusion–exclusion | the brute-force team splits |
| C3: the null counts asks for sets the asker does not hold | the brute-force null |
| X1: half the roots of unity needed, so coefficients alias | the cross-check with C3 |
| X1: a wrong term in the whole-set generating function | the cross-check with C3 |
| The engine: one deal in ten skips the shuffle | the deal's count check |
| B0: picks a set uniformly, then a card in it | B0's set-choice check |

## 6. What it gives the others

- **RQ2**: the right null for the direction of people's asks, as exploratory context beside
  the registered test.
- **RQ1 and B2**: the rules-only floor for an ask, n_t / U, that every belief model must beat.
- **DY1 and T6.7**: how often a game starts with a whole set already on one team.
- **The paper**: a short table of what the rules alone predict, in exact fractions.

## Appendix: the same counts from generating functions (X1)

X1 derives C3's counts a second way, in `fish_research.baselines_gf`. An import-linter contract
keeps it from importing `fish_research.baselines`, so a mistake would have to be made twice,
in two different forms, to survive the test that the two agree exactly for Fish and every
small deck.

**The generating functions.** y counts cards. The hands holding k cards of a given set are
the coefficient of x^k y^9 in

```math
(1 + xy)^{6} \, (1 + y)^{48},
```

x marking the set's cards. A team's 27 cards with no set whole to either team, every set split
between the teams, are the coefficient of y^27 in ((1 + y)^6 − 1 − y^6)^9, and marking the
sets that are whole with z,

```math
\left( (1 + y)^{6} - 1 - y^{6} + z\,(1 + y^{6}) \right)^{9}
```

counts teams by how many sets are whole: the coefficient of z^j y^27, over C(54, 27), is the
chance exactly j sets are dealt whole (§2).

**Cauchy's formula as a finite sum.** A coefficient is a contour integral around the origin.
Taken over the unit circle and sampled at the M-th roots of unity ω^j, with M above the
polynomial's degree, it is exactly a finite sum, because every other power of ω sums to zero
over the roots:

```math
[y^n]\,P(y) = \frac{1}{2\pi i} \oint \frac{P(y)}{y^{n+1}}\,dy = \frac{1}{M} \sum_{j=0}^{M-1} P(\omega^j)\,\omega^{-jn}.
```

**Why modulo a prime, not in floating point.** In complex doubles the sum is not safe at
Fish's size: (1 + y)^54 reaches 2^54 on the circle, so the rounding error is several units and
the nearest whole number can be wrong. The same identity holds in any field with M-th roots of
unity. Modulo the prime p = 2^64 − 2^32 + 1, whose multiplicative group is generated by 7 and
has order 2^32 × 3 × 5 × 17 × 257 × 65537, there are M-th roots of unity for every power of
two M up to 2^32, and the sum (the number-theoretic transform) is exact. A residue is the count
when the count is below p. Every coefficient here is a count, so none exceeds the polynomial's
value at 1; the code evaluates that exactly and refuses when it is not below p. The largest
count needed, C(54, 27), is about 2 × 10^15, far below p ≈ 1.8 × 10^19.

The floating-point version runs too, with a conservative bound on its rounding error of about
(degree + 2) × P(1) × 2^-52, and returns an answer only when the bound is below one half: it
agrees with the exact sum on small decks and refuses Fish's team counts, where the bound is in
the hundreds.
