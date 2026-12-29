# Is the public view common knowledge?

The study describes what the table has seen by its **public view**: the deals that fit every ask, answer, call
and choice so far, using nobody's hand. This page asks whether that is also **common knowledge**: what
everyone knows, everyone knows that everyone knows, and so on without end (EL1, D171).

- **Not always.** Everything in the public view is common knowledge. In some positions something
  more is common knowledge too, and the public view misses it.
- **Without "held at least one of these" facts there is one exception**, and a theorem says exactly when: the
  cards in doubt form a ring round all six seats (§2). Those facts allow others (§3).
- **Legal games can get there** (§4), in twelve asks from the deal, with no set called. In 160 bot games none was
  found, but about 60% of the positions were looked at for one kind of split only (§5).
- **The smallest games that do** are in §8 (LG10), and **the fewest asks** in §9 (LG25): twelve are enough in two
  different ways, and nothing shorter is known.
- **The theorem is proved by machine**, in Lean (LG7, §10).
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

**Lean has checked every step** (LG7, §10). The first half needs three seats because a card then belongs to one pair
of neighbours only. With one or two seats the theorem holds too, for another reason.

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

## 4. Three legal games

The first two are in `packages/fish-research/tests/vectors/common.json`. The tests play all three in the engine.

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

![Two rings of the six seats in the order 0, 3, 2, 5, 1, 4, with one card between each two neighbours. On the left, as
dealt: 3 holds the queen, 2 the nine, 5 the ace, 1 the ten, 4 the jack and 0 the king. On the right every card is one step
round: 0 holds the queen, 3 the nine, 2 the ace, 5 the ten, 1 the jack and 4 the king.](figures/ring.svg)

*Each card is between the two seats that may hold it, with a solid line to the one that does. White seats are one team, grey
ones the other. Both deals fit all twelve asks. Every seat holds another card in the second, so every player can tell the two
apart, and the table cannot.* (Drawn from the saved game by `scripts/drawings.py`,
[languages/tikz](../languages/tikz/README.md).)

**Facts alone.** Seven sets have been called. The low spades and the high hearts are left, and after 27 asks four
deals are left, in two groups of two. The six hearts lie on a ring of their own and five spades on a smaller
one. Cards of both sets together would give a way round in smaller steps, but the facts say that every seat
has a card of each set it asked in, and that rules those steps out. So everybody knows where every heart is, and
the public view does not. There is no ring in the theorem's sense, since the pairs of both sets together are
not one.

**From the deal** (LG10). The two games above start late. That is how they were found, and it is not needed. The
twelve asks of the ring can be the first twelve of a game, in the first set anybody asks in:

- Everyone asks once or more, so everyone is shown to hold a card of the set. There are six cards, so each
  holds exactly one.
- The misses leave each card two seats, in the same ring as above.

So everybody knows where the whole set is, and knows that everybody does. To the public view there are still two
ways, and the other 48 cards may be with anyone. `test_common.py` plays it in the game of seed 0, where the asks are
legal from the first turn. **It holds whatever else is open.** A seat with the same hand in two deals has the same
cards of this set in both. So when one set's cards fall into groups, all the deals do.

It is not a ring in the theorem's sense, since other cards are in doubt. It takes the facts: without them a player
might hold two of the set, or none.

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

**One kind of split was looked for in every position** (LG10), those not looked at above included. Where what is known
fixes how many of a set's cards each seat holds, the groups of that set alone are quick to list, and exact
(`counted_set`). Of the 15,192 positions 1,993 have such a set still in doubt, and none is split by one.
`scripts/common.py --sets` counts them in a minute. Other kinds of split would still be missed in the large positions.

**The first two games of §4 had to be looked for.** A search that chose each ask to leave as few seats as it could for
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

For the check of one set by itself (§5), a test compares it with every deal of random positions, and another plays the
game from the deal. A mistake in what counts as known, and one in the sum of the counts, are both caught.

## 8. The smallest games (LG10)

How small can a game be and still split? Alloy looks through every example up to a size, and says when there is none.
[`languages/alloy/split.als`](../languages/alloy/split.als) says what a deal, an ask and a split are. It uses neither
the theorem nor the Python. The answers in the first two rows were worked out by hand before it was run.

