# Miniature Fish

Goal GT2 asks what best play does with a question whose answer everyone already knows. Fish is far too big
to solve ([size.md](size.md) §6), so the question is asked of a **miniature**: the same rules with fewer
seats, sets and cards. Anything found there is true of the miniature. It says nothing certain about Fish.

**The short answer.** In most of the miniatures, best play never needs a question that is sure to miss. In two
versions of the largest it does, and in both only the player whose turn it is may call. Real Fish lets anyone
call, and wherever that was tried such a question was worth nothing (§5). Where it is needed, which card it asks
for does not matter: hiding that costs nothing. What is left is the passing of the turn, and whatever the choice
to pass it shows. Best play does send messages in one miniature, real Fish's last set, through ordinary asks (§6).

## 1. The rules

`fish_research.mini` plays Fish for any number of seats, sets and cards: asks, calls and their scoring, the
choice after a call, run-out, the end, and the limit on asks (R.3 to R.8.2). With six seats and nine sets of
six it is Fish itself.

Two things are left to whoever uses it. The engine settles by votes, windows and priority **which** seat
calls or takes the turn; here that seat is an input. And there is no clock.

| Miniature | Seats | Sets | Cards each | Deals | Sets to win |
| --- | --- | --- | --- | --- | --- |
| A | 4 | one of four | 1 | 24 | 1 |
| B | 4 | two of two | 1 | 24 | 2 |
| C | 4 | two of four | 2 | 2,520 | 2 |
| D | 6 | one of six, with the score 4–4 | 1 | 720 | 5 |
| E | 6 | two of three | 1 | 720 | 2 |

D is a position real Fish can reach: its last set, one card in each hand. E was added once C proved out of
reach. It is also solved from 1–1, where the **next call decides** the game: that is small enough to let anyone
call.

Each comes in two versions: only the player whose turn it is may call, or anyone may after every event, as in
Fish. A game that reaches its limit on asks is unfinished and scores nothing for either team.

## 2. How large they are

From any deal, seat 0 to move, before the next ask and with no call made yet:

| Miniature | Asks made | Public histories | With the deal | Information sets, turn player | All seats |
| --- | --- | --- | --- | --- | --- |
| A | 2 | 168 | 672 | 336 | 1,400 |
| A | 5 | 35,704 | 53,376 | 41,208 | 176,616 |
| A | 7 | 730,264 | 892,800 | 750,072 | 3,242,448 |
| B | 2 | 48 | 64 | 48 | 224 |
| B | 5 | 272 | 288 | 272 | 1,120 |
| B | 8 | 2,064 | 2,080 | 2,064 | 8,288 |
| C | 2 | 944 | 182,592 | 10,896 | 49,984 |
| C | 3 | 23,600 | 1,532,160 | 192,000 | 806,576 |
| D | 2 | 990 | 146,880 | 4,230 | 25,506 |
| D | 3 | 24,210 | 1,969,920 | 90,090 | 553,050 |

Every layer is in [mini-sizes.json](mini-sizes.json), from:

```
uv run python scripts/mini_sizes.py --json docs/mini-sizes.json
```

- **B is tiny.** With two cards to a set, a player can only ask for the one card its set lacks, so the
  number of histories only doubles with each ask.
- **A grows about fivefold an ask, and C and D about twenty-fivefold.** One more ask costs C and D as much as
  two more cost A.
- **In A and D a call before the run-out always loses.** While both teams hold cards of the only set, no team
  holds all of it. So it makes no difference who may call, and D cannot be won in fewer than four asks: three
  hits, and one more ask to spare, since the ask that reaches the limit ends the game.
- In B and C play goes on after the first call, which these counts leave out.

## 3. The solver

Each team agrees on a lottery over joint plans before play, and then nobody communicates except by playing
([framing.md](framing.md) §2). The game between the teams then has one value. `fish_research.teams` finds it
by double oracle [1]:

1. Take a few plans for each team and solve the game between them by linear programming.
2. Find each team's best reply to the other's lottery, over **every** joint plan it has.
3. Add both plans and repeat.

