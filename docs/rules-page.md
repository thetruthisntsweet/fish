# Where each card can be, in a page of rules (LG2)

Layer 1 ([deduction.md](deduction.md)) names every seat that may hold each card, given what a player has seen. B1,
B2, B3 and every result stand on it. This page says the same thing again in Clingo, a language in which one writes
down what must be true, and a solver finds every case that fits.

**The two agree everywhere they were compared:** the same seats for every card at 12,000 positions of bot games, and
the same number of deals as Layer 2 at the 1,409 of them with few enough to list.

## 1. Why

Layer 1 first reads the game's events into facts about the deal, and then solves for where each card can be. The
solving had a full second check, but one that starts from the facts already read ([ring.md](ring.md) §5). A misread
fact would pass both. Tests cover the reading, by replaying deals through the rules engine, on samples.

The page starts from the events as they happened. It has no flow, no facts singled out as the ones that matter, and
no step back to the start of what is remembered. It follows every card through every event.

## 2. The rules

Moment 0 is just before the first event the player remembers, and moment T+1 just after event T. A position gives
the events (`ask`, `call`, and `shown` for who held a called set's cards), the sets out of play (`scored`), and what
is on the screen now: each seat's hand `size` and the player's own `hand`. Lines that start with `:-` say what
cannot happen.

```
seat(0..5).  card(0..53).  in_set(C, C/6) :- card(C).
moment(0..N) :- last(N).

% The cards in play at the first moment: those still in play, and those of sets called since.
in_play(C, 0) :- in_set(C,S), not scored(S).
in_play(C, 0) :- in_set(C,S), call(_,S).

% Every card in play is with exactly one seat. (R.1.4)
{ at(C,P,0) : seat(P) } = 1 :- in_play(C,0).

% A card moves only when an ask succeeds, and then it goes to the asker. (R.3.3)
at(C,A,T+1) :- ask(T,A,_,C,yes).
taken(C,T)  :- ask(T,_,_,C,yes).

% A called set's cards leave play. Every other card stays where it is. (R.4.5)
taken(C,T)  :- call(T,S), in_set(C,S).
at(C,P,T+1) :- at(C,P,T), not taken(C,T), moment(T+1).

% Whoever asks for a card does not hold it, but holds another of its set. (R.3.2)
:- ask(T,A,_,C,_), at(C,A,T).
holds_of(P,S,T) :- at(C,P,T), in_set(C,S), ask(T,P,_,_,_).
:- ask(T,A,_,C,_), in_set(C,S), not holds_of(A,S,T).

% The seat asked holds a card. (R.3.2)
holds_any(P,T) :- at(_,P,T), ask(T,_,P,_,_).
:- ask(T,_,B,_,_), not holds_any(B,T).

% The answer is true. (R.2.4, R.3.3)
:- ask(T,_,B,C,yes), not at(C,B,T).
:- ask(T,_,B,C,no), at(C,B,T).

% A call shows who held each of its cards. (R.2.3)
:- shown(T,C,P), not at(C,P,T).

% The hand sizes on the screen are true now, and so is the player's own hand. (R.2.1, R.2.2)
:- size(P,N), last(M), #count { C : at(C,P,M) } != N.
:- hand(P,C), last(M), not at(C,P,M).
```

A card can be with a seat if some answer puts it there now. Listing every answer counts the deals that fit.

**How the page was tested before it was used:** 13 small positions worked out on paper, with the reasoning kept
beside them ([by_hand.json](../languages/asp/by_hand.json)), all of which it gets right; and 1,000 real positions
with every hand shown to it, at each of which it allows exactly one deal, the true one. Take any line out, and one
of the 13 comes out wrong.

## 3. Does Layer 1 agree?

Everywhere it was asked. On 27 December 2026 both were given 12,000 positions from 480 bot games (120 each of random
players, B0, B1 and B2): a random moment, view and memory each time. For every card both named the same seats, and
where at most 100,000 deals were left, both counted the same number. Our counts are Layer 2's, which B2 plays by.
There was something to get wrong: 71,163 times, a seat that might have been thought possible for a card was ruled
out.

| View | Memory | Positions | Cards in play | With more than one seat | Counted | Deals counted | Different |
| --- | --- | --- | --- | --- | --- | --- | --- |
| a seat's | full | 3,451 | 124,974 | 89,100 | 711 | 5,730,593 | 0 |
| a seat's | last 8 | 3,412 | 125,964 | 98,934 | 322 | 3,559,057 | 0 |
| a seat's | none | 3,462 | 127,422 | 106,130 | 229 | 2,649,494 | 0 |
| public | full | 533 | 19,380 | 16,799 | 89 | 877,371 | 0 |
| public | last 8 | 604 | 22,308 | 21,104 | 36 | 386,437 | 0 |
| public | none | 538 | 19,260 | 19,260 | 22 | 216,192 | 0 |
| all | | 12,000 | 439,308 | 351,327 | 1,409 | 13,419,144 | 0 |

## 4. Would it notice a mistake?

Eleven mistakes were planted in a copy of the Python, one at a time, and 600 of the positions tried again. "A4" is
the earlier second method ([ring.md](ring.md) §5), which starts from the facts Layer 1 has read.

| Planted | Positions wrong by the page | Stops with an error | Wrong by A4 | Today's tests |
| --- | --- | --- | --- | --- |
| A failed ask does not rule out the seat asked | 328 | | 0 | caught |
| An asker may hold the card they ask for | 334 | | 0 | caught |
| "Holds another card of the set" is forgotten | 124 | | 0 | caught |
| ... counts the card just won | 90 | | 0 | caught |
| ... counts cards that moved to someone else | 53 | | 0 | caught |
| ... keeps the first such fact, not the latest | 23 | | 0 | caught |
| With a short memory, hand sizes worked back wrongly by one | 9 | 81 | 0 | caught |
| A call's holders read in the wrong order | 0 | 190 | 0 | caught |
| The player's own hand not used to rule out others | 0 | | 0 | caught |
| The solver skips its last step | 598 | | 598 | caught |
| Layer 2 ignores "holds another card" | 51 counts | | 0 | caught |

- **A4 sees none of the mistakes in reading the facts,** as it was known it could not. The page sees all that change
  an answer.
- **One changes no answer:** the hand sizes already say that nobody else has the player's cards.
- **Today's tests catch all eleven,** so the page found no gap in them. What it adds is an answer that does not
  depend on how Layer 1 reads a game.

**The page's own lines.** At 200 real positions each of its eight "this cannot happen" lines was taken out. Six
change answers. Two do not: that the seat asked holds a card, since the hand sizes are public and no legal game
breaks it; and who a call showed to hold its cards. Those cards have left play, so they say nothing of where the
others are, beyond the hand sizes on the screen. They do count towards how many deals fit: without that line the
number was wrong at all 40 positions tried.

## 5. What it does not show

- **It is not fully independent.** The same assistant wrote Layer 1 and the page. The page is short so that a reader
  can hold it against the [Ruleset](rules.md) line by line.
- **It compares positions, not all positions.** Why Layer 1 is exact in general is argued in
  [deduction.md](deduction.md).
- **It says what the rules force,** and nothing of what a player might guess from how others play.

## 6. Running it

The commands are in [languages/asp](../languages/asp/README.md). `test_rules_page.py` holds Layer 1 and Layer 2 to
47 of Clingo's answers in every full check, without needing Clingo. After a change to `fish_rules.deduce` or to
Layer 2, run the comparison again: 1,000 positions take about 5 minutes.
