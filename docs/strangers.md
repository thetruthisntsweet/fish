# What two strangers could work out (LG16)

In Fish's last set a team with a plan agreed beforehand uses its choice of asks as a message ([miniature.md](miniature.md)
§6). Players who join alone are strangers and have no plan. What could they still work out by thinking about each other? This
is a model of reasoning, for the last set only, and exploratory. It says nothing about people.

**In short.** In this model strangers who know only the hand sizes can send each other nothing, however far ahead they
think. After a few public asks they sometimes can: exactly when the asker may hold more than one kind of hand. And a small
habit of asking next to one's own cards grows into a clear message, if askers care enough about telling. How large any of it
is depends mostly on two settings that nobody knows for people, so no size here should be quoted by itself.

## 1. The model

An **asker** of level 0 picks any legal ask, all equally likely. A **listener** of a level takes the asker to be of that level
and works back from the ask, and its answer, to the deals. An asker of the next level knows that its teammates will listen
that way, and leans to the asks that are worth more:

- **What an ask is worth** is its chance of a hit, plus a weight times what the teammates learn from it, in bits. Learning
  means being surer of the true deal than before.
- **The lean** says how strongly: an ask is picked in proportion to e^(lean × worth).

At level 0 a listener takes an ask at its word: the asker does not have the card and holds another of the set. What a
listener of a higher level learns beyond that is **the message**. Opponents hear the ask too, and their share is worked
out beside it.

## 2. With only the hand sizes known, there is no message

This holds at every level, for every weight and lean.

**Why.** Nothing that everyone has seen tells one card from another. So if the cards change names, everything in the model
changes names with them, at level 0 and then at each level after it. Take an asker with a given hand, and two cards *c* and
*d* that it does not hold. Swap their names. Its hand is the same, and "ask seat 4 for *c*" has become "ask seat 4 for
*d*". So it picks the two equally often. How often it asks seat 4 at all depends only on how many cards it holds, since any
hand can be renamed into any other of its size, and everyone can see that number. So whatever the hand, each legal ask to a
seat is as likely as the next, by a number that everyone knows already. Hearing one says only that it was legal, which is
what it says at its word.

So a message between strangers in this model needs a start: something everyone has seen that tells cards apart, or a habit.

In GT2's miniature, six seats with one card each, a team with a plan does better because of a message sent while its asks
hit. Strangers send none along that line of play, at any level: a card that was won is in full view, and the others still
look alike.

## 3. After a few public asks

Every position that one, two or three legal asks can lead to, positions that differ only in names taken once:

| Public asks | Positions | The asker may hold several kinds of hand | A message |
|---|---|---|---|
| 1 | 102 | 0 | 0 |
| 2 | 405 | 30 | 30 |
| 3 | 2,085 | 302 | 302 |

**The rule.** Two hands are of one *kind* if changing the names of cards turns one into the other and leaves all that
everyone has seen as it was. There is a message exactly where the asker may hold hands of more than one kind. With one kind
there can be none, by the argument of §2. That there always is one with several was found by trying: all 332, and at every
setting and level but a few where it is too small to see.

**The simplest one.** Seat 1 asked seat 5 for the queen and missed. Seat 5 asked seat 2 for the king and missed. Seat 2 is
on turn with one card, and seat 4 has one too. (Seats 0, 1 and 2 are a team.) The queen is with seat 2 or seat 4: seat 1
did not have it, seat 5 did not, and seats 0 and 3 have no cards.

- If seat 2 does not have the queen, it knows that seat 4 does. It can ask for it without risk.
- If seat 2 has the queen, it cannot ask for it, and has to ask for something else.
- So an ask for something else hints that seat 2 has the queen. Nobody agreed on that.

**How large it is** depends mostly on the weight and the lean. The average over the 332, in bits:

| Weight | Lean | Level 1 | Level 2 | Level 4 |
|---|---|---|---|---|
| 0 | 1 | 0.003 | 0.003 | 0.003 |
| 0 | 3 | 0.026 | 0.026 | 0.026 |
| 0 | 10 | 0.119 | 0.119 | 0.119 |
| 0.5 | 1 | 0.006 | 0.012 | 0.021 |
| 0.5 | 3 | 0.044 | 0.131 | 0.352 |
| 0.5 | 10 | 0.174 | 0.343 | 0.416 |
| 1 | 1 | 0.011 | 0.034 | 0.121 |
| 1 | 3 | 0.073 | 0.254 | 0.447 |
| 1 | 10 | 0.190 | 0.372 | 0.424 |
| 3 | 1 | 0.048 | 0.192 | 0.476 |
| 3 | 3 | 0.152 | 0.371 | 0.445 |
| 3 | 10 | 0.236 | 0.390 | 0.421 |

