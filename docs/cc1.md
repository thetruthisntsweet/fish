# CC1: why exact counting is feasible in Fish

B2 ([b2.md](b2.md)) counts, exactly, the deals that fit everything a seat has seen, and reads
each card's probabilities off the count (D133). Counting the ways to fill a table with given row and
column sums and forbidden entries is #P-hard in general: it includes the permanent (Valiant,
1979). This page says why Fish is not the general case, and proves how large the count's state
can get (D157). `fish_research.cc1` does the search; `test_cc1.py` checks it.

## 1. Layer 1 is a flow, B2 a count

Layer 1 ([deduction.md](deduction.md)) asks whether some deal fits: each card in play goes to
one seat its facts allow, each seat gets exactly its hand size at the anchor, and each seat that
asked in a set holds at least one card of it (R.3.2). That is a flow problem: cards flow to
seats, each card once and each seat exactly its hand size, and an "at least one" fact is a node
that must carry at least one card, which lower bounds on a maximum flow handle. A card can be
with a seat exactly when some flow puts it there, which one flow and its residual graph decide,
so Layer 1 is exact on every position.

B2 asks how many deals fit, and how many put each card with each seat. Same constraints,
counted instead of tested, and so exact too: every card's probability is a ratio of whole
numbers.

## 2. The count and its state

The count takes the cards set by set, and within a set in card order. After t cards, the state
is how many of them each seat has received, (r₁, …, r₆), with 0 ≤ rᵢ ≤ hᵢ (seat i's hand size at
the anchor) and r₁ + … + r₆ = t. Alongside it is a mask of which of the current set's "at least
one" facts are already met; at each set boundary only states with every bit set go on. A forward
pass counts the ways to reach each state, a backward pass the ways to finish from it, and their
products give every card's exact count with every seat. In one line, the count is the coefficient of
∏ xᵢ^{hᵢ} in a product of one linear form per card, with powers above hᵢ dropped ([ring.md](ring.md) §1).

**The mask.** Layer 1 keeps at most one "at least one" fact per seat per set, never records a
seat's own (it knows its hand), and drops any already certain. So the mask has at most 6 bits
in the public view and at most 5 in a seat's view. D133 gave 2^6 for both; 2^5 is the bound for
a seat's view.

## 3. Why the state is small

**In general.** For k seats and n cards, the states after t cards are the whole-number points
of one slice of a box: 0 ≤ rᵢ ≤ hᵢ with r₁ + … + r_k = t. Fixing k − 1 coordinates fixes the
last, so there are at most (n + 1)^(k − 1) of them, and the mask multiplies that by at most 2^k.
The count is therefore polynomial in the number of cards for a fixed number of seats. The
permanent is hard because a square matrix has as many rows as columns: the number of "seats"
grows with the cards. Fish has six seats however the cards fall.

**For Fish, exactly.** The number of states after t cards is the coefficient of x^t in
∏ᵢ (1 + x + … + x^{hᵢ}). Its largest value, over t and over every vector of hand sizes whose total
is at most 54, is a finite search: every partition of every total up to 54 into six parts (five
for one seat's view), since the order of the seats does not matter. `fish_research.cc1.worst`
runs it in about 6 seconds, and the search is the proof.

| View | Most hand-size states at one card | Hand sizes that reach it | Cards counted |
| --- | --- | --- | --- |
| Public view, any hand sizes | 55,252 | nine each | 27 |
| One seat's view, full memory | 6,000 | the other five nine each (the deal) | 22 (and 23) |
| One seat's view, any memory | 11,606 | the other five 11, 11, 11, 11, 10 | 27 |

With full memory the anchor is the deal, so a seat's view counts the other five seats' nine
cards each. With a shorter memory the anchor's hand sizes can be anything, and the worst case
is the other five holding all 54 cards between them, which only happens with the observer's
hand empty.

**Reached, not only bounded.** At the deal, in the public view, nothing is ruled out, so every
vector of counts up to nine each that sums to 27 occurs: the count visits exactly 55,252 states
after 27 cards. A seat's view at the deal visits exactly 6,000, and a table with the other five
holding 11, 11, 11, 11 and 10 and nothing ruled out visits exactly 11,606. The tests build those
states directly (`reachable`) and count them. On real positions, with full memory and the last 8
events, every view stays within the bound for its anchor's hand sizes.

## 4. What it costs

From the November prototype (D133, `packages/fish-research/prototypes/b2_count/`), in pure
Python on one core: exact marginals for a seat's view with full memory took a median of 9 ms
and a mean of 40 ms, about 185 ms at the deal (the costliest position, where the 6,000-state
bound is reached), and the public view 6 to 13 times that. Those are the prototype's figures on
the machine D133 records.

The count B2 uses (T5.3, `fish_agents.layer2`) takes a median of 2.1 ms and a mean of 9.4 ms for
a seat's view with full memory on an M5 MacBook Pro, and 14.6 and 101 ms for the public view. On
the same games and machine the prototype took 4.3 and 22.7 ms, and 29.5 and 243
([b2.md](b2.md) §3). It is faster because interchangeable cards are placed together (A4), so it
visits fewer states than §3's bounds allow: at the deal, one. The bounds hold for it, and are
what the count costs where cards cannot be grouped.

The count is of deals at one moment. How many moments a game can reach is another matter:
[size.md](size.md).

## 5. Checks

`test_cc1.py`: slice counts and the search against brute force on small boxes and totals; the
three bounds and where they are reached; the states visited on real positions within their
bound; the mask within 6 bits, or 5 in a seat's view, with no seat holding a fact of its own.
Each was tried against a planted mistake on a scratch copy:

| Plant | Caught by |
| --- | --- |
| The search caps each hand at nine | the bounds test (11,606 needs hands of eleven) |
| The search stops halfway through the totals | brute force and the bounds test |
| Each hand's cap is one too low | brute force, the bounds and real positions |
| The visited states ignore Layer 1's forbidden entries | the 6,000 test and a constructed case |
| Layer 1 records a seat's own "at least one" facts | the mask test, once both of Layer 1's guards are removed |

Layer 1 has two separate guards against counting a seat's own facts: it never records them, and
it drops any fact already certain. Removing only the second is not noticed, because the first
still holds.

Valiant, L. G. (1979). The complexity of computing the permanent. *Theoretical Computer
Science* 8(2): 189–201.
