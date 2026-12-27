# A4: counting deals in a polynomial ring

B2 ([b2.md](b2.md)) counts the deals that fit everything a seat has seen. This page says what that
count is in one line of algebra, proves it, and builds it twice more from the algebra alone (A4, D169):

- with whole numbers, it gives B2's answers exactly, in about half B2's time for a seat's view and
  70% for the public view (§6);
- with true and false in their place, it gives Layer 1's answers without Layer 1's solver, and agreed
  with it for every card at 319,032 positions (§5).

Nothing in the study changes. B2 stays `b2-v1` with the count it was scored with. The code is
`fish_research.ring`.

## 1. The statement

Give each seat s a variable x_s. Let h_s be how many cards the seat still needs once the cards with one
possible holder are placed. A card c that the seats A_c may hold becomes the sum of their variables,
ℓ_c = Σ_{s ∈ A_c} x_s. Then, with no other facts,

> **the number of deals that fit is the coefficient of ∏ₛ xₛ^{hₛ} in ∏_c ℓ_c, computed in
> ℤ[x₀, …, x₅] / (x₀^{h₀+1}, …, x₅^{h₅+1}).**

**Why.** Multiplying out ∏_c ℓ_c picks one allowed seat for each card, in every possible way: one term
for each placement. A term is x₀^{r₀} ⋯ x₅^{r₅}, where r_s is how many cards seat s was given. The
placements that fit are the ones with r_s = h_s for every seat, and the coefficient counts them. Working
in the quotient drops every term with some r_s above h_s. That loses nothing: exponents only grow, so
such a term could never become the target. ∎

The terms kept after t cards are the vectors of counts CC1 bounds, so there are never more than 55,252 of
them ([cc1.md](cc1.md) §3). For the paper, that is CC1's explanation in a sentence: *counting deals is
reading one coefficient of a product of linear forms in six variables, and the ring is small because a
hand is.*

## 2. The facts that are not about one card

Asking in a set shows that the seat held one of its other cards (R.3.2), so some facts say that a seat
held *at least one* of a few cards of one set. Call a fact broken when its seat has none of them. For a
set with facts f₁, …, f_k, let P(B) be the product of its cards' ℓ_c with the seat of each fact in B
taken out of that fact's cards: the placements in which every fact in B is broken, whatever the others
do. By inclusion and exclusion the placements that break none are

> F = Σ_{B ⊆ {1, …, k}} (−1)^{|B|} P(B).

A placement that breaks exactly the facts in a set D is counted once in each P(B) with B ⊆ D, so its
weight is Σ_{B ⊆ D} (−1)^{|B|}, which is 1 if D is empty and 0 if not. ∎

A set has at most one such fact for each seat, so this is at most 2⁶ products of at most six cards. The
facts of different sets share no card, so the whole count is the coefficient in the product of the sets'
factors F and the remaining cards' ℓ_c.

## 3. Grouping

Multiplication does not mind order. So all n cards that the same seats A may hold, and that no open fact
mentions, can be gathered from every set into one factor, and the multinomial theorem expands it:

> (Σ_{s ∈ A} x_s)ⁿ = Σ n! / ∏ₛ eₛ! · ∏ₛ xₛ^{eₛ}, over the exponents eₛ that sum to n.

At the deal every hidden card is in one group. The count for one seat's view is then a single
coefficient, 45! / (9!)⁵, and for the public view 54! / (9!)⁶.

**One card's count.** The deals with card c at seat s are the same coefficient with ℓ_c replaced by x_s.
For a card in a group that is xₛ · ℓ_Aⁿ⁻¹, which is (xₛ/n) ∂/∂xₛ of ℓ_Aⁿ: each term is multiplied by
eₛ/n. That is the share of the group's cards that the term puts at s, and it is the same for every card
in the group. For a card some fact mentions, the replacement is made inside each P(B).

## 4. The algorithm

1. Place the cards with one possible seat. Drop the facts they already meet.
2. Make a factor for each set with open facts (§2), and a group for each set of allowed seats (§3).
   Leave the largest group for last.
3. Multiply the factors together, the ones with most terms first, dropping any term that gives a seat too
   many cards. A group of two seats goes in as one power; a group of three or more a card at a time,
   which is fewer multiplications.
4. For each term left, the last group fills the remaining places in n! / ∏ n_s! ways. The sum of the
   products is the count.
5. Go back through the factors. At each, for every term e of the factor, add up the product of everything
   else at the monomial e leaves. Each card's counts follow from those sums (§3).

Steps 3 to 5 are exact in whole numbers, so the answers are the same on every machine.

