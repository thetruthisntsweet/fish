# How big Fish is

The size of Fish beside poker, bridge and Hanabi, and why it cannot be solved exactly (CC2, D170). The
deals are counted exactly. What can happen after the deal is too much to count, so it is given between a
proved lower and a proved upper bound. The code is `fish_research.size`.

## 1. The table

| Game | Deals | Deals that fit what one seat sees at the start | Information sets | Actions at a decision |
| --- | --- | --- | --- | --- |
| Limit hold'em, two players | 1.6 × 10⁶ † | 1,225 † | 3.2 × 10¹⁴ [1] | at most 3 |
| No-limit hold'em, two players, 200-blind stacks | 1.6 × 10⁶ † | 1,225 † | 6.4 × 10¹⁶¹ [1] | one for each bet size |
| Bridge | 5.4 × 10²⁸ † | 8.4 × 10¹⁶ † | none found; about 10⁴⁷ auctions [2] † | at most 36 in the auction |
| Hanabi | 1.2 × 10⁵⁶ orders of the deck † | | none found | |
| **Fish, a game of 104 asks** | **1.0 × 10³⁸** | **1.9 × 10²⁸** | **10²⁶⁴ to 10³⁰⁷** | **about 51 asks, and the calls** |
| **Fish, up to its 1,000 asks** | **1.0 × 10³⁸** | **1.9 × 10²⁸** | **10²⁰⁸⁴ to 10²²¹⁴** | |

† Worked out here from the rules of the game: C(52,2) · C(50,2) and C(50,2) for hold'em's two hands, before
any shared card; 52! / (13!)⁴ and 39! / (13!)³ for bridge; (4 · 22³⁵ − 1) / 3 auctions; 50! / 48⁵ orders
of a Hanabi deck whose copies are not told apart. 104 asks is the average game between six B2s (§5).

**How to read it.**

- **The third column compares best.** It is what a player does not know when play starts, and does not depend
  on how long a game may run. A Fish player faces 10¹¹ times as many deals as a bridge player.
- **Information sets depend on the length of a game.** Fish has no short natural end: only R.8.2's limit
  stops a game in which every ask misses. The figure for the whole game is mostly that limit, so the
  figure for a game of ordinary length stands beside it.
- **Sources do not all count the same thing.** Johanson [1] counts an information set only for the player who
  acts. In the environment every seat is asked after every event whether to declare (R.4.2), so here every
  seat has one. That is at most a factor of six.
- **Two games have no published figure that we found.** Tian, Gong and Jiang [2] call listing bridge's
  information sets computationally prohibitive, and count its auctions; the play of the cards is on top.
  The Hanabi Challenge [3] gives no count of states, deals or information sets.

## 2. What is counted

| | Fish |
| --- | --- |
| Deals | 54! / (9!)⁶ = 101,097,362,223,624,462,291,180,422,369,532,000,000, which is 2¹²⁶·² |
| Hands one seat can be dealt | C(54, 9) = 5,317,936,260 |
| Deals that fit one seat's hand | 45! / (9!)⁵ ≈ 1.9 × 10²⁸ |
| Positions: who holds what, who scored which set, whose turn | 10³⁸·⁷ to 10⁴²·⁸ |

- **A public history** is the first turn player and the events everyone has seen (R.4.2): asks with their
  answers, calls with their assignments and true holders, and after-call choices.
- **An information set** is a seat, the hand it was dealt and a public history it could have seen.
- **A game state** is a deal and a public history: what someone who saw every hand would count. It is how
  poker's states are counted [1].

Left out are response times, the order of priority, and what only one seat knows it did: its votes and its
declarations that lost on priority. Counting those would make the numbers larger, never smaller.

## 3. The upper bound

**An ask.** The turn player holds cards of j of the sets in play, at least one of each. Those sets have 6j
cards and it holds at least j of them, so it lacks at most 5j, and it may ask any of three opponents. With s
sets in play it has at most 3 · 5s = 15s asks: **135 with all nine**. The deal and the past fix the answer.

**A call.** A caller, one of the s sets, and one of 3⁶ = 729 assignments: 6 · s · 729. The deal fixes the
holders. A choice of at most three seats follows.

So one deal and one first turn player lead to at most U(n) public histories of n asks, where U adds up the
products of these numbers over every way to place up to nine calls among the asks. A public history comes
from at least one deal, so

> public histories of n asks ≤ 6 · 54!/(9!)⁶ · U(n).

The same bounds the game states. A seat's hand and what it has seen also come from at least one deal, so
the information sets of all six seats are at most six times as many. ∎

## 4. The lower bound

**Deal every player one card of each set.** There are nine sets of six cards and six players with nine cards
each, so this can be done, in (6!)⁹ ways. Then, with s sets in play:

- **The turn player has all 15s asks**, and 12s of them miss, since each opponent holds just one of the five
  cards it lacks in each set. A miss moves no card.
- **Every call is wrong**, since no team holds more than three cards of a set. The set scores for the other
  team, its cards leave play, and everyone still holds one card of each set left. So all 6 · s · 729 calls
  are open, and all three seats can be chosen after each.

Nothing about the shape ever changes, so the players can go on missing and calling until one team has five
sets or R.8.2's limit is reached. Every such sequence is a different public history. Their number L(n)
follows by multiplying, keeping the score, and with any of six first turn players

> public histories of n asks ≥ 6 · L(n) ≥ 6 · 108ⁿ.

