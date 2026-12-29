# Why a miss was certain (LG21)

A certain miss is an ask whose asker could have worked out that it would not hit. Layer 1 finds them all
([deduction.md](deduction.md)), but not why. This page gives the reason: the smallest set of past events that is enough,
and how long ago each was shown. Everything here is about bots. People's games wait for the frozen dataset.

**In short.** For random players and B0s, one event is enough in 85 to 88% of certain misses. The rest need up to eight.
A player that forgets and a player that never puts two events together can be told apart by these reasons, over many
asks. From one ask they often cannot.

## 1. Two reasons

**A short one.** Seat 0 holds three cards, and seat 4 asks it for the queen of clubs. Fifteen and
sixteen events back it had taken the 9 and the jack of diamonds. To ask for the jack it had to hold another high diamond,
and it did not have the 9 yet. That makes three high diamonds and no room for a queen of clubs. Two events are needed,
and the hand size on the screen.

**A long one.** Seat 0 holds the red joker and asks seat 3 for the 8 of spades. Four events say that seat 4 has it:

| Events ago | What happened | What it says |
|---|---|---|
| 29 | seat 0 asked seat 4 for the black joker, and missed | seat 4 does not have it |
| 25 | seat 0 asked seat 4 for the 8 of clubs, and missed | nor that |
| 8 | seat 2 asked seat 4 for the 8 of hearts, and missed | nor that |
| 7 | seat 4 asked seat 2 for the 8 of diamonds, and missed | nor that, but it holds something of the set |

Only the 8 of spades is left for it to hold. None of the four names the card or the seat that was asked.
[eight-of-spades.smt2](../languages/smt/eight-of-spades.smt2) is what Z3 was given for this one.

## 2. What counts as a reason (D179)

- **The pieces are events.** An event is remembered whole or not at all. An ask says that the asker did not have the
  card, that they held another of its set, and whether the other player had it. A call shows six holders.
- **Always known:** the rules, the asker's own hand, every hand size and the sets that are out. These are on the screen.
- **A card stays where it is unless it was seen to move,** and this is free. Otherwise "seat 3 took the queen 12 events ago"
  would need every event since, and every reason would be long. So a reason is the least that has to be remembered. It may
  be less than anybody used.
- **Of several that are equally small,** the one whose oldest event is the most recent, then the next oldest, and so on.
  About a third of certain misses have more than one (352 of 1,088).

## 3. How it is found

`scripts/reasons.py` writes one file for each ask in SMT-LIB, the common language of solvers like Z3: what the screen
shows, which always holds, and what each event said, which holds if that event is remembered. Then Z3 is asked whether the
ask could hit with these events remembered and no others. It is written from the rules and not from Layer 1.

Z3's first answer is enough but not always the smallest. So the search works from the other side. Take a set of events
that is not enough, and add more for as long as it stays so. Every reason needs an event from those left over. The next
set to try is the smallest with an event from each leftover found so far. When one is enough, no smaller one is.

**Checks.**

- **Z3 and Layer 1 agree** at all 1,986,674 questions about 12,817 asks in 160 bot games: each ask with the last 1, 2, 3 ...
  events remembered up to all of them, and every other legal ask with all of them and with the last.
- **No event can be dropped.** With any one of a reason's events forgotten there is a deal where the ask hits. Python holds
  that deal to the events that are left.
- **None is smaller.** For 1,018 of the 1,088 every smaller set was tried, one by one. The other 70 have more than 2,000
  smaller sets, and rest on the search.
- **Mistakes planted in a copy** were all noticed (six games):

| Mistake | Noticed at |
|---|---|
| "held another of its set" left out | 66 of 225 asks |
| a failed ask read as nothing | 191 of 225 asks |
| the hand sizes left out | 31 of 225 asks |
| a moved card taken to be where it was | 193 of 225 asks |
| Z3's first answer taken as the smallest | 7 of 48 certain misses |

## 4. The bots

Forty games of six random players, six B0s, six B1s and six B2s. B1 and B2 remember everything there, and make a certain
miss only when every legal ask is one. Such asks are *forced*. They are counted and then left out.

Then 150 games each for two players whose mistakes are known. Each sat in seat 0 with five full-memory B1s:

- **Forgets**: B1 with the last 8 events.
- **One at a time**: B1 that remembers everything but uses each event only by itself, with the screen.

| Players | Certain misses | Forced | 1 event | 2 | 3 | 4 or more | Oldest event, ago |
|---|---|---|---|---|---|---|---|
| random | 703 | 0 | 599 (85%) | 35 (5%) | 34 (5%) | 35 (5%) | 15 (6 to 31) |
| B0 | 336 | 1 | 295 (88%) | 16 (5%) | 14 (4%) | 10 (3%) | 11 (5 to 20) |
| B1 | 16 | 16 | | | | | |
| B2 | 33 | 33 | | | | | |
| forgets | 357 | 13 | 236 (69%) | 23 (7%) | 49 (14%) | 36 (10%) | 23 (14 to 43) |
| one at a time | 199 | 10 | 0 | 52 (28%) | 65 (34%) | 72 (38%) | 30 (18 to 51) |

The last column is the middle value, with the middle half in brackets.

- **Two of these had to come out,** and did. "Forgets" never missed what its last 8 events could show. "One at a time" never
  missed what one event could.
- **One event was enough:** this is forgetting, or not noticing. There was nothing to put together.
- **Several were needed:** it can be either. "Forgets" has 108 of these.
- **The registered memory test does not show the difference.** It asks whether the last event and the screen were enough. They
  were for neither player, ever, so both land wholly in "older".
- **Smallest is not always newest.** For 62 of the 1,088, a larger set of more recent events was enough too. The script
  keeps the shortest memory that would do beside each reason.
- **No call is in any reason.** A call shows six cards, and they leave play at once. What it says about the rest is in the
  hand sizes on the screen.
- **We expected the longest reasons near the end of a game,** where hand sizes count for more. For random players and
  "forgets" the share with several events is highest in the middle instead (36 to 19 cards left).

## 5. What it cannot show

- **What somebody was thinking.** It says what would have been enough.
- **Anything about people yet.** That needs the frozen dataset (T4.5), uses the training split only, is exploratory, and
  is shown once Dr. Hany has agreed. The registered memory test keeps its two groups.
- **How hard a reason is to see.** Three events in a row may be easier than one from long ago.

## 6. Running it

```bash
uv run python scripts/reasons.py check --games 40
uv run python scripts/reasons.py find /tmp/reasons.jsonl --games 40
uv run python scripts/reasons.py find /tmp/two.jsonl --games 150 --players forgets "one at a time"
uv run python scripts/reasons.py table /tmp/reasons.jsonl /tmp/two.jsonl
uv run python scripts/reasons.py plants --games 3
```

It needs Z3 (4.8.12 was used). On two cores the first takes about 15 minutes, the third about 12, and the others under two
each. The file each ask becomes is explained in [languages/smt](../languages/smt/README.md).