A weight of 0 is an asker who wants only a hit. It gives something away too, since which ask is likely to hit depends on its
own hand. That is leakage and not a message meant for anyone.

## 4. Habits

Now askers of level 0 lean a little one way, everyone knows it, and only the hand sizes have been seen, where reasoning
alone sends nothing. Two habits: **near**, asking for a card next to one of your own in rank, and **low**, asking for low
cards.

With one card each, and a habit so small that such an ask is only 1.3 times as likely (e^0.25), the message in bits:

| Habit | Weight × lean | Level 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|---|
| near | 0.5 | 0.009 | 0.004 | 0.002 | 0.001 | 0.000 | 0.000 |
| near | 1 | 0.009 | 0.017 | 0.032 | 0.059 | 0.110 | 0.199 |
| near | 1.5 | 0.009 | 0.038 | 0.159 | 0.555 | 1.202 | 1.652 |
| near | 3 | 0.009 | 0.153 | 1.208 | 1.914 | 2.064 | 2.064 |
| low | 3 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |

At 2.064 bits a teammate is sure which card the asker holds.

**What decides it.** How many times stronger a very small habit gets with each level, over 45 ways to spread the cards:

| Habit | Weight × lean | Least | Middle | Most |
|---|---|---|---|---|
| near | 0.5 | 0.54 | 0.69 | 0.72 |
| near | 1 | 1.08 | 1.37 | 1.44 |
| near | 3 | 3.17 | 3.86 | 4.23 |
| low | 0.5 | 0.01 | 0.05 | 0.29 |
| low | 1 | 0.05 | 0.10 | 0.58 |
| low | 3 | 0.15 | 0.31 | 1.73 |

- **There is a tipping point.** Above 1 the habit grows with each level, below 1 it dies. For "near" the point is at a weight
  times lean of about 0.7. An asker who wants only hits has none of it left after one level.
- **It matters what the habit points at.** "Near" points at the asker's own hand, and thinking about it makes it sharper.
  "Low" says little about the hand, and mostly fades.
- **It is no secret.** With one card each, opponents learn exactly as much as teammates.

## 5. What it means for RQ2, and what it does not

- **It allows for a message with nothing agreed.** What RQ2 measures in people could be more than carelessness, if they lean
  towards their own cards and think about each other.
- **It does not show that people do either.** That needs their games: the frozen dataset (T4.5), the training split.
- **What the paper may say** is decided in D180. The registered tests and measures stay as they are.

## 6. Limits

- The levels, the weight and the lean are choices of the model.
- An asker weighs one ask and not the rest of the game, which GT2's solver does.
- Everyone is taken to know the habit. A teammate who does not would learn less, or something wrong.
- The last set only, and never more than three asks into it.

## 7. Checks

- **Two programs.** [languages/webppl](../languages/webppl/README.md) writes the levels as reasoning inside reasoning, and
  `scripts/strangers.py` works them out on tables. They agree at 350 levels over 90 positions, to 13 decimals, habits
  included. At 8 of the positions WebPPL stops before the last level, since some asks get less likely than its smallest
  number.
- **The real engine.** Those positions are reached by legal play from a last set at 4-4. At the 72 with asks in them, what
  everyone has seen gives the same seats as Layer 1 and as many deals as Layer 2.
- **§2 in numbers:** 46 spreads, 9 settings and 5 levels, and the largest message is 2 × 10^-15 bits.
- **Mistakes planted in the WebPPL,** at 16 positions:

| Mistake | Positions that differ |
|---|---|
| a teammate also sees the asker's hand | 16 |
| an asker may ask for a card it holds | 16 |
| level 2 thinks about level 0 | 15 |
| the answer to the ask not heard | 14 |
| what is told counted twice | 15 |
| a habit left out of the message | 15 |

```bash
npm install --prefix /tmp/webppl webppl@0.9.15
uv run python scripts/strangers.py check --positions 90 --webppl /tmp/webppl/node_modules/.bin/webppl
uv run python scripts/strangers.py every /tmp/strangers.jsonl
uv run python scripts/strangers.py habits
uv run python scripts/strangers.py plants --webppl /tmp/webppl/node_modules/.bin/webppl
```

On two cores they take about two, five, a sixth and two and a half minutes.