| Two teams | The smallest that splits | Smaller |
| --- | --- | --- |
| Four players | one set of 4 cards, one each, and 4 asks | none |
| Six players | one set of 6 cards, one each, and 12 asks | none |
| Four players, a split that is no ring | two sets of 4 cards, two each, and 4 asks | none |

**The game for four.** Seats 0 and 1 play 2 and 3. Seat 0 asks 2 for a card, 2 asks 1 for another, 1 asks 3 for the
third and 3 asks 0 for the last. All miss. Each card is left with two seats, and the four pairs are a ring. Two
deals are left, and nobody holds the same card in both.

**With a second set beside it** the same four asks do the same: 48 deals are left, in two groups of 24. Everybody
knows the first set, and nobody more than their own cards of the second. That is the game from the deal of §4 in small.

**Why nothing smaller does.**

- *Fewer cards than players never split,* whatever the table was told. In deals that are not joined every seat holds
  a different hand of the same size, so every seat gives a card up and gets another.
- *Fewer asks do not either.* A miss rules out two seats at most. With one card each, every card has to lose all
  seats but two, which takes 4 asks for four players and 12 for six. Alloy finds none with fewer, hits included. For
  six players that was asked for one set of six.
- *A split that is no ring needs two sets.* With one set, an asker's card of it is no news, so there are no facts,
  and the theorem leaves only rings. Two sets of 2 or 3, three of 2 and four of 2 were tried in full, from every way
  to share out the cards, and none splits otherwise.

**Positions, with no game behind them.** With as many cards as seats, facts change nothing. One card more is enough
for a split that is no ring: Alloy has examples for three and four seats. So the seven cards of §3 are the fewest for
six.

**How it was done.** Alloy answers all but one of 61 questions by itself. For "fewer than twelve asks" it writes the
question as one large formula, and CaDiCaL shows in 18 minutes that nothing satisfies it. For the third row of the
table Alloy was too slow to search. [`languages/rust/splits`](../languages/rust/README.md) tries every way such a
game can go, and Alloy confirms one of the games it finds, with hands of 4, 2, 1 and 1.

**Checks.**

- Alloy and `fish_research.common` judge the same 300 made-up positions, 24 of them split, and agree on all.
- The games are played in the engine for miniatures (GT2) on every deal of their size, and leave the same groups.
- The Rust search finds the 4 asks of the first row too, without having been told.
- Six mistakes were planted in copies of the model: a deal left out, a miss that says nothing about the asker, deals
  joined in one step only, one seat never compared, one's own team asked, and the fact that an asker holds a card of
  the set dropped. All six are noticed.

## 9. The fewest asks (LG25)

How soon can full-size Fish split, if all six players work towards it and see every hand? Two ways are known. Both
take twelve asks. That nothing takes fewer is proved for the first way only.

**Early, in one set.** This is the game from the deal of §4. It needs a set of which every hand is dealt one card, and
17.2% of deals have one (seeds 0 to 19,999). Then twelve asks always do, whoever begins, and no fewer do it this way.

- *No fewer.* Each of the six cards has to be ruled out for four seats. A miss does so for two, and is about one
  card. A planner, Fast Downward, finds a plan of twelve for seed 0 and proves it the shortest.
- *Always.* Those deals differ in names only: the seats of a team, the two teams, and the six cards. So the one plan
  was carried over by name to 100 deals with each of the six seats to begin. All 600 are legal in the real engine
  and split at the twelfth ask, and not before.

**Early, there is no other way.** Say some seat may hold no card of a set. From any deal, move its cards of the set
one at a time to where they are in a deal in which it has none. Whoever takes such a card gives back one that nobody
has asked about. No fact is broken, since that seat was never shown to hold a card of the set. Each step leaves four
hands alone, so all the deals are joined, as far as this set goes. While cards can be given back like that one set
does not bear on another, so if no set splits, nothing does. So every seat must be sure to hold a card of some one
set, and it has six. This is for a table with enough cards about that nobody has asked for. It does not hold at the
end of a game.

**Late, in two sets.** Seven sets are called first, which takes no asks, and twelve cards are left. **Each of them
is asked for once.** In one such game eight miss and four are found. Every card that was missed is ruled out for two
seats only, but few cards are left, so the hand sizes and the facts do the rest: each of the eight has two seats
left, and the pairs are a ring of cards of both sets. `test_common.py` plays it.

