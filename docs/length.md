# How long a game takes

A game on the website is a sum of waits. This page builds the distribution of that sum from how long each
kind of action took in the pilot, and compares it with how long the pilot's games took (F2). It is for
planning and tests no hypothesis.

- **The middle comes out about right**: 23.1 minutes predicted, 24.2 in the pilot.
- **The spread cannot be settled.** The pilot's games differ more than independent waits allow, unless the
  number of turns varies about as much as in B1's games. The pilot report did not record that.
- **Shorter timers would hardly shorten games**, and a shorter turn limit would hand many seats to bots.

It uses only the pilot figures already in this repository, which were collected to plan the study (D144), and
bot games. No main-study game is read.

## 1. The model

A game is cut into parts that follow one another:

| Part | How long |
| --- | --- |
| an ask | one turn wait, up to 60 s (R.8.4) |
| a call | one press wait, the 1-second window (R.8.3), and one assignment, up to 30 s (R.4.3) |
| the choice after a call, except the last (R.7.2) | the longest of three votes, up to 15 s (R.5.2) |

A press ends the turn's wait and is timed from the same moment, so the two are not added. Every wait is
drawn on its own from the pilot's percentiles for its kind, read as the website's bots read them (R.8.8).

**How many.** The pilot's 17 finished games had 1,895 timed turns, 141 timed assignments, and 375 timed choices
and votes. A game's last call has no choice, so 141 calls leave at most 124 choices, which is at most 372
votes. The fewest calls that fit are 142, one of whose assignments ran out of time, with a vote after
every one that had a choice. So the model has 111.5 turns and 8.35 calls a game, and every choice is a
vote. A vote follows a call only when the other team scored the set (R.5.2), so nearly all of the pilot's
calls were wrong: at least 120 of at most 153.

**How much the number of turns varies** was not recorded, so there are three versions: not at all, as in a
Poisson distribution (standard deviation 10.6), and as much for its size as in 200 games between six
full-memory B1s (18.6).

## 2. The calculation

`fish_research.length`. The distribution of a sum of independent waits is a convolution, which Fourier
transforms turn into a product. If φ is the transform of one turn's wait, n turns give φⁿ, and a random
number of turns the average of φⁿ over n. Calls work the same way, and the parts multiply:

> Σₙ P(n turns) φ_turnⁿ · Σₖ P(k calls) (φ_press · φ_window · φ_assignment)ᵏ · φ_voteᵏ⁻¹

Times sit on a grid of 0.05 s. A wait between two grid points is split between them so that its average is
kept, so the average of the whole game is exact. Halving the grid moves no quantile by more than 0.06 s.

## 3. Against the pilot

The rule was fixed in the F2 Game Length Plan before the prediction was made. The pilot is only 17 games, so
17 games are drawn from the prediction 200,000 times. The middle matches if the pilot's median falls in the
middle 95% of theirs. The spread matches if the width of its middle half does ([length.json](length.json)).

| If the number of turns varies | Median, min | 95% of 17-game medians | Pilot: 24.2 | 95% of 17-game widths | Pilot: 5.4 |
| --- | --- | --- | --- | --- | --- |
| not at all | 23.1 | 22.2 to 24.0 | misses | 0.9 to 2.9 | misses |
| Poisson | 23.1 | 21.7 to 24.5 | matches | 1.4 to 4.7 | misses |
| as in B1's games | 23.1 | 20.9 to 25.2 | matches | 2.3 to 7.3 | matches |

- **The middle** was mostly a check that no time is missed or counted twice, since the waits come from the same
  games as the lengths. It passes in the two versions where the number of turns varies, which it surely
  does. The model is still 1.1 minutes short. That is within chance for 17 games; time the model leaves
  out, such as assignments that ran out, would also go that way.
- **The spread** is the case the plan called unsettled. Either the number of turns varies from game to game by
  a sixth or so, as with B1, or whole games run fast or slow. The pilot figures cannot tell these apart.
- **What would settle it** is each game's number of turns beside its length. The main study records both, so F1
  can take it up on the training split after the freeze (T4.5).

## 4. What makes a game long

Turns take 19.3 of the 23.1 minutes, at 10.4 s each on average. So a game with 10% more asks takes about 1.9
minutes longer, and nothing else comes close.

**Shorter limits.** A wait over the new limit is cut to it, and people otherwise play as they did:

| New limit | Average game | Shorter by |
| --- | --- | --- |
| as now | 23.13 min | |
| turn 45 s, from 60 | 23.04 | 6 s |
| turn 30 s | 22.61 | 31 s |
| turn 20 s | 21.48 | 99 s |
| assignment 20 s, from 30 | 23.12 | under 1 s |
| choice 10 s, from 15 | 23.10 | 2 s |

**A shorter turn limit has a cost this table does not show.** A turn that runs out hands the seat to a bot for
the rest of the game (R.8.4), and the game leaves the primary set. In the pilot 0.8% of turns took over 45
seconds and 3.1% over 30. If slow turns fall anywhere, 58% of games would have at least one over 45 seconds,
and 97% one over 30. The pilot had no handover at 60. This is no reason to change a rule, and none changes.

## 5. Limits

- **The waits are taken as independent**, of each other and of the number of turns. That is what section 3 tests.
- **Slow players and slow tables** would widen the spread, and so would players who slow down late in a game.
- **The number of calls is inferred.** With nine in every game, the most there can be, the average is 23.4
  minutes.
- **The pilot was small**: 17 games on three nights, with some of the same people. Its median is itself
  uncertain by about a minute or more either way.

## 6. Checks

`test_length.py` compares single waits with averages worked out by hand; sums of even waits with the
Irwin–Hall formula; a small game with its parts added up by hand; the pilot's model with 200,000 games drawn
wait by wait by separate code; and the 17-game figures with the pilot report's own method.

Nine mistakes were planted on a scratch copy:

| Plant | Caught by |
| --- | --- |
| A vote takes one wait, not the longest of three | the simulation |
| The press is added to the turn it interrupts | the game added up by hand, the simulation and the exact sums |
| The last call is given a choice | the game added up by hand |
| The 1-second window is left out | the game added up by hand |
| A sum too long for the grid wraps round unnoticed | the grid test |
| Percentiles are read as if evenly spaced in time | the single waits and the simulation |
| The limits are ignored | the single waits |
| The longest of three is ignored | the single waits and the simulation |
| Two bot games with the same number of turns count once | a test added after the plant first got through |
