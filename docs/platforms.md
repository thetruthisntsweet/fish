# Website games and bot games

People play on the website. Bots play in the environment. The two follow the same rules (R.1 to R.7) but
not the same mechanics (R.8). This page lists every difference, and which results it can reach (MMA10).

In short:

- **Most results never compare the two.** H1a and H2a score models on people's own games, so whatever the
  website did, it did to every model alike. H2c is the confirmatory test it can reach (§4).
- **Calling is where they differ most.** In the environment every bot is asked after every event whether
  it wants to call. On the website somebody has to press first, and the game goes on until they do.
- **So "nobody called" means different things.** Among B1s and B2s it means nobody could prove a set.
  Among people it does not. B3 learns the first from its pretraining games and has to unlearn it.
- **For bots the platform hardly matters.** The same bots from the same deals finish as often, take as
  many asks and win as often on both (§5).
- **The same seed does not give the same game** on both, even with the same bots.

## 1. What is the same

One rules engine (`fish_rules.engine`) decides every ask, call and choice on both, and one function
(`fish_rules.view.project`) decides what each seat is shown. So these do not differ: the deal and first
player from a seed, which asks are legal, how a call is scored, what is revealed, the order of priority
within a window, tie-breaks after a call, when a game ends, and the 1,000-ask limit. Players see only
the latest event on both. Neither shows earlier ones again (R.2.2).

## 2. What differs

"Code" is where each was checked.

**Calling**

| | Website (people) | Environment (bots) | Code |
|---|---|---|---|
| When a window opens | when somebody presses Call | after every event, and at the start | `Table.press`; `FishEnv._advance` |
| Who is asked | nobody | all six seats, every time | `acting_seats` |
| How long it lasts | 1 second | until all six have answered | `WINDOW_US` |
| Who gets the call | in practice the first to press; priority decides only within that second | always priority | `_close_window` |
| What others see | that somebody called, then who and which set | who and which set | `PlayerView.window` |
| Calling on one's turn | by pressing, so another player can still win the window | the same, or directly once everyone has passed | `Table.actions` leaves out `Call` |
| A press that comes too late | rejected if a newer event scored the set or moved one of its cards | cannot happen | `press_is_stale` |
| An ask sent while a window is open | thrown away; only the sender is told, and only the log keeps it | cannot happen | `Table.act` |

**Time**

| | Website | Environment | Code |
|---|---|---|---|
| A turn | 60 seconds, then a bot takes the seat | no limit | `TURN_US` |
| Assigning a call | 30 seconds, then the call is wrong | no limit, so a call is never lost this way | `ASSIGN_US` |
| Choosing or voting | 15 seconds, then votes not cast are ignored | everyone votes | `CHOICE_US` |
| What waits show | public, and an input to B3 | there are none | [timing.md](timing.md) |

**Players**

| | Website | Environment | Code |
|---|---|---|---|
| Memory | whatever each person remembers | set: full, the latest k events, or none | [memory.md](memory.md) |
| Leaving | 30 seconds to come back, then a bot takes the seat | nobody leaves | `RECONNECT_US` |
| A bot that takes a seat | B1 remembering 8 events, waiting before it acts | | `game.BOT` |
| Knowing the others | seat numbers only, in games joined alone | nothing | [client.md](client.md) |
| Skill and habits | mixed, and may change over the season | fixed | |

**Which games count**

| | Website | Environment | Code |
|---|---|---|---|
| How a game can end | finished, 1,000 asks, or abandoned | finished or 1,000 asks | [corpus.md](corpus.md) §3 |
| Games left out | any not finished, or with a bot in any seat, a group joining, or notes taken | any not finished | [corpus.md](corpus.md) §6 |

**Chance.** Windows are numbered in order, and the number picks the priority order and the run-out
caller (R.6.2). The environment opens one after every event, and the website far fewer. So the same
position has a different number on each, and two different numbers pick a different run-out caller two
times in three.

## 3. Which results it can reach

| Result | Compares | Reached? |
|---|---|---|
| H1a, H1b, H1d, H2d | models on the same cards of people's games | No, except through pretraining (§4) |
| H2a | two heads of B3 on the same asks of people's games | No, except through pretraining |
| H2b | people's asks with their calls and choices | No bots. But the website shapes when people call |
| **H2c** | people's leakage with B2's, at people's decisions | **Yes** (§4) |
| H1c, the placebo | a B3 trained and tested on B0's games | No: environment throughout |
| The random-asking reference (D164) | on the same cards of people's games | No |
| **T6.7** | people's call accuracy and calibration with B1's and B2's | **Yes**: calls are made under different conditions |
| Bot figures quoted beside people's (random play's leakage, finishing shares) | different games | **Yes**: context, not a test |
| **H3** (if G1 passes) | win rates with bots and with people as partners | **Yes**, if the two are played on different platforms |

## 4. What each difference could do

