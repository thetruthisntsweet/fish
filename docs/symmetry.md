# Symmetry

Which relabellings of cards and seats the rules cannot tell apart, how exactly each holds,
and where the baselines are not symmetric (A1, D152). The relabellings are
`fish_rules.symmetry`: `CardMap`, `SeatMap` and the 18 `SEAT_MAPS`, each with `identity`,
`compose`, `inverse` and `map`, which relabels any card, seat, team, action, record, state,
view, Layer 1 constraints or deduction, and action numbers (`map_index`). A3's canonical forms
and relabelled training build on it, which is why it is in the library and not the tests.

## 1. The two groups

**Card maps.** Cards are numbered 6 × set + position (determinism.md §6). A card map shuffles
the nine sets, π, and the six positions within each set, ρ_s, sending card 6s + i to
6π(s) + ρ_s(i). These form the wreath product S₆ ≀ S₉, of order (6!)⁹ × 9! ≈ 1.89 × 10³¹. The
rules only ever ask which set a card is in and who holds it (R.3.2, R.4.1, R.4.4, R.4.6); no
rule names a rank, a suit or the 9th set; and after the deal the seeded draws pick only seats.
So for a fixed seed every card map is an exact symmetry of every step. The deal is the one
exception: a relabelled deal is not the deal of a known seed, so the tests start from
relabelled states, and the deal's own uniformity is test_rng.py's. Reversing the ranks
inside sets 0 to 7 (GT5) is one card map, tested by name.

**Seat maps.** A seat map must keep teams together (R.1.1), which leaves 72 of the 720. Call
priority moves to the next teammate clockwise (R.8.1), the permutation σ = (0 1 2)(3 4 5),
and a map that does not commute with σ turns some priority order into one the draws never
give. The maps that commute with σ are a rotation of each team's seats, chosen separately
(3 × 3), optionally followed by the team swap s ↦ s + 3 (× 2): the wreath product
ℤ₃ ≀ ℤ₂ = (ℤ₃ × ℤ₃) ⋊ ℤ₂, of order 18, the centraliser of σ. `SEAT_MAPS` lists them, and a
test derives them again from σ. Seat maps are symmetries only over seeds: for a fixed seed
`priority_order(seed, w)` is one order, and its image is a different order the seed does not
give.

The 18 are symmetries of the rules, not necessarily of how people play: people may favour the
first-listed opponent, or aces. So relabelled copies of human games are training data for B3
only after their own check: card copies if A2 finds play close to invariant under the whole
card group (copies that shuffle whole sets if only across sets), seat copies after a check A2
as written does not cover.

## 2. What holds, and how exactly

| Object | Card maps | Seat maps |
|---|---|---|
| A step of the engine | exact, every step | exact, except a window closing with two or more declarations, an ask or assignment that starts or continues run-out, and a tied vote or choice timeout (§3) |
| The engine around each draw | exact | exact, with the draw's outcome injected (§3) |
| Legal actions, views, stale presses (R.8.7) | exact | exact |
| A whole game | exact, from a relabelled start | equally likely as its image, over random seeds (§4) |
| Layer 1: constraints, possible holders, anchor | exact | exact |
| Layer 1's example deal | fits the relabelled constraints; need not be the one Layer 1 finds | same |
| B0 | equivariant in distribution | equivariant in distribution |
| B1's building blocks, its set of best options, `would_call`'s | exact | exact |
| B1's choice | exact where the best option is unique; in distribution through its uniform tie-break | same |
| B1 assigning a set it cannot fully place | not equivariant | not equivariant |

## 3. The seeded draws

Seat maps need a different kind of test: not "these two runs match" but "these two outcomes
are equally likely". Each draw is a small finite choice, so the tests list every outcome.

- **Priority** (R.8.1): three draws on stream `priority`, indexed by the window's number:
  `below(2)` for the team that goes first, `below(3)` for each team's start. The 18 outcomes
  give 18 distinct orders, and every seat map sends that set to itself.
