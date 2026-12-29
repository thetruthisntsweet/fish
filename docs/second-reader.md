# The rules, as a second reader wrote them (LG11)

Anyone who wants to check the results, or to build an agent, has to be able to play Fish from the ruleset. Can they? A
second reader wrote the rules as a program, in another language, from two pages: [rules.md](rules.md) and
[determinism.md](determinism.md). Then the program and the real engine played the same games.

**The short answer.** Yes. The two allow the same moves in every game compared. But the reader had to guess 43 times.
It guessed well, and the pages now say most of what it had to guess (D177). No rule changed, and no fault was found in
the engine.

## 1. The reader

**Who.** An AI assistant, started new for this, with a folder that held only the two pages and four of the frozen
vector files. It is the same kind of assistant that wrote much of the engine, without any memory of having done so. It
says that it looked at nothing else. No record of its commands could be found to check that against.

**What it wrote.** 333 lines of Haskell that read like the rules, with the number of the rule beside each part
([Fish.hs](../languages/haskell/Fish.hs)), and [its guesses](../languages/haskell/guesses.md), each with how sure it
was. Both were finished before the first comparison and have not been changed since. **The pages have:** the guesses
are about the pages as they were on 28 December 2026.

## 2. The comparison

After every action, the two have to agree on who holds each card, whose turn it is, the score, the stage, the counts
and the result. They also have to agree on **everything that every seat may do**, and the reader has to refuse
moves that the engine does not allow. For the website, what a seat may do is asked of the server's own table.

| Games | Actions | Moves allowed, agreed | Moves refused, agreed | Differences in play |
| --- | --- | --- | --- | --- |
| The 8 golden games | 5,082 | 150,292 | 11,012 | 0 |
| 465 games by made-up players on the real server | 41,172 | 4,454,057 | 104,579 | 0 |
| 2,600 random games as in the environment, 2,600 as on the website | 5,845,835 | 226,779,244 | 12,648,792 | 0 |

A move counts once for each position in which it is allowed. Six in every 26 of the random games are
steered to where chance seldom goes. The random games include 861 with run-out, 857 that reach 1,000 asks, and 396 in
which the last of those asks also takes a team's last card. No person's game was used.

**Two things are written down differently,** and no play depends on either. Between a call and its choice the engine says
that nobody has the turn, where the reader kept the player before. And the engine records a window's opening and
closing as actions, where the reader took them to happen by themselves. determinism.md now says both.

## 3. Would it notice?

Ten mistakes were planted, one at a time, in a copy of the engine. The comparison was then run on the golden games and
on 40 numbers of random games.

| Mistake | Golden games | Random games | The engine's own tests |
| --- | --- | --- | --- |
| An ask for a card whose set the asker does not hold | noticed | noticed | noticed |
| An ask of a player with no cards | noticed | noticed | noticed |
| The turn kept after a failed ask | noticed | noticed | noticed |
| A wrong call scored for the caller | noticed | noticed | noticed |
| Priority that starts with the other team | noticed | noticed | noticed |
| A tie broken among all who can be chosen, not only the tied | **not noticed** | noticed | noticed |
| A choice that may go to a player without cards | noticed | noticed | noticed |
| Run-out that starts one call late | noticed | noticed | noticed |
| A game that ends at six sets | noticed | noticed | noticed |
| A game that stops at 1,001 asks | **not noticed** | noticed | noticed |

The golden games cannot show two of them. None reaches 1,000 asks. And with three votes a tie is always among all
three players, unless time runs out on a vote, which happens only on the website.

## 4. The 43 guesses

**40 are what the engine and the site do. Three are not** (1, 2 and 30), and those are the two ways of writing things
down in §2. A right guess can still mean that the page is short of a sentence.

| The page left open | Guesses | Now said in |
| --- | --- | --- |
| How windows open and close in the environment, and in what order seats answer | 1, 2, 3 | determinism.md §8 |
| Whether a player may declare twice | 4 | R.4.3 |
| Whether anybody passes on the website | 5 | R.8.3 |
| "After every event", though none opens between a call and its choice | 9 | R.4.2, R.8.1 |
| Whether a window opens before run-out | 14 | R.6.2 |
| Whether a run-out caller may have no cards, and has the turn | 15, 18 | R.6.1, R.6.2, R.9 |
| How long a run-out caller has to name a set | 21 | R.6.2 |
| Whether there is a choice when only one player can be chosen | 22 | R.5.1 |
| When a vote ends, and whether a vote can be changed | 23, 24 | R.5.2 |
| Who wins a vote, and who may be voted for | 25, 26 | R.5.2 |
| Whether a caller without cards chooses | 27 | R.5.2 |
| Whose turn it is between a call and its choice | 30 | determinism.md §8, §10 |
| Whether a turn that runs out is an action | 31 | determinism.md §8 |
| What the 1,000th ask does, also when it empties a team | 32, 33 | R.8.2 |

The other guesses follow from the text when it is read closely, or were things the reader was all but sure of, and the
pages are left as they are there. The reader also could not write the action records or the state hash, since the pages
did not list their fields. determinism.md §8 lists them now, and counts 222 frozen values where it said 223.

## 5. Limits

- **One more reader, not many.** People may trip over other things. The clearer sentences have not been tried on
  another new reader.
- **The rules of the game, not the website.** What players see and when, late messages, bots and connections are left to
  [server-model.md](server-model.md) and [crowd.md](crowd.md).
- **Too long for an appendix of a page or two.** At 333 lines, `Fish.hs` suits a supplement to the paper.
- **Agreement can be shared error.** Had the text said something it did not mean, both programs would follow it.

How to run it is in [languages/haskell](../languages/haskell/README.md).