1. **Silence (B3's pretraining).** After every event in the pretraining games, B1 and B2 call any set
   they can prove. So the turn going on says that no such bot can prove one, which is news about their
   hands. People may not notice, may wait, or may be too slow. B3 carries this from pretraining into
   people's games until fine-tuning corrects it. That would make B3 worse at people's games, so it works
   against H1a, not for it. It would also blur H1b if it fades late in a game.
2. **B2 at a decision it would never face (H2c).** B2 calls as soon as it can prove a set. A person in
   that position may ask instead. There, B2's policy is a call and the person's action is an ask. D143
   pairs decisions by kind of action and leaves out people's Call presses that have no matching B2
   decision. **It does not say what to do when the person asked and B2 would have called** (§6).
3. **Who gets to call (T6.7).** In the environment priority picks among everyone who can prove a set. On
   the website the fastest does. In 30 games of six full-memory B1s, 80 of 218 windows with a call had
   more than one bot calling. With people, a race also depends on connection speed.
4. **Calls lost to the clock (T6.7).** A person who runs out of time has made a wrong call. A bot
   cannot. Counting these as errors of judgement would make people look worse than they are, so D163
   already reports them apart ([wholeset.md](wholeset.md) §6).
5. **Which games finish (T6.7, H3).** Bots with short memory often reach 1,000 asks ([dy1.md](dy1.md)).
   People's games are lost when somebody leaves or is slow. Both leave out games for reasons linked to
   how they were going, so a win rate or an accuracy over finished games is about those games only.
6. **Same seed, different game (H3).** A bot's random choices follow from the seed and the event number,
   so two games with the same seed and bots start alike. They part at the first call that comes at a
   different moment, and at run-out. A shared seed pairs the deal, not the play.

## 5. The same bots on both

`scripts/platforms.py` plays the same bots from the same deals on each, so only the platform differs.
The website games are the server's own code with a bot in every seat. Bots wait as the study's bots do,
by times drawn from the pilot's players (R.8.8). Brackets are 95% intervals, resampling deals
([platforms.json](platforms.json)).

**Results hardly move.**

| Bots | Games on each | Finished: website | Environment | Asks a game: website | Environment |
|---|---|---|---|---|---|
| six B1s, full memory | 400 | all | all | 128 | 128 |
| six B2s, full memory | 200 | all | all | 102 | 103 |
| three B2s against three B1s, full memory | 800 | all | all | 114 | 115 |
| six B1s, last 8 events | 200 | 51% (44 to 58) | 51% (44 to 58) | 642 | 648 |

B2 beats B1 in 68.2% of website games and 67.0% of environment games. The difference is 1.3 points (−2.6
to 5.1), so a shift of up to about 5 points could have been missed. Every call a bot chose was right on
both.

**Calls come a little later on the website.**

| Bots | Called before another ask | After one ask | After two or more | Asks by a player who could prove a set | Asks while anybody could |
|---|---|---|---|---|---|
| six B1s, full memory | 71% | 20% | 9% | 1.5% | 2.3% |
| six B2s, full memory | 75% | 18% | 7% | 0.8% | 2.3% |
| three B2s against three B1s | 74% | 18% | 8% | 1.3% | 2.5% |
| six B1s, last 8 events | 68% | 21% | 12% | 0.2% | 0.5% |

In the environment every set is called before another ask, and the last two columns are zero.

**Who calls changes often.** With full memory, more than one player could prove a set in 37% to 49% of
the website's call windows. In 63% to 64% of those, the player who pressed was not the one priority
would have picked.

**Paired games part early.** With full memory, two games from one deal share a median of 36 to 51
events. They have the same winner 65% to 71% of the time, where unrelated games would be near 50%. So a
shared deal still helps a comparison some.

**What this does not show.** These bots decide at once, press only for sets they can prove, never press
in a window somebody else opened, and start their wait again after every event. People do none of that
reliably. So the 1% to 2% is what waiting alone does. How often people ask when they could prove a set
is not known, and is counted only when the analysis may read their games. The clocks never ran out here,
because none of the pilot's waits is that long.

## 6. What each comparison may claim (D166)

**Every comparison of people with bots says**, beside the result: which platform each side played on,
the bots' memory, which games were left out, and the share that finished.

- **H1a, H1b, H1d, H2a and H2d** need nothing more. Every model is scored on the same people's games.
- **H2c** compares people with B2's policy at people's decisions, not with B2's games. One case is open:
  the person asks and B2 would have called. It belongs with H2c's pairing (MMA14), and is settled before
  T6.5. The suggested answer is that B2 chooses among asks there. The website offers only asks on a
  turn, B2 already plays that way there, and it keeps D143's pairing by kind of action. How many asks it
  touches is reported.
- **T6.7** compares whether calls are right, not who made them or how soon.
  - *Chosen calls* leave out those that ran out of time, on the people's side. The share with them left
    in is shown too.
  - *B1 and B2 are right on every call they choose*, at any memory, because they call only what they can
    prove. So 100% there is how they were built, and not a standard for people. How many sets they call
    that way is reported beside it.
  - *Calls at run-out* are compared apart. There, everyone has to call.
- **Bot figures beside people's**, such as what random play leaks, are context. No test uses them.
- **RQ3** waits for G1, and H3's rule and unit are set before it. Suggested: both kinds of partner play
  on the same platform; games are paired by deal, and the deal, not the game, is the unit; finishing
  shares are reported with win rates; and a gap is not called a clash of habits unless a difference in
  skill is ruled out.

**The bots' results from the environment stand for the website too**, for these bots, to within about 5
points of win rate (§5).

No human game was read for this page.