## 5. True and false: a second solver for Layer 1

The argument in §1 uses only that "plus" and "times" can be reordered and multiplied out. "Or" and "and"
can too. With true for 1 and false for 0, the same product says *whether* some deal fits, and whether
one fits with card c at seat s: Layer 1's question ([deduction.md](deduction.md)), which Layer 1 answers
with a maximum flow. Running one programme over different kinds of number is the generalized distributive
law (Aji and McEliece, 2000).

"Or" has no subtraction, so §2 does not carry over. There the facts are followed as B2 follows them: a
separate polynomial for each combination of the current set's facts already met. A true/false polynomial
is only a list of which terms are present, so it is kept as the bits of one whole number, and multiplying
by x_s is a shift.

`scripts/check_layer1.py` compared the two at the deal and after every event of 160 bot games, 40 each of
random players, B0, B1 and B2 with full memory: every seat's view and the public view, with full memory,
the last 8 events and none ([layer1-check.json](layer1-check.json)).

| Views compared | Positions | Differences |
| --- | --- | --- |
| a seat's | 273,456 | 0 |
| public | 45,576 | 0 |

With full memory the solving rules out 3 to 8 places a position on average that no single card's facts
rule out, so there was something to get wrong. As a trial, one fact was hidden from the flow alone at 471
positions; the two then disagreed at 98.

**What this can and cannot catch.** Both answers start from the same list of facts, so a mistake in
solving would show, and a fact misread from the game would not. Playing deals forward in the rules engine
covers that (deduction.md, "Why it is exact"), and since then so does a page of rules that starts from the events
([rules-page.md](rules-page.md)). The flow stays: it is faster, about 1 ms or less against
1 to 1.5 ms for a seat's view and 10 to 16 ms for the public view.

## 6. What it costs

`scripts/time_ring.py` timed the algorithm of §4, B2's count and the November prototype (D133) at every
second decision point of `time_layer2.py`'s ten random games, one after another on one core of a Linux
machine, and checked that they agree at each of the 5,922 points: the total for all three, and every
card's count with every seat for the first two. Milliseconds ([ring-times.json](ring-times.json)):

| View, memory | Points | §4, median | mean | most | B2's, median | mean | most | Prototype, mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| a seat's, full | 2,538 | 1.3 | 7.7 | 156 | 3.7 | 17.0 | 219 | 40.5 |
| a seat's, last-8 | 2,538 | 3.9 | 9.6 | 164 | 7.9 | 20.2 | 217 | 54.4 |
| public, full | 423 | 6.5 | 143 | 2,734 | 24.4 | 198 | 2,553 | 448 |
| public, last-8 | 423 | 37.4 | 183 | 2,904 | 77.3 | 269 | 2,803 | 614 |

- **Where the time goes.** B2's count groups only the largest group; this one groups all of them, and
  reads one set of counts for each. Taking the factors with most terms first about halved
  the multiplications on a sample of these positions.
- **At the deal** it takes 0.07 ms for either view. The prototype took 224 ms for a seat's view and 2.8 s
  for the public one.
- **It does not help the worst case.** The hardest public positions, a little after the deal, take 2 to 3
  seconds either way: many facts are open and few cards are alike.

**B2 keeps its own count (D169).** Both give the same whole numbers, so swapping them would change no
result. It would mean running again every check that rests on B2, to save time the project does not need.
If RQ1's or RQ2's scoring turns out too slow, this count is ready.

## 7. Checks

`test_ring.py`: both versions against every deal tried one by one, on small made-up facts with and without
a fitting deal, and against Layer 1 and Layer 2 on real positions; the closed forms at the deal; and
groups and facts side by side. Each was tried against a planted mistake on a scratch copy:

| Plant | Caught by |
| --- | --- |
| True/false: a full hand can take another card | every deal tried one by one |
| True/false: a set can end with none of its facts met | four of the tests |
| True/false: the way back ignores what the way there reached | the constructed case and real positions |
| Inclusion and exclusion with the wrong sign when two facts are broken | every deal, a constructed case and real positions |
| The last group may leave another seat a place | every deal, two constructed cases and real positions |
| A group's share counts a term once instead of eₛ times | a constructed case added for it |

Nothing caught the last one at first: it needs two or more cards that share the same two seats and do not
go last, which came up twice in 1,644 real positions. The case was added, and the code was right. One plant is
not a mistake: keeping terms that overfill a hand only wastes time, as §1 says.

Aji, S. M., and McEliece, R. J. (2000). The generalized distributive law. *IEEE Transactions on
Information Theory* 46(2): 325–343.