- **The run-out caller** (R.6.2): the first of its team in that window's priority order, so
  the caller from order o for team t, relabelled, is the caller from the relabelled order for
  the relabelled team.
- **The seed's choice** (R.5.2): uniform over the tied seats, or the eligible seats when no
  choice is made; uniform over a relabelled set is the relabelled uniform choice for any
  bijection. The first player (`below(6)`) is the same.
- **The negative case**: of the 720 seat maps, the 648 that split a team fail the team check
  and the other 54 team-preserving maps, every reflection among them, fail the priority check.
  Only the 18 pass.

The laws say nothing about the code that uses an outcome: which declarations a closing window
discards, how a tied vote is settled, who calls in run-out. So the tests also fix every draw
(patching `fish_rules.engine.priority_order`, `runout_caller` and `tiebreak_seat`) and check,
for each of the 18 orders and each seat the seed could choose, that stepping the relabelled
state with the relabelled outcome gives the relabelled next state. Which steps a draw decides
is itself tested: the list in the table above holds exactly when the step's records show a
draw.

`below` is exact (determinism.md §3), so each outcome of `below(n)` has probability exactly
1/n given uniform 64-bit output. The argument below also treats the seeded streams as
independent, uniform 64-bit sources. That is a modelling assumption, not something
determinism.md guarantees (it guarantees only that a draw in one place never shifts another),
and the tests do not test SplitMix64 itself.

## 4. Why a history and its image are equally likely

Take a history to be the sequence of states, one per event: the record with the order of a
window's answers and a vote's ballots forgotten, since the environment asks those seats in
ascending order and a relabelled record would ask them in another. Let τ be one of the 18, and
the policy seat-equivariant in distribution: from the relabelled view it plays the relabelled
action with the same probability. Then P(τh) = P(h) for every history h, by induction over
the steps.

