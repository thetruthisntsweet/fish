# Which games and people the results are about

MMA9. The primary results use some of the games played, and some people play far more than
others. This page lists every point at which a game or a person drops out, what counts it, and
what cannot be counted. Everything here is a count: no hand, action, call or result is read, so
the monitoring rule for the locked test sets holds (D141; [corpus.md](corpus.md) §6).

## 1. Every step a game goes through

Each stored game is counted once, at the first step it fails, in this order.

| Step | Leaves here | Why | During collection | At the freeze |
|---|---|---|---|---|
| 1 | still playing | it has no ending yet | `stats`, "playing now" | `left_out` |
| 2 | abandoned: everyone left | bots had replaced every person, so the server ended it (D97) | `stats`, "abandoned", both kinds together | `left_out`, apart |
| 3 | abandoned: server stopped | a restart, or a log that could not be written | as step 2 | `left_out`, apart |
| 4 | another ruleset | test games on staging only | `stats` | `left_out` |
| 5 | outside collection | started before 13 December or after 14 February (D138) | `stats` | `left_out` |
| 6 | excluded after a fault | a recorded decision, with its reason (D131) | `stats` | `left_out` |
| 7 | no person played | cannot happen on the website | `stats` | `left_out` |
| 8 | a person withdrew | every game that person played goes, whole | `stats` | `left_out` |
| 9 | a seat without consent | the flags are copied when the game starts | `stats` | `left_out` |
| | **in the corpus** | | | |
| 10 | reached 1,000 asks | completed, but not finished (R.8.2) | `stats`, "finished" | `left_out` |
| 11 | joined as a room | people who chose each other | `stats` | `left_out` |
| 12 | a bot held a seat | a person dropped out, or a turn ran out | `stats`, with why | `left_out` |
| 13 | a yes to note-taking | somebody said they took notes | `stats` | `left_out` |
| | **primary set** | | | |
| | of these, a note answer missing | declined, or never answered; stays in | `stats`, whole corpus | `left_out`, primary games |

The order matters for reading a count. An abandoned game of someone who later withdrew is
counted as abandoned, so step 8 counts the completed games that withdrawals took out: the
number Research Questions TV09 asks for.

**What the weekly check already covers.** `python -m fish_server.stats` counts every reason in
the table, so nothing is being lost while collection runs, and every row it counts is kept for
good. It leaves three gaps:

- its lines for steps 10 to 13 overlap (a room can also hold a yes), so they do not add up to
  the games lost;
- it does not split the losses by training, validation and test set, or by group;
- it does not tell a game everyone left from one the server stopped. The first is people's
  choice and can depend on how the game was going; the second is not.

`python -m fish_server.left_out` fills all three. The live site stays on its opening-night
version during collection, so it runs there only after the last game night
([collection.md](runbooks/collection.md) §7). Its counts must match the frozen export's.

## 2. What is never recorded

- **People who waited and got no table.** The queue is kept in memory, not stored
  ([server.md](server.md)). How many gave up waiting is unknown.
- **People who read the study page and did not sign up.**
- **Why somebody left.** A handover says a person dropped out or a turn ran out, not whether
  they were losing, bored or cut off.
- **Notes nobody admitted to.** The note question is answered by the player, or not at all.

These are limits to report, not faults to fix: recording more would change what participants
were told.

## 3. How unevenly people play

`scripts/participation.py`, on each Monday's copy, prints for both groups:

- how many people have a corpus game and a primary game, the most games by one person, and the
  *effective* number of people, (Σ m)² / Σ m² for m games each;
- how many people are in the corpus but in no primary game;
- the share of their seats that stay in the primary set, for people with 1 game, 2 to 4, and 5
  or more. If these differ, the primary set speaks more for one kind of player.

Group 1 is counted whole, never by split, so the only test set described by itself is the
cohort's, whose counts D147 already allows. `scripts/cohort_counts.py` stays the source for
the margin's projection.

**These counts change nothing by themselves.** They are reported, and no exclusion rule, model
or test is chosen from them.

## 4. One formula for all of it

Leaving games out and letting some people count more are the same thing: weights. For any
weights w on items with values x,

    weighted mean − plain mean = corr(w, x) · sd(x) · cv(w),

exactly. Dropping a share d of the items is the weight 0 or 1, whose cv is √(d / (1 − d)). So a
result moves only if what drops out is related to the result, and by no more than this.

Everything below is simulated or from bot games (`scripts/selection_shift.py`,
[selection.json](selection.json)). No person's game was read.

## 5. How far results could move