**Why the answer is proved.** In step 2, team 0's best reply shows that nothing can earn it more against that
lottery, so the value is no higher. Team 1's shows it is no lower. When the two bounds meet, that is the value,
however the plans were found. In this solver "meet" means to within 10⁻⁹, in ordinary floating-point arithmetic.

**Exact values.** The last step is then done again in Julia, in fractions, where the two bounds have to be the same
fraction (goal LG6). They are in all 231 games behind §4 to §6. So every value and every cost in those tables is
exact, a 0 among them, and not only close ([languages/julia](../languages/julia/README.md)). The slopes at the end of
§5 and the leakage scores of §6 are still ordinary numbers.

**How a best reply looks at every plan.** All that is hidden at any point is which hands each player might hold.
Working back from the ends, the solver tabulates what a team can still win for every set of hands its players
might have brought there, and splits the mover's set among the actions in the best way. The work doubles with
each hand a player might hold. In A, B, D and E that is 4 or 6 hands. **In C it is 28, so C is out of reach.**

**Symmetry.** Shuffling the cards of a set, or the sets, changes nothing ([symmetry.md](symmetry.md)). The solver
keeps one history of each kind, and in A and D treats interchangeable seats the same way. That is what brings
D to six asks: 6,212 histories, where the table above has 24,210 after only three.

**The two largest games** were too slow for this. They are D with seven asks, and E with four asks where the next
call decides and anyone may make it (goal LG12). For them the best replies come from a program in Rust, about eight
times faster on the slowest game before. The proof stays here: Python plays every plan in the two final lotteries
again, refusing any choice the rules do not allow, and finds the two last best replies itself. On all 333 games
behind the other tables of §4 and §5 the two programs agree ([languages/rust](../languages/rust/README.md)).

**Where the real rules use votes and seeds**, the miniatures are simpler:

- **Windows.** When anyone may call, the player whose turn it is has the first chance and the teams then
  alternate. In Fish that order is drawn by lot (R.8.1).
- **The choice after a wrong call** is made by the other team's first seat, not by a vote (R.5.2).
- **Hopeless calls.** In B a call must agree with the caller's own hand. Any other call is sure to be wrong. Allowing
  those calls too changes no value up to five asks, or three when anyone may call.

## 4. What the games are worth

The value to the team that moves first: its chance of winning less its chance of losing.

| Miniature | Who may call | Limit on asks: value |
| --- | --- | --- |
| A | no difference | 1–2: 0 · 3: **1/6** · 4: 0 · 5: **1/6** · 6–8: 0 |
| B | turn player | 1–2: 0 · 3: **1/3** · 4–10: 0 |
| B | anyone | 1–2: 0 · 3: **1/3** · 4–7: 0 |
| D | no difference | 1–3: 0 · 4: **1/90** · 5: 0 · 6: **1/90** · 7: **−1/120** |
| E | turn player | 1–3: 0 |
| E, next call decides | turn player | 1–2: 0 · 3: **1/20** · 4: 0 |
| E, next call decides | anyone | 1: 0 · 2: **1/10** · 3: **−1/20** · 4: **−1/30** |

E's are in [misses.json](misses.json) (§5). The bounds and the number of plans behind the others are in
[miniature.json](miniature.json), from:

```
uv run python scripts/miniature.py --workers 2 --json docs/miniature.json
```

D at seven asks and E at four with anyone calling are in [fast_teams.json](fast_teams.json), from
`scripts/fast_teams.py`. Every value as a fraction is in [exact_teams.json](exact_teams.json), from
`scripts/exact_teams.py`.

- **Moving first is worth something at only a few limits**, where the first team has time to win and
  the second, one ask behind, does not. With one ask more, both have time and it is worth nothing.
- **In A and B the value has settled at 0** for the last three limits or more. That is not a proof that it
  stays there.
- **D has not settled.** With seven asks, moving first is a disadvantage for the first time. Eight would be about
  ten times larger again.
- **Letting anyone call changes no value in B, and changes E's sign.** With three asks, moving first in E is
  worth 1/20 when only the turn player may call, and −1/20 when anyone may. With four it is worth 0 and −1/30.

## 5. Does best play need a certain miss?

A **certain miss** is an ask that cannot hit in any deal that fits the asker's own hand and what is public. One
made when no other ask was open does not count: the rules leave a player on turn no way to pass.