The start: the deal is uniform and τ permutes the six hands, and τ permutes the six equally
likely first players. A step: the policy acts on its view, and the view of τS from τ(s) is τ
of the view of S from s (§2), so the relabelled action is played with the same probability;
the action numbers it answers with correspond one to one through `decode` and `encode`. The
engine then either takes the step with no draw, and the relabelled step is exact (§2), or
makes one draw, whose outcome and its image are equally likely (§3) and the code around which
relabels exactly (§3). The draws are indexed by counters that carry no labels (the window's
number, the call's event number), so a relabelled game reads the same streams at the same
indices, and no stream index is read in two places. A bot's draws come from its seat's own
generator, which τ maps one to one, so each is still a fresh uniform draw. The environment
adds nothing: it opens a window after every event and closes it when all six have answered,
and its only use of seat numbers is the ascending order the definition of a history sets
aside. So each step multiplies P(h) and P(τh) by the same probability.

B0 is seat-equivariant in distribution: outside windows it chooses uniformly among its legal
actions, and in a window it passes, declaring a uniformly chosen set 1 time in 100. So under
B0, any statistic of one seat is the same for all six, since the 18 maps reach every seat
from every other.

**The empirical check.** `test_symmetry_b0.py` plays 3,000 B0 games and tests the first
caller's seat and the winning team for uniformity by chi-square at 0.001. It is marked
`statistical`, left out of the default run, and run nightly (`pytest -m statistical`). On
seeds 0 to 2,999 the first callers were 495, 465, 467, 527, 524 and 522 (p = 0.14), and the
winners 1,511 and 1,489 (p = 0.69). A pass only fails to reject: the exact checks are the
proof.

## 5. B1

B1 (b1-v1) is frozen, so where it is not symmetric is a finding to state.

- **Its tie-break** draws a position in a list in action-number order, and action numbers
  depend on card numbers and on seats relative to the actor (an ask is 54 × opponent index +
  card). With the same generator, a relabelled B1 can pick a different, equally good action.
  Its draw is uniform, so this is equivariant in distribution. Pinned: game 0, B1 against
  B0, B1's 21st decision, under a rotation of the opponents.
- **A set it cannot fully place**: B1 takes each unknown card's holder from Layer 1's example
  deal, then the lowest-numbered teammate who may hold it. Neither relabels and nothing is
  drawn, so this is a fixed bias, not equivariant even over seeds. Pinned: game 0, B1's
  first decision, set 3, under a rotation of B1's team.

Everywhere else B1 is exact: its building blocks, the set of options it chooses among, and,
where that option is unique and it is not guessing, its choice for any generator. The tests
run at full, last-8 and no memory; the website's bots are last-8 (T3.5).

How much play the second finding touches, from `scripts/b1_guesses.py --games 100`
(seeds 0 to 99):

| Matchup | Memory | B1 decisions | Assignments | Guessed | Cards guessed | Guessed, right anyway |
|---|---|---:|---:|---:|---:|---:|
| B1 against B0 | full | 17,991 | 144 | 0 | 0 | 0 |
| B1 against B0 | last-8 | 21,549 | 33 | 0 | 0 | 0 |
| B1 against B0 | none | 21,642 | 1 | 0 | 0 | 0 |
| six B1s | full | 94,030 | 727 | 7 | 15 | 5 |
| six B1s | last-8 | 444,694 | 588 | 10 | 35 | 4 |
| six B1s | none | 699,771 | 277 | 0 | 0 | 0 |

At most about 1 decision in 13,000. In the environment B1 assigns only calls it chose because
Layer 1 proved them, and forced calls (run-out, or a turn with no legal ask). On the website a
bot that takes over a person's seat while that seat's call is being assigned (R.8.4) also
assigns a call it did not choose, so there the share can be higher; these counts cannot show
that.

## 6. The tests

| File | What |
|---|---|
| `fish-rules/tests/test_symmetry.py` | the module: the 18 maps derived, group laws, round trips and composition for every object, each field against its definition |
| `fish-rules/tests/test_symmetry_engine.py` | card maps: legal actions, every step, states, views, stale presses, whole games, correct calls sent to every set |
| `fish-rules/tests/test_symmetry_seats.py` | seat maps: the steps no draw decides, the laws of the draws, the injected outcomes, the negative case |
| `fish-rules/tests/test_symmetry_layer1.py` | Layer 1 under both groups at three memories; the golden games replayed under card maps |
| `fish-agents/tests/test_symmetry_b1.py` | B1 under both groups at three memories; the two findings pinned |
| `fish-agents/tests/test_symmetry_b0.py` | the chi-square check (`statistical`, nightly) |

Positions are random games cut at a drawn step, under environment and website mechanics, with
game (0, 1) also cut in every phase so shrinking never loses the rare ones. Half the cuts run
on to an assignment the caller can get right, or to a step a draw decides, since a uniform
cut rarely lands there. An import-linter contract keeps `fish_rules.symmetry` from reaching
the engine, priority or playout, so the tests cannot pass by calling what they test.

**Planted asymmetries.** Each test was checked against a deliberate bug, on a copy never
merged:

| Plant | Caught by | Shrinks to |
|---|---|---|
| `legal_asks` drops asks for card 13 | card maps' legal actions | the deal |
| a correct call on set 8 scores for the other team | the correct-call test (and views, whole games) | game (0, 0), its first assignment the caller can get right |
| `next_teammate` goes counter-clockwise on team 1 | the 18 orders and the negative case | (no shrinking: fixed checks) |
| a tied vote goes to the lowest seat, not the seed | the injected outcomes | game (0, 0), its first draw, a rotation of team 1 |

Eight mistakes planted in the module itself (fields left unmapped, slots not moved) are
caught by its field-by-field tests; round trips alone missed four of them, since leaving a
field alone is consistent.

## 7. What it gives the others

- **A3**: the groups, their action on every object, and what B3 may train on (§1). Canonical
  forms and Burnside's count build on `CardMap` and `SeatMap`.
- **A2**: the card symmetry people's play is tested against, stated exactly. A seat version
  of A2 would be a new goal.
- **GT5**: the rank reversal within sets 0 to 7, tested by name.
- **T5.3**: the count of consistent deals is invariant and the marginals equivariant under
  both groups; `test_layer2.py` and `test_b2.py` test both with this module ([b2.md](b2.md)).

## 8. The groups in GAP, and the deals that are truly different (LG4)

[GAP](https://www.gap-system.org) is a program for working with groups. Given a few changes of names, it finds
everything they generate. [languages/gap](../languages/gap/README.md) gives it the groups of §1 from the rules
and this page's words, and `scripts/groups.py` compares its answers with the library. What should come out was
written down first.

**The groups are what §1 says.** The card group has 18,869,287,462,827,416,616,960,000,000,000 members, which is
(6!)⁹ × 9!, and is S₆ ≀ S₉. The seat group has 18 and is ℤ₃ ≀ ℤ₂. Of the 72 seat changes that keep the teams
together, 54 fail, and all 27 with a reflection are among them.

**The seat group is all there is.** GAP was given the 18 priority orders as R.8.1 words them, and searched all 720
seat changes for those that turn the list into itself. They are the same 18. It was not told to keep the teams
together: the priority rule already forces that. The list is also the one the engine gives.

**The library agrees.** Its 18 seat maps are the whole group. 300 random card maps are all in GAP's group and
together generate it. Composing and undoing maps gives what GAP gives, on 624 pairs.

**Truly different deals.** Two deals are the same here if a change of names turns one into the other.

| Game | Deals | Cards' names aside | Seats' names aside too |
|---|---:|---:|---:|
| A: 4 seats, one set of 4 | 24 | 1 | 1 |
| B: 4 seats, two sets of 2 | 24 | 3 | 2 |
| C: 4 seats, two sets of 4 | 2,520 | 10 | 5 |
| D: 6 seats, one set of 6 | 720 | 1 | 1 |
| E: 6 seats, two sets of 3 | 720 | 10 | 2 |
| Fish | 54! / (9!)⁶ ≈ 1.01 × 10³⁸ | 65,681,934,479,158 | 3,649,001,050,033 |

For the miniatures GAP wrote out every deal and sorted them into kinds. The seat changes there are a turn of
either team and the swap; allowing every change that keeps the teams together gives the same counts. Fish has too
many deals to write out, so it was counted twice without doing so:

- **GAP** averages, over the whole group, how many deals each change leaves alone (Burnside's lemma).
- **Python** counts tables of how many cards of each set each seat holds, with the sets in any order.

The two agree to the last digit, and on every miniature with the count of deals written out. For the seats Python
averages too, over the 18, so that step is common to both counts for Fish. In the miniatures the written-out deals
check it.

Dividing the deals by the size of the card group gives only about 5 million, far below the 66 million million there
are. That division would be right if every change of names gave a new deal. Most do not: swapping two cards of one
set in the same hand changes nothing.

**What it means for the solver** of the [miniatures](miniature.md). Deals are not what stops it. C is out of its
reach with only 10 kinds of deal, because the work doubles with each of the 28 hands a player might hold, and the
solver already keeps one history of each kind. Folding names helps with whole Fish no more than
[size.md](size.md) says: it is the play after the deal that is too large.

**Nine mistakes were planted** on a copy, and all nine were noticed:

| Plant | Noticed by |
|---|---|
| a seat turn that moves two of a team's three seats | 8 answers, the group's size among them |
| a swap that turns one team's order over | 3 answers. The size is still 18, so the size alone would miss it |
| a card change that moves one card to another set | 4 answers. It generates all 54! shuffles |
| eight sets, not nine | 3 answers |
| one of the library's 18 replaced by one of the 54 | the comparison with the library |
| GAP's average: a round of cards counted only if its seat never moves | every game's count by seats, none a whole number |
| GAP's average: sets that change places taken one at a time | B, C and E |
| Python: only piles that hold every kind of row | A |
| Python: no two sets shared out alike | C |

**Limits.** This checks the groups and not the game: that a change of names leaves each step of the engine the same
is §2 and §3. That the seat group is all there is holds for the priority rule; §3 shows that the other rules do not
make it smaller.
