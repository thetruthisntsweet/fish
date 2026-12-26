# The deal's information budget

A deal is one of 54! / (9!)⁶ ways to split the cards: 126.2 bits. Every event rules some deals out. This page
counts how many bits are left at each moment of a game, and what uses them up (C2, D168).

In short:

- **B1 and B2 use up half the deal by the middle of the game.** Careful bots that ask at random do it in the
  first sixth.
- **What takes the bits depends on who plays:** calls in B0's games, refused asks with random askers, cards
  given in B1's and B2's.
- **There is less to learn per card late in a game**, and no model can gain more over B2 than B2 loses. So
  H1b's gain is shown beside B2's loss at the same stage.

## 1. What is counted

The bits left are log₂ of the number of deals that still fit everything shown, counted exactly by Layer 2
(`fish_research.budget`; [b2.md](b2.md)). There are two views: **the table's**, which uses no hand, and **a
seat's**, which also uses its own.

- **It never rises.** An event only adds facts.
- **It counts today's hands too.** Cards move only in public, so each fitting deal gives one set of hands now,
  and two deals never give the same.
- **It is what the rules alone reveal.** Somebody who also reads how people play can be less uncertain than
  this, never more: no belief over a set of deals is more uncertain than an even one.

## 2. How fast it goes

200 games of each kind, full memory, bots only (`scripts/budget.py`, [budget.json](budget.json)). 95% intervals
over games are in the file.

![Bits left for the table as sets are called, for four kinds of bot](budget.svg)

| | Events a game | Half gone, median | Bits left with 48 cards in play | 36 | 24 | At the end |
|---|---|---|---|---|---|---|
| B0 | 49 | 45% of the game | 103.3 | 62.9 | 30.3 | 6.9 |
| careful, asking at random | 317 | **16%** | 36.1 | 6.5 | 1.0 | 0.1 |
| B1 | 147 | 49% | 89.2 | 54.6 | 28.9 | 7.3 |
| B2 | 117 | 50% | 96.7 | 60.5 | 31.5 | 6.7 |

Each column takes the moment that number of cards is first in play. A game ends at five sets, so many never go
below 18 cards, and the deal is often not settled when they stop. The games that go on are the closer ones
([selection.md](selection.md) §6).

## 3. What uses it up

Bits taken from the table, a game (and an event):

| | Cards given | Cards refused | Calls |
|---|---|---|---|
| B0 | 16.5 (2.25) | 25.8 (0.92) | **77.0** (10.16) |
| careful, asking at random | 44.7 (0.64) | **72.3** (0.31) | 9.1 (1.20) |
| B1 | **56.8** (0.61) | 40.0 (1.01) | 22.1 (2.92) |
| B2 | **62.1** (0.92) | 40.9 (1.17) | 16.6 (2.18) |

- **An after-call choice takes nothing.** It depends only on hand sizes, which everyone sees.
- **B0 calls sets nobody has worked out**, so each call shows six cards at once.
- **For B1 and B2 a refusal says more than a success.** They ask for cards they expect to get, so a refusal is
  the surprise.

These are the bits the rules give. How an ask was chosen can say more ([placebo.md](placebo.md)).

## 4. What it means for H1b

H1b says B3's gain over B2 grows during a game. How much is there to gain?

| Seat's view | Open cards a moment: 54 to 37 in play | 36 to 19 | 18 to 0 | Bits left per open card: 54 to 37 | 36 to 19 | 18 to 0 |
|---|---|---|---|---|---|---|
| B0 | 38.0 | 22.4 | 8.2 | 1.84 | 1.37 | 0.88 |
| careful, asking at random | 24.0 | 3.0 | 0.1 | 1.17 | 0.56 | 0.48 |
| B1 | 36.0 | 19.8 | 8.4 | 1.73 | 1.38 | 0.99 |
| B2 | 35.4 | 19.3 | 7.9 | 1.87 | 1.54 | 1.06 |

An open card is one RQ1 scores: in play, in another hand, its place not public.

**The rise with random askers rests on very few late cards.** They show a rise of 0.413 bits per card
([selection.md](selection.md) §6), but by the middle of their games a seat has about three open cards, and by the
end a tenth of one. If people play more like B1 and B2, H1b will have more late cards to stand on.

**There is a ceiling, and it falls.** B3's gain is B2's loss less B3's, and a loss is never below zero. So at every
stage, on the same cards,

    gain per card ≤ B2's loss per card.

The same gain is a larger share of what was left when the ceiling is lower. With the random askers a perfect model
of them recovers this much of B2's loss:

| Cards in play | Gain | B2's loss | Share |
|---|---|---|---|
| 54 to 37 | 0.216 | 1.486 | 15% |
| 36 to 19 | 0.556 | 0.855 | 65% |
| 18 to 0 | 0.629 | 0.814 | 77% |

**What is reported (D168).** H1b and its test do not change. Beside its figure, at each stage and on the same
cards: B2's loss per card, and the gain as a share of it, with intervals and no p-value. The share is
of totals over the stage. If B2 lost nothing there, there was nothing to gain, and no share is given. A gain that
does not grow in bits can still be a growing share, and the paper says which it found.

The bits per open card in the first table are not that ceiling. They count the cards jointly, and cards limit each
other, so they come out below what B2 loses card by card on average when every fitting deal is equally likely.

## 5. Limits

- Bots only. People's curve needs the training split, after the freeze.
- Full memory. A person who forgets has more left to learn than this.
- One count for the whole deal. It does not say which cards are open.

## 6. Checks

`test_budget.py`:

- the deal and the first ask, a refusal and a success, match chances worked out by hand;
- late in two games, the count matches every way of handing round the open cards and two settled ones, each
  judged by the rules alone;
- the bits never rise, the true deal always fits, and the events' bits add up to what the game used;
- the script's totals by stage and by kind of event match a game added up by hand.