Best lotteries are not unique, so each question is put to the value of a changed game, which does not depend on
the solution found:

- **Banned**: one team may not make certain misses. What its value loses is what they are worth to it.
- **Muted**: it may, and everyone sees that it was a certain miss and who was asked, but not the card. What that
  loses is the worth of what the card says.

| Miniature | Limits asked about | Cost of the ban | Cost of muting |
| --- | --- | --- | --- |
| A | 1–6 | 0 | 0 |
| B, turn player calls | 1–7 | 0 | 0 |
| B, anyone calls | 1–4 | 0 | 0 |
| D | 4–5 | 0 | 0 |
| D | 7 | 0 | 0 |
| E, turn player calls | 1–2 | 0 | 0 |
| E, turn player calls | 3 | **1/60** to the second team | 0 |
| E, next call decides, turn player | 1–3 | 0 | 0 |
| E, next call decides, turn player | 4 | **1/10** to the second team | 0 |
| E, next call decides, anyone | 1–4 | 0 | 0 |

Muting takes away less than the ban does: a team that may make muted misses can always choose to make none. So where
the ban costs nothing, neither should muting, and it does not.

How each result is read was fixed before any of it was computed:

- **The value falls without certain misses, and muting them costs nothing.** So the card they name is not needed.
  Their worth is in passing the turn, or in the choice to pass it. A player on turn has to ask or call, and a
  real ask can show more than a certain miss does.
- **This does not show that they say nothing.** A muted miss still shows that the asker knew it would miss, which
  may have been its secret, and who was asked. In E with three asks a blind team (§6) also loses nothing, so
  there no ask has to be chosen by looking at the hand, except as the rules require. That was not checked with
  four asks.
- **The guess was wrong.** It said certain misses would matter only where anyone may call. They mattered only
  where the turn player alone may. The plainest comparison is E at four asks, where the next call decides: the ban
  costs the second team exactly 1/10 if only the turn player may call, and exactly nothing if anyone may. That game
  was solved later than the rest (LG12), and what each result would mean was again fixed first. It is still one small
  game, and says nothing certain about Fish.

**How often.** Best play can always do without certain misses, except in the two rows above where the ban costs
something. In E with three asks the second team must make at least 0.6 a game against a first team that plays
best and works against it. The number was not worked out for the other row. In many of the games
best play *may* make some, up to 1.6 a game for the second team in D with four asks, at no gain or loss. So **a
certain miss is not by itself a sign of a message**, or of a mistake.

These numbers are the slope of the value as a small prize is paid for each certain miss [3].

## 6. Does best play send messages at all?

**Blind teams.** A blind team picks its asks without looking at its hand: at each point it puts all the asks in
an order, and the player makes the first that its hand allows. Its calls may still depend on its hand. A team
that loses nothing by being blind has no need to signal with its asks.

- **In A, B and E a blind team loses nothing**, at every limit tried (E at four asks was not, nor D at six or seven).
- **In D it loses 1/180**: half of the first team's 1/90 at four asks. At five, either team loses by being blind:
  the first 1/180, the second 1/450.

**Why D needs a message.** Three hits put all six cards in one team's hands. Then one of its players, drawn by
lot, must say who holds each card. The three that were won are public. The asker's own card never was, so a
teammate who holds one of the last three cannot tell the asker's from the other teammate's, unless the choice
of asks told it. With a rule agreed beforehand it does, and both teammates know every card.

**One such rule fits in a sentence:** ask for the three cards after your own, going round. Whoever hears three asks in a row
knows the card before them. Played from all 720 deals it is worth exactly 1/90.

**Why asking blind loses exactly half.** A blind team goes down a fixed list, and the rules make it pass over the asker's own
card. If that card is one of the first three on the list, which is so half the time, everyone sees the gap and knows the card.
So even a team that never looks at its hand sends the message half the time. That is worth 1/180.

![Two trees side by side, for a team with a rule and a team that asks blind. Both begin with three hits, a chance of 1/60, and
then the player who has to call is drawn. With chance 1/3 it is the asker, who has to guess: worth 0. With chance 2/3 it is a
teammate. With the rule the teammate knows every card: worth 1, so 1/90 in all. Asking blind, the teammate saw a skip half the
time, worth 1, and otherwise guesses, worth 0, so 1/180 in all.](figures/message.svg)

