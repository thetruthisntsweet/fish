# Response time: what it is and what a model may use

RQ1 and RQ2 ask whether the time players take says anything about their cards (H1d, H2d; Research
Questions §1 to §3). This page fixes what "the time" means, for MMA12.

In short:

- **There are two different times.** A person's *response time* is how long they took over their own
  input. A *public wait* is how long everyone at the table saw the game wait. Most asks have both,
  nearly equal. Some response times are never shown to anyone else.
- **B3 may use public waits only.** The log also times presses that lost, who opened a window, and
  every vote. Given those, B3 would be reading hidden information, and its gain would not be
  behaviour that players could see.
- **A wait may be used only once it has ended:** in beliefs after the event it led to, never in
  predicting the action that ended it.
- **A wait is not thinking time.** It includes a network round trip, loading and lost connections (§5).

## 1. What the site records

Every action has two times on the server's clock, in microseconds since the game started
([corpus.md](corpus.md) §5.1): `received_us`, when the input arrived or a timer fired, and
`sent_us`, when the update it produced went out to every connected player.

## 2. Response time: a person's own input

`fish_rules.corpus.response_times`, as registered ([corpus.md](corpus.md) §5.3). It is unchanged.

| Input | Starts when the update went out that | Ends when it arrives | Do others see it? |
|---|---|---|---|
| ask | gave them the turn | the ask | yes |
| Call press that opens a window | brought the last event | the press | when, but not who |
| Call press inside an open window | brought the last event | the press | no |
| naming a set in run-out | made them the caller | the set | yes |
| assignment | showed them as the caller | the assignment | yes |
| after-call choice by the caller | brought the call's result | the choice | yes |
| a vote | brought the call's result | the vote | only the last vote, and not whose |

It suits questions about people: the pilot's report, and the bots' waits (R.8.8).

**Why the last column matters.** A window shows that someone called, not who (R.8.3). When it closes,
one caller is shown. Other presses are never shown (R.4.3), and the caller shown may not be the one
who opened it. Votes show only their outcome (R.5.2). In the pilot's 17 games 375 choices and votes
were timed ([its table](../packages/fish-agents/src/fish_agents/delay_tables/pilot-2026-12-v1.json)).
At nine calls a game at most 153 of those times could have been seen, so at least 222 were votes
nobody else could time.

## 3. Public waits: what everyone saw

`fish_rules.corpus.public_waits` gives one entry for each numbered event, in whole milliseconds,
rounded down:

| Event | `waited_ms`, from the last event's update to | `assigned_ms` |
|---|---|---|
| ask | the ask | |
| call on the website | the window's opening | from the caller being shown to the assignment |
| call in run-out | the set being named | from then to the assignment |
| after-call choice | the choice, the last vote or the timer | |

The one-second window between the two parts of a call is always the same, so it is left out. The
opening is not credited to the caller, since who opened the window is not shown. `timed_out` marks an
assignment or choice the timer ended: the time is then the limit, not an answer.

**A wait also covers everyone who did nothing.** Any player could have pressed Call during it. That
nobody did for that long is public, and the wait already says it.

## 4. When a wait may be used

Let S be what is public just before an action A, and T the wait that A ends.

| Use | May use T? |
|---|---|
| a belief scored after the event A led to | yes: T arrived with it |
| a belief scored before A | no, only earlier waits |
| the policy head's or the hand-blind head's probability of A (H2a, H2c, leakage) | no, only earlier waits |

For the call's later steps, a part of it that has already ended is part of S: the assignment comes
after the opening, so its probability may use the opening's wait. A policy that used T to predict A
would answer another question: how much A says about the hand once T is known (MMA12).

## 5. What is inside a wait

- **The network.** A wait includes one round trip to the person who acted: the update going out and the
  input coming back. Other players see that too, and cannot separate it, so it is not taken out. The
  round-trip samples are private and never an input to a model. They allow a check of how much of a
  result is connection speed.
- **The server.** Others see an action when its update goes out, just after it arrives. The time ends
  at the arrival, as registered.
- **The first wait** starts at the deal, so it includes the table appearing and reading one's hand.
- **A lost connection.** The clock runs while a player is away, up to 30 seconds (R.8.4), and the
  updates do not tell the others. So the wait stays as it is and is not flagged to B3. Analyses report
  how many waits had a lost connection in them.
- **The limits.** A turn that reaches 60 seconds goes to a bot (R.8.4), so the game leaves the primary
  set. Primary-set turns are therefore never cut off, but the slowest are missing with their whole
  game. Assignments (30 s) and choices (15 s) are cut off, and marked.
- **Reactions too fast to be reactions.** An input can arrive just after an update its sender had not
  seen yet. The log keeps no mark of this for accepted input. If a timer and an input are handled
  together, the time can come out just below zero; a public wait is then 0.
- **Precision.** Milliseconds, since a screen shows nothing finer. How B3 encodes them (a logarithm,
  bins) is set in MMA13's configuration, from training data.

## 6. Bots

Bot timing carries no behaviour, so a wait is missing (`None`) where a bot may have set it. For an ask,
an assignment or a caller's choice that is when a bot holds that seat; for a vote, when a bot holds a
seat on that team. For a window's opening it is when a bot holds any seat, since saying otherwise would
tell B3 that a person opened it. The primary set has no bots, so nothing is missing there. Only RQ1's
bot-handover sensitivity set is affected.

The H1c placebo draws its waits from `public_waits` on the frozen export (D144), by kind of event, so
it is given exactly what B3 is given.

## 7. Checks

`test_corpus.py`, on random website games:

- **Public waits equal what a player could time.** A second calculation uses only the public records
  and the arrival of the action behind each, and agrees on every event.
- **Nothing hidden changes them.** Presses inside a window and all votes but the last are moved in time;
  then every losing press is removed and the caller shown is made the one who opened the window. The
  waits stay the same.
- **A small game by hand:** a winning press that did not open the window, both timers running out, and
  a bot in each kind of seat.