| Cards still in doubt at the end | Misses and hits | Legal games found |
| --- | --- | --- |
| 4 and 4 | 8 and 4 | 8 |
| 5 and 4 | 9 and 3 | 32 |
| 6 and 4 | 10 and 2 | 1 |
| 6 and 5 | 11 and 1 | 2 |
| 6 and 6, one set dealt one card each | 12 and 0 | 8 |

These were built backwards, from two deals that are to stay apart, and each was then played in the real engine. The
last row is the early way again, at the end of a game: six cards asked for twice. In the other rows no set is dealt
one card each.

**Can eleven do?** Not known. Counting does not rule it out: there are positions at the end of a game that need only
9 misses and 2 hits, or 10 and 1. But the turn goes to whoever was asked, and an asker needs a card of the set. Of
the 64 such positions found, none has a legal run of eleven asks to it. That was a random search, over the last two
sets only. So twelve is the fewest known.

**For a given deal** without a set dealt one each, a planner was asked for any way to a late split. It found one for
8 of the first 10 such deals (all but seeds 3 and 10), after 24 to 40 asks. Those are the first it found, not the
shortest.

**How it was done.** [`languages/pddl`](../languages/pddl/README.md) says the moves as a planner reads them, and
[`languages/rust/endings`](../languages/rust/README.md) looks for the late games. A planner cannot be asked for "a
split", which is about every deal there might have been. It is asked for one shape that is known to split.

**Checks.**

- Every plan and every game above is played in the real engine, and `fish_research.common` finds the split.
- In 40 random games the asks that the PDDL allows, and what it says they show, are the engine's after every ask.
- Seven mistakes were planted, six in the moves or the deal and one in the late goal: a miss that rules out one seat
  only, a turn that does not pass, an ask without a card of the set, an ask of one's own team, a hit that leaves the
  card, two cards that changed places, and asks that need not be possible in the second deal. All are noticed.
- The first try at a late goal was wrong. It asked for a ring, and the engine saw no split: one of the asks could
  not have been made in the ring's other deal, so that deal was already out. Now every ask has to be possible in
  both.

Aumann, R. J. (1976). Agreeing to disagree. *The Annals of Statistics* 4(6): 1236–1239.

## 10. The theorem in Lean (LG7)

[Lean](https://lean-lang.org) is a language for proofs. The computer checks every step, and nothing can be left to the
reader. [languages/lean](../languages/lean/README.md) has the theorem of §2 and its proof, and `scripts/ring_lean.py` has
Lean check them.

**It is proved,** for any number of cards and of seats, resting only on Lean's own three axioms and with no step skipped.

- **The written proof was right.** Lean follows it in the same order, both halves and all four steps. One reason
  had not been said: with three seats or more a card belongs to one pair of neighbours only, which the first half
  uses all the way through.
- **Three seats are not needed.** With two seats a card in doubt is enough to split the deals, since either hand
  gives away the other. Then the ring goes there and back. With one seat no card is in doubt.

**Is it the right sentence?** Lean can check a proof but not what was meant. So the definitions were also run. Programs
that list the deals of a small position are proved to answer what the definitions say, and their answers are the same
as `fish_research.common`'s at 24,562 positions:

| Seats | Positions | Of them split |
| --- | --- | --- |
| 3, every position of up to 5 cards in doubt | 1,343 | 28 |
| 4, every position of up to 4, and random ones of up to 7 cards | 22,822 | 100 |
| 5, random ones | 397 | 25 |

**Eight mistakes were planted** in the definitions, on a copy. Lean refused the proof for all eight. Seven were also
tried on 4,243 small positions:

| Plant | Small positions that differ |
| --- | --- |
| a ring where two neighbours need have no card between them | 3,928 |
| a ring whose cards may be with other seats too | 52 |
| a ring that may come to a seat twice | 1,040 |
| the hand sizes left out of what fits | 4,243 |
| one step: a seat holds as many cards, not the same ones | 34 |
| one step: every seat holds the same cards, not some seat | 1,604 |
| a ring that goes two places on at a time | 28 |
| steps through deals that do not fit | not tried |

A proof that no longer goes through is not a proof that the sentence is false. The small positions show that for the
seven.

**The warm-up** is [dy1.md](dy1.md) §9's claim that when a game locks, exactly one team holds the sets it needs.

**Limits.** This proves the theorem and not the Python, which its tests and Alloy (§8) check. It is without "held at least
one of these" facts, as the theorem is. How many groups a ring makes, and of what size (§2), is not in it.