**Games left out.** RQ1's gain in bits per card, with a game's spread taken as 0.061, from the
pilot ([mde.md](mde.md) §3; a stand-in, measured on Layer 1's loss). The effect RQ1 is planned
to detect is 0.0140.

| Share left out | Correlation 0.1 | Correlation 0.3 | If the most extreme games all go |
|---|---|---|---|
| 3% | 0.0011 | 0.0032 | 0.0043 |
| 5% | 0.0014 | 0.0042 | 0.0066 |
| 10% | 0.0020 | 0.0061 | 0.0119 |
| 18% | 0.0029 | 0.0086 | 0.0195 |
| 30% | 0.0040 | 0.0120 | 0.0303 |

On 14 December, 1 of 34 ended games was abandoned (3%), and 6 of the 33 corpus games were
outside the primary set (18%).

- **Games that never enter the corpus cannot be checked,** but at 3% even the last column is
  under a third of 0.0140. The runbook's line for abandoned games, 10%, is where that column
  comes close to it.
- **The last column is not a bound on what could happen.** It is the most that can go if gains
  spread evenly round their mean, as in a bell curve, with this spread. Games nobody saw could be
  spread differently.
- **Games in the corpus but outside the primary set could move the result by more than 0.0140,
  and can be checked.** They are stored, and the planned sensitivity runs score them
  ([analysis-config.md](analysis-config.md) §7).

**People who play more.** The planned estimates count every card or action the same, so someone
with thirty games counts about thirty times as much as someone with one. 2,000 simulated
cohorts for each row, 45 people and 150 games ([ss1.md](ss1.md)'s generator, player share 0.1).
"Link" is the correlation between how much people play and how much their play gives away.

| Spread of play | Link | RQ1, planned | RQ1, by person | RQ2, planned | RQ2, by person |
|---|---|---|---|---|---|
| 1.0 | 0 | 0.0000 | −0.0002 | 0.0000 | 0.0000 |
| 1.0 | 0.3 | 0.0077 | −0.0007 | 0.0042 | 0.0002 |
| 1.0 | 0.6 | 0.0155 | −0.0008 | 0.0083 | 0.0003 |
| 1.5 | 0.3 | 0.0101 | 0.0002 | 0.0055 | 0.0006 |
| 1.5 | 0.6 | 0.0204 | 0.0009 | 0.0110 | 0.0012 |

Each figure is how far the estimate sits from the average person who might play.

- **The two weightings answer different questions.** The planned one is about the play that
  happened. The other is about the average person. Neither is wrong, and with no link they agree.
- **Weighing each of a person's games by one over their number of games** removes nearly all of
  the shift. It costs almost nothing: its spread was at most 5% wider than the planned estimate's.
- RQ2's column is mean leakage. The choice gain is also a ratio over actions, so the same
  formula covers it, but its size was not simulated.

## 6. H1b: does the gain grow during a game?

H1b compares the gain with 18 or fewer cards in play against 37 or more. Three things to know
before reading a rise as people playing differently.

**Asking at random is enough.** 240 games between careful players who pick every ask evenly
among the legal ones ([placebo.md](placebo.md) §7), and what a perfect model of them gains over
B2, in bits per card:

| Cards in play | Gain | 95% interval | B2's loss |
|---|---|---|---|
| 54 to 37 | 0.216 | 0.205 to 0.227 | 1.486 |
| 36 to 19 | 0.556 | 0.513 to 0.598 | 0.855 |
| 18 to 0 | 0.629 | 0.512 to 0.719 | 0.814 |

The rise is **0.413** (0.296 to 0.502). These players never change how they play. Evidence
simply adds up: every ask says a little more about the cards still hidden. That is what H1b
says ("because more actions have been observed"), so H1b stays true and testable. But a rise
does not show that people signal more, or play better, as a game goes on.

**Some games never get there.** A game ends at five sets (R.7.1), so 5–0 stops with 24 cards in
play and 5–1 with the call that leaves 18. In 200 games each, the late stage was reached by 81% of
the random askers' games, 76% of B1's and 79% of B2's. Late results are about closer games.
Here that hardly mattered: over the same games only, the rise is 0.409 instead of 0.413. With
people it could matter more.

**Few late cards are scored.** They are 3% of all the cards scored in B1 and B2 games, and 0.09%
for the random askers, where 12% of games have any. The late figure in the table rests on 29
games. In people's games H1b will rest on few cards, and on sampled positions (one
seat at every 25th event) the reference would have almost none.

## 7. What is reported (D167)

- **Who the results describe:** the eligible games people played, by volunteers who signed up. Not all Fish
  players, and not the games left out.
- **With every result:** §1's counts, §3's spread of play, and the planned sensitivity runs.
- **Beside RQ1's gain and the choice gain:** the same gain with each person counting about the same. If the
  two differ, the paper says that people who play more give away more, or less, than others.
- **Beside H1b:** the random-asking reference's rise, B3's rise less it, and H1b over only the games that
  reach the late stage. A rise no larger than the reference's is described as evidence adding up, and no
  rise is described as people changing how they play. B2's loss at each stage is shown with it, since no gain
  can exceed it (D168; [budget.md](budget.md) §4).
- **After the freeze, before the test sets are opened:** the link between playing more and giving more away,
  measured on the training split and put into §4's formula.

The exact rules are in [analysis-config.md](analysis-config.md) §7.

## 8. What this does not cover

- The sizes in §5 are settings, not measurements. The real spread of play is counted on every
  Monday's copy (§3). The real link between playing more and giving more away cannot be known
  before the freeze (§7).
- The formula gives the size of a shift, not its direction.
- §6 has bots. How many of people's games reach the late stage is not counted here.
