# Response time: what it is and what a model may use

RQ1 and RQ2 ask whether the time players take says anything about their cards (H1d, H2d; Research
Questions §1 to §3). This page fixes what "the time" means, for MMA12 (D161).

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
- **H1d can be true without anyone's time depending on their cards.** Waits also show who is playing,
  and knowing that helps to read their choices (§7).
- **H2d's sign says little on its own.** It can be −1 bit when timing worked and +1 when the action's
  own wait was noise, so the gain from that wait alone is reported beside it (§8).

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

The H1c placebo draws its waits from `public_waits` on the training split of the frozen export (D144;
[features.md](features.md) §3), by kind of event, so it is given exactly what B3 is given.

## 7. What H1d shows

H1d says B3 has lower log loss than B3-no-time. For one hidden card and one observer, let X be where
the card is, C the public choices so far and W the public waits so far. *Best* beliefs are the true
conditional probabilities. L is mean log loss in bits, and I is mutual information.

**Result 1.** L(B3-no-time) − L(B3) = I(X; W | C) + m₀ − m, where m₀ ≥ 0 and m ≥ 0 are how far each
model's loss is above the best possible from what it sees.

*Proof.* The best loss from C is H(X | C), and from C and W it is H(X | C, W). Their difference is
I(X; W | C). Each model's loss is its best loss plus its own excess, which is a mean divergence, so at
least 0. ∎

So with best models the gain is never negative, and is 0 only if the waits say nothing more. With real
ones, a no-time model that is simply worse trained (m₀ > m) also shows a gain. That is why both get the
same data, tuning budget, stopping rule and seeds.

**Result 2.** Let Z be who the player is: their connection, pace and habits. Then

```
I(X; W | C) = I(X; W | C, Z)  +  [ I(X; Z | C) − I(X; Z | C, W) ]
              waits and cards      what waits give away about the player
```

*Proof.* Expand I(X; W, Z | C) by the chain rule in both orders. ∎

**The second part alone can make H1d true.** Suppose half the players' choices show X and the other
half's show its opposite, and the first half have faster connections. The choice alone says nothing.
Nobody's speed depends on their cards. Yet the waits tell the two kinds apart, and that is worth a
whole bit.

**What H1d supports:** how long players take helps to predict hidden cards, beyond their choices.
**What it does not:** that anyone's time depends on their cards, that it reveals thinking, or that it
is deliberate. B3 is not told who the players are, but it can learn their pace within a game.

**A control, readable one way.** Give the trained B3 the same game with each player's waits shuffled
among their own events of the same kind. If its loss does not rise, which wait came when did not
matter to it. That fits a gain from each player's overall pace, without proving that pace is the
reason, and the gain is then no evidence that waits follow the cards. If its loss does rise, that
proves nothing by itself. A player's speed can depend on how hard each decision looks, which is
public, and then shuffling hides who they are as well (`test_timing.py` has such a case, with waits
that say nothing about the cards).

## 8. What H2d shows

At one action, let S be the choices and V the waits before it, A the action and W its wait. H2d is
(B3-no-time after − before) − (B3 after − before), in log loss.

**Result 3.** With best models,

```
H2d = I(X; V, W | S, A) − I(X; V | S)                      the change in H1d's gain
    = I(X; W | S, V, A) + [ I(X; A | S, V) − I(X; A | S) ]
      this action's wait    how earlier waits change what the choice says
```

*Proof.* By Result 1, B3-no-time's loss less B3's is I(X; V, W | S, A) after the action and I(X; V | S)
before it, which gives the first line. For the second, expand I(X; A, V, W | S) by the chain rule in
both orders. ∎

The first part is never negative. The second can have either sign, so H2d's sign says little:

| Case | This action's wait | H2d |
|---|---|---|
| an earlier wait gave the card away, then the choice shows it to everyone | adds nothing | −1 bit |
| the choice makes sense only with an earlier wait; this wait is a coin toss | adds nothing | +1 bit |

In the first, the timing-blind model catches up, so timing that worked early counts against H2d later.
**An H2d at or below zero is therefore not evidence that waits carry nothing.**

**What to report beside it: the current-wait gain.** Take B3 after the action, once with this action's
wait and once with it marked missing:

```
current-wait gain = L(B3 without W) − L(B3 with W),    with best models I(X; W | S, V, A)
```

This is the information MMA12 asked for, I(H; T | A, S), for one card at a time. It is never negative
with best models, and it needs no model of response time. It needs B3 to handle a missing latest wait
well, so B3 is trained with some waits hidden at random. B3 must accept missing waits anyway (§6).
Result 2 applies to it too: part of it can be learning who the player is.

**Which cards to score.** H2d is about "the actor's hidden cards". Scoring only the cards the actor
really holds would reward a bias. A model that always says 0.9 where the truth is 0.5 looks 0.85 bits a
card better on those, and is 0.74 worse over all cards. So every card hidden from the observer both
before and after is scored, on the question *does the actor hold it?*

**Which actions.** Those with one known actor: asks, calls, and the caller's own choice. A vote has none.

## 9. What a policy that sees the wait would show

Adding W to the policy head's input and scoring the action measures I(H; A | S, W), what the choice
says once the wait is known. That is not what the wait adds. If the wait gives the hand away and the
choice is always the same, the first is 0 and the second 1 bit. So the policy heads see earlier waits
only (§4).

## 10. Checks

`test_corpus.py`, on random website games:

- **Public waits equal what a player could time.** A second calculation uses only the public records
  and the arrival of the action behind each, and agrees on every event.
- **Nothing hidden changes them.** Presses inside a window and all votes but the last are moved in time;
  then every losing press is removed and the caller shown is made the one who opened the window. The
  waits stay the same.
- **A small game by hand:** a winning press that did not open the window, both timers running out, and
  a bot in each kind of seat.

`test_timing.py`, on small worlds counted in full: Results 1 to 3 on 20 random worlds each, every
counterexample above, and both readings of the shuffled control.