*A right call is worth 1 and a wrong one −1, so a guess between two hands is worth 0.* (Drawn by `scripts/drawings.py`, which
plays both teams from every deal and refuses to draw unless the branches come to the solver's values,
[languages/tikz](../languages/tikz/README.md).)

So **deliberate signalling can be part of best play in a miniature with Fish's rules**, but here it is carried
by which real question is asked, not by a question known to fail. This was not one of the results planned for: it
came out of the comparison with blind teams.

What the paper may say from this is decided in D172.

**What RQ2's score sees of it.** The score ([leakage.md](leakage.md) §1) on the solution found, in bits an ask:

| Miniature | First team | Second team | Both teams blind |
| --- | --- | --- | --- |
| D, 4 asks | 0.14 | 0 | 0 |
| D, 5 asks | 0.18 | 0.05 | 0 |
| A, B and E, all limits asked about | 0 to 0.05 | 0 | 0 to 0.03 |

- **It rises where the message is needed**, and is close to 0 where it is not.
- **It misses part of the message.** The score asks what an observer learns who knows the lottery, but not which
  plan was drawn. Teammates know the plan. A pair with a private rule could tell each other much more than the
  score shows.
- These depend on which best lottery the linear program finds. The costs above do not.

Everything in §5 and §6 is in [misses.json](misses.json), from:

```
uv run python scripts/misses.py --workers 2 --json docs/misses.json
```

It takes two to three hours with two workers, nearly all of it on E.

## 7. Checks

`test_mini.py` plays whole random games of Fish in this engine and the real one side by side, comparing every
hand, turn, score and legal ask. It does the same for D from the real position. A miniature with two sets is
followed move by move through a run-out, a tie and every refusal, and the sizes are compared with every game
of A, B and D listed whole, to four, six and two asks.

`test_teams.py` checks the solver and the games it is given:

- **Known values**: matching pennies, and Kuhn poker's −1/18 to the first player [2].
- **Every joint plan listed** and solved in one linear program, for 60 random games between two teams of two
  and for B with one ask, by code that shares nothing with the best reply.
- **By hand**: A with three asks is 1/3 · 1/2 = 1/6. B with three is 1/3. D with four is
  1/5 · 1/4 · 1/3 · 2/3 = 1/90, where 2/3 is the final guess: the asker chooses between two equally likely
  hands, and its two teammates know every card, given the message of §6.
- **The games beside the engine**: the same careless play is worth the same on each deal in both.
- **Symmetry**: keeping every history apart gives the same values, and swapping the teams gives the negative.

`test_misses.py` checks the questions: which asks are certain misses, by hand; blind play against every order of
the asks, in 40 random games; the slope at two sizes of prize; and leakage for policies scored by hand. The
1/60 also has a second route: the slope of §5 comes from a game with nothing banned, and is above 0 only there.

`scripts/fast_teams.py` checks the Rust of §3 beside this solver, outside the test suite. On 333 solved games and 300
random ones no best reply differs by more than rounding. Of ten mistakes planted in the Rust, every one was seen, and
none got a wrong value past the proof ([languages/rust](../languages/rust/README.md)).

`scripts/exact_teams.py` checks the Julia of §3 on the values above worked out by hand, on the same random games, and
on poor lotteries, whose bounds are far apart. A fault in the Julia could make its bounds meet at a wrong fraction,
as planted mistakes showed, so the script also insists that they are this solver's. Neither program checks how a
miniature is built. `test_mini.py` and the games beside the engine do.

## References

1. McMahan, H. B., Gordon, G. J. and Blum, A. (2003). Planning in the presence of cost functions controlled by an
   adversary. *Proceedings of the 20th International Conference on Machine Learning*, 536–543.
2. Kuhn, H. W. (1950). Simplified two-person poker. In *Contributions to the Theory of Games*, volume 1,
   97–103. Princeton University Press.
3. Mills, H. D. (1956). Marginal values of matrix games and linear programs. In *Linear Inequalities and Related
   Systems*, 183–193. Princeton University Press.
