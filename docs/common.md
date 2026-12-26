# Is the public view common knowledge?

The study describes what the table has seen by its **public view**: the deals that fit every ask, answer, call
and choice so far, using nobody's hand. This page asks whether that is also **common knowledge**: what
everyone knows, everyone knows that everyone knows, and so on without end (EL1, D171).

- **Not always.** Everything in the public view is common knowledge. In some positions something
  more is common knowledge too, and the public view misses it.
- **Without "held at least one of these" facts there is one exception**, and a theorem says exactly when: the
  cards in doubt form a ring round all six seats (§2). Those facts allow others (§3).
- **Legal games can get there** (§4). In 160 bot games none was found, but about
  60% of the positions were not looked at (§5).
- **No result changes.** B1, B2, B3 and RQ1 use what one seat knows, and RQ2 measures against the public view by
  definition. The paper says "public view" and not "common knowledge".

The code is `fish_research.common`. Everything here is for full memory, and for what the rules reveal, not
what players might read into how others play.

## 1. The question made exact

Take every deal that fits the public view. A seat sees its own hand and what is public, so **it cannot tell two
of these deals apart exactly when it holds the same hand in both**. Join two deals when some seat cannot tell
them apart. A fact is common knowledge when it holds in every deal that can be reached from the real one by
any number of steps (Aumann, 1976).

So if all the deals are joined up, common knowledge is just the public view. If they fall into separate
groups, everyone knows which group is the real one, and knows that everyone knows it, and the public view
does not say so.

**One seat is enough to join them all.** If some seat has no card in doubt, its hand is the same in every deal,
and every two deals are one step apart. This holds whatever the other facts are.

## 2. The theorem

Call a card *in doubt* if some fitting deals put it with different seats. Suppose the facts are only which
seats each card may be with and how many cards each seat holds.

> **Theorem.** With three seats or more, the deals split into separate groups exactly when every card in doubt
> can be with exactly two seats, and those pairs, drawn as lines between seats, form a single ring through
> every seat.

**A ring splits them.** Number the k seats round the ring. Of the n_j cards between seats j and j+1, let x_j be
with seat j+1. The hand sizes fix x_j − x_{j−1} for every j, so one number, x_0, fixes all of them. Take two
deals with different x_0. Then every x_j differs, so every seat holds a different number of the cards after
it, and nobody has the same hand in both. No step joins them. And there are at least two values of x_0: every
card is in doubt, so in some deal some card between seats 0 and 1 is with seat 1; if x_0 took one value only,
each x_j would too, and since every pair has a card at each end in some deal, 0 < x_j < n_j for all j, so
moving one card a step round between every pair would fit as well. ∎

Deals with the same x_0 differ only in which cards make up each number. Trading two cards between two
neighbours leaves another seat's hand alone, so those deals are all joined. **There is one group for each value
of x_0, with ∏ⱼ C(n_j, x_j) deals.**

**Nothing else splits them.** Suppose X and Y are fitting deals that are not joined, chosen to differ in as few
cards as possible. Draw an arrow for each card they place differently, from its seat in X to its seat in Y.
Every seat has as many arrows in as out, so the arrows contain a loop that visits no seat twice.

1. *Moving the cards of one loop in X gives a fitting deal Z.* If the loop missed a seat, that seat's hand would
   be the same in X and Z, so they would be joined; Z is nearer to Y, so Z and Y would be too. So the loop goes
   through all k seats. If other arrows were left, Z would be nearer than Y to X and nearer than X to Y, and X
   would be joined to Y through it. So the difference is exactly one ring: a card c_i goes from seat i to seat
   i+1, for every i, counting round.
2. *A card d that stays at seat p in both can only be allowed at p and one neighbour.* Suppose d may be at p+m
   with 2 ≤ m ≤ k−2. From X, move d to p+m and c_{p+m}, …, c_{p−1} on by one: a loop of k−m+1 ≤ k−1 seats. Then
   move d back and c_p, …, c_{p+m−1} on by one: a loop of m+1 ≤ k−1 seats, which ends at Y. Each step leaves some
   seat alone, so X and Y are joined.
3. *Nor can d be allowed at both neighbours.* From X, swap d with c_{p−1}, so d is at p−1. Then move d to p+1 and
   c_{p+1}, …, c_{p−2} on by one, which leaves seat p alone. Then swap d with c_p. That ends at Y in three
   steps, each of which leaves some seat alone.
4. *And c_i may be at i and i+1 only.* If it could be at i+m with 2 ≤ m ≤ k−1, then from X move it there and
   c_{i+m}, …, c_{i−1} on by one: k−m+1 ≤ k−1 seats. Then move it from i+m to i+1 and c_{i+1}, …, c_{i+m−1} on by
   one: m ≤ k−1 seats. That ends at Y.

So every card in doubt has two possible seats, next to each other on the ring, and c_0, …, c_{k−1} give every
pair a card. ∎

## 3. What "held at least one of these" facts change

An ask shows that the asker held another card of the set (R.3.2). Such a fact can rule out the deals in
between, so step 1 of the proof fails: moving one loop can leave a fact unmet that the next loop would meet
again. Both of these happen:

- **Facts can split deals that no ring splits.** Seven cards in doubt, between seats 3 and 5, 4 and 5, 2 and 3, 0
  and 1, 1 and 2, 0 and 5, and 4 and 5. Two loops of cards pass through seat 5. Moving either alone would
  leave it without a card it must hold one of; moving both changes all six hands.
- **Facts can leave a ring whole**, by ruling out every value of x_0 but one.

So with facts still open the groups are found by listing. Cards that may be with the same seats and are named by
the same facts are interchangeable, and two of them can trade places without a third seat noticing. So it is
enough to list how many of each kind every seat holds, and to join two such lists when some seat's is the same
in both. That is exact, and far shorter than listing the deals.

## 4. Two legal games

Both are in `packages/fish-research/tests/vectors/common.json`, and the tests play them in the engine.

**A ring.** Eight sets have been called, four to each team. The spades from 9 to ace are left, one card each. Then
twelve asks, all missed:

| Asker → asked | Card | | Asker → asked | Card |
| --- | --- | --- | --- | --- |
| 3 → 1 | K♠ | | 5 → 2 | K♠ |
| 1 → 5 | 9♠ | | 2 → 4 | 10♠ |
| 5 → 0 | J♠ | | 4 → 0 | A♠ |
| 0 → 3 | 10♠ | | 0 → 4 | 9♠ |
| 3 → 1 | A♠ | | 4 → 2 | Q♠ |
| 1 → 5 | Q♠ | | 2 → 3 | J♠ |

A miss shows that neither the asker nor the asked has the card. Each card has been asked for twice, so each has
two seats left:

| Card | 9♠ | 10♠ | J♠ | Q♠ | K♠ | A♠ |
| --- | --- | --- | --- | --- | --- | --- |
| may be with | 2, 3 | 1, 5 | 1, 4 | 0, 3 | 0, 4 | 2, 5 |

The seats form the ring 0–3–2–5–1–4–0, and two deals are left. Every seat holds a different card in each, so
every seat knows the whole deal, and knows that everybody does. The public view calls the two equally
likely. Of all 720 ways to place the six cards, only these two show the table the same game.

**Facts alone.** Seven sets have been called. The low spades and the high hearts are left, and after 27 asks four
deals are left, in two groups of two. The six hearts lie on a ring of their own and five spades on a smaller
one. Cards of both sets together would give a way round in smaller steps, but the facts say that every seat
has a card of each set it asked in, and that rules those steps out. So everybody knows where every heart is, and
the public view does not. There is no ring in the theorem's sense, since the pairs of both sets together are
not one.

## 5. How often

`scripts/common.py` looked at the public view, with full memory, at the deal and after every event of 40 games
each between random players, B0s, B1s and B2s ([common.json](common.json)).

| Games | Positions | A settled seat | No facts open | Listed | Sampled | Not looked at | Split |
| --- | --- | --- | --- | --- | --- | --- | --- |
| random | 3,029 | 624 | 56 | 257 | 433 | 1,659 | 0 |
| B0 | 1,924 | 345 | 66 | 194 | 277 | 1,042 | 0 |
| B1 | 5,530 | 451 | 40 | 352 | 954 | 3,733 | 0 |
| B2 | 4,709 | 308 | 74 | 999 | 682 | 2,646 | 0 |

- **3,766 positions are decided exactly**: by a settled seat, by the theorem, or by listing.
- **2,346 are sampled**, one in five of those too large to list. Twenty deals are drawn at random and joined to
  each other by steps found one pair at a time. They always were. That is evidence and not proof: a second
  group with 14% of the deals would be missed one time in twenty, and a smaller one more often.
- **9,080 were not looked at.** They are of the same large kind as the sampled ones.

**The two games above had to be looked for.** A search that chose each ask to leave as few seats as it could for
each card reached a split in 39 of 1,124 endgames. One that asked mostly at random reached none in about 7,000.
Neither search is kept in the repository; the games they found are, and the tests do not rely on how they were
found.

## 6. What follows

- **Words.** "Public view" means the deals that fit what the table has seen. "Common knowledge" is not used for it.
- **Nothing measured changes.** What one seat knows comes from its own hand and the public view, and is exact
  either way; in the ring above, B1 knows the whole deal. RQ2's leakage is measured against the public view
  because that is how it is defined.
- **For EL2**, which asks what a team mutually knows: the public view is the right starting point in ordinary
  play, and `groups` gives the exact answer where few enough deals are left to list.
- **People's games** can be counted the same way on the training split after the freeze, if it is wanted.

## 7. Checks

`test_common.py`: the groups against every pair of deals compared hand by hand; the theorem on every position of
three seats with up to six cards in doubt and of four seats with up to five, 116,806 in all, and on random
positions of up to six seats; the shorter lists against the full ones; and both legal games, with every
placement that could have shown the same game played through the engine.

Twenty-two mistakes were planted on a scratch copy, twelve in the theorem's code and ten in the faster ways.
Thirteen were caught. Five got through and now have tests: a settled seat's known cards counted as doubtful, one seat
never compared, a link accepted without a deal behind it, deals called joined when no link was found, and
the limit on steps ignored. Four change no answer: two were checks the code did not need, now removed, and two
only waste time.

Aumann, R. J. (1976). Agreeing to disagree. *The Annals of Statistics* 4(6): 1236–1239.
