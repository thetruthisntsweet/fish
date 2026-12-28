# Format

Plain text, one item per line, words separated by spaces. Numbers are decimal. Seats are 0-5;
team 0 is seats 0-2 and team 1 is seats 3-5; cards are 0-53 and sets 0-8, numbered as in
determinism.md section 6. In the input, empty lines and lines starting with `#` are skipped.

## Input

First line: `environment SEED` or `website SEED`, with 0 <= SEED < 2^64. If it is wrong the
program says so and stops with exit code 1. Every later line is `moves` or one action:

| Line | Meaning | When it is possible |
|---|---|---|
| `ask A O C` | seat A asks seat O for card C | stage `turn` |
| `declare S K` | seat S declares a call of set K | stage `window`; on the website also in stage `turn`, where it is the press that opens the window |
| `pass S` | seat S answers the window without declaring | environment, stage `window` |
| `call S K` | seat S calls set K without a window | environment, stage `turn`; both ways, stage `runout` |
| `assign S H0 H1 H2 H3 H4 H5` | caller S says who holds the set's cards 6K, 6K+1, ..., 6K+5, in that order | stage `assign` |
| `choose S T` | caller S gives the turn to seat T | stage `choose` |
| `vote S T` | seat S votes for seat T | stage `vote` |
| `close` | the window's second is over | website, stage `window` |
| `timeout` | the time for assigning, choosing or voting is over | website, stages `assign`, `choose`, `vote` |

These happen by themselves, as part of the action before, and have no line of their own:
an environment window opening (at the start, after an ask, after a choice) and closing (with the
sixth answer); a vote ending with the third vote; the selection of a run-out caller; the end.

## Output

There is one reply for the first line and one for each later line. Each reply ends with a line `end`.

* `moves`: every action possible now, one per line in the form above, in no particular order.
* A refused action, or a line that cannot be read: `refused REASON`. The position is unchanged and
  is not printed again.
* Otherwise the new position, always these 17 lines in this order:

```
way environment|website
seed SEED
hand 0 CARD CARD ...        (six such lines, seats 0 to 5; cards ascending; may be empty: "hand 0")
score N0 N1                 (sets scored by team 0 and team 1)
sets 0 SET SET ...          (the sets team 0 has scored, ascending; may be empty: "sets 0")
sets 1 SET SET ...
turn SEAT|-                 (the current player; - only when the game is over)
stage ...                   (see below)
windows N                   (windows opened so far, the open one included, and each selection
                             of a run-out caller included, from the moment of selection)
events N                    (numbered events so far; also the number of the next event)
asks N
result -|finished TEAM|unfinished
```

`turn` stays with the player whose turn it was during a window, an assignment, a choice or a vote.
In run-out it is the selected caller.

| Stage line | Meaning |
|---|---|
| `stage window A0 A1 A2 A3 A4 A5` | a window is open; each seat's answer: `-` none yet, `pass`, or the set declared. Its index is `windows` - 1 |
| `stage turn` | the current player is to act |
| `stage assign S K FROM` | seat S is to assign set K; FROM is `window`, `turn` or `runout` |
| `stage choose S CANDS E` | caller S is to choose among CANDS (seats, ascending, joined by commas: `0,2`); E is the call's event number |
| `stage vote T CANDS E V V V` | team T votes among CANDS after call event E; the votes so far of its three seats, ascending, `-` for none |
| `stage runout S` | the selected caller S is to name a set |
| `stage over` | the game is over; see `result` |

## Example

    website 0
    declare 1 3
    close
    assign 1 0 0 0 0 0 0
    vote 3 4
    timeout

The final reply has `turn 4`, `stage turn`, `score 0 1`, `windows 1`, `events 2`, `asks 0`.