For information sets, a seat's hand can be any of the 6⁹ hands with one card of each set, which gives
6 · 6⁹ times as many. For game states, any of the (6!)⁹ deals. ∎

**How close they are.** In a long game each further ask multiplies the histories by 108 to 135. The bounds
then differ by the number of deals, 10³⁸, and by a factor of 1.25 for each ask.

Every lower figure here is rounded down and every upper one up.

| Asks in the game | Public histories | Information sets |
| --- | --- | --- |
| 38 (six B0s, on average) | 10¹²² to 10¹⁶⁶ | 10¹³⁰ to 10¹⁶⁷ |
| 104 (six B2s) | 10²⁵⁶ to 10³⁰⁷ | 10²⁶⁴ to 10³⁰⁷ |
| 128 (six B1s) | 10³⁰⁵ to 10³⁵⁸ | 10³¹³ to 10³⁵⁹ |
| every game of up to 1,000 | 10²⁰⁷⁶ to 10²²¹³ | 10²⁰⁸⁴ to 10²²¹⁴ |

The whole game has 10²¹⁰² to 10²²¹³ game states. For comparison, 200-blind no-limit hold'em has
6.3 × 10¹⁶⁴ [1].

## 5. Choices in play

`scripts/branching.py` counts the legal actions at every decision of 600 bot games, the first 200 of three
parts of the synthetic set ([synthetic.md](synthetic.md) §2). Intervals are 95% bootstraps over games
([branching.json](branching.json)).

| | B0 | B1 | B2 |
| --- | --- | --- | --- |
| Asks a game | 38.0 (36.0 to 40.0) | 127.8 (124.8 to 130.8) | 104.1 (102.1 to 106.1) |
| Legal asks at a turn, mean | 51 | 53 | 51 |
| the middle 90% of turns | 10 to 99 | 12 to 96 | 12 to 96 |
| the most | 135 | 135 | 135 |
| Windows' decisions a game, all six seats | 273 | 808 | 667 |

- **The upper bound's 135 is reached** in all three kinds of game, not only at the deal of §4.
- **The number of legal asks falls as sets leave play**, from about 80 with nine sets to about 5 with one.
- **Calls are on top**: 729 for each set in play, though almost all are plainly wrong.

People's games are not in this. Their legal asks can be counted the same way after the freeze.

## 6. Why an exact solution needs a miniature

An equilibrium says what to do at every information set. Heads-up limit hold'em, with 3.2 × 10¹⁴ of them, was
called the first nontrivial imperfect-information game played competitively by people to be solved, and that
was *essentially* solved, not exactly [4].

- **Fish is out of reach by a factor no computer will make up**: at least 10²⁶⁴ information sets for games as
  long as B2's.
- **Its symmetry does not rescue it.** Relabelling the cards and seats ([symmetry.md](symmetry.md)) puts at
  most (6!)⁹ · 9! · 18 ≈ 10³²·⁵ information sets together, which leaves more than 10²³². The
  deals alone come in 3,649,001,050,033 kinds ([symmetry.md](symmetry.md) §8).
- **It is also a harder kind of game.** Hold'em is two players; Fish is two teams whose members cannot
  confer ([framing.md](framing.md) §2), so methods for two players do not carry over directly.

So any exact answer about signalling has to come from a much smaller Fish, which is what goal GT2 did
([miniature.md](miniature.md)).
The same bounds say how small. For four seats in two teams of two, with two sets of four cards (2,520 deals):

| Asks before the game stops | Public histories | Information sets |
| --- | --- | --- |
| 2 | 10⁵·⁹ to 10¹⁰·⁰ | 10⁷·⁷ to 10¹⁰·⁶ |
| 4 | 10⁷·⁸ to 10¹²·³ | 10⁹·⁶ to 10¹²·⁹ |
| 8 | 10¹¹·⁵ to 10¹⁶·⁷ | 10¹³·³ to 10¹⁷·³ |

Even that game needs a limit of a few asks, or fewer ways to call, before every plan could be listed.

## 7. Checks

`test_size.py` lists five small games whole with a second engine written for any number of seats, sets and
cards: every deal, position, public history, information set and game state lies within the bounds, and from
the even deal the histories of misses number exactly L(n). In the real engine, that deal gives 135 asks and
108 misses, keeps its shape through nine wrong calls, and allows 1,000 misses in a row. The branching script's
counts equal the engine's own lists of legal actions on 12 games.

Ten mistakes were planted in the bounds on a scratch copy. Nine were caught. The tenth, forgetting which team
scored each set when counting positions, was not, because that upper bound is loose; a test that lists
every way to fill in a position was added, and catches it.

## References

1. Johanson, M. (2013). *Measuring the Size of Large No-Limit Poker Games*. Technical Report TR13-01,
   Department of Computing Science, University of Alberta. arXiv:1302.7008. Tables 3 and 6, counts before
   suits are merged.
2. Tian, Y., Gong, Q. and Jiang, T. (2020). Joint policy search for multi-agent collaboration with imperfect
   information. *Advances in Neural Information Processing Systems* 33. arXiv:2008.06495. Footnote 2.
3. Bard, N., Foerster, J. N., Chandar, S., et al. (2020). The Hanabi challenge: a new frontier for AI
   research. *Artificial Intelligence* 280: 103216. arXiv:1902.00506.
4. Bowling, M., Burch, N., Johanson, M. and Tammelin, O. (2015). Heads-up limit hold'em poker is solved.
   *Science* 347(6218): 145–149.
