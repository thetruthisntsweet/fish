# Every order of events at a table (LG9)

The website's server takes presses, moves, votes, dropped connections and timers in whatever order they come. Its
tests try the orders someone thought of. This page reports what happened when a model of one table was written in
TLA+ and its checker, TLC, tried every order. How the server works is in [server.md](server.md); the model, and how to
run it, in [languages/tla](../languages/tla/README.md).

**In the server as it is now, no order breaks a rule or leaves a player stuck, for the tables that could be tried in
full.** In the server as it was until D175 the model finds two faults. The real server's own steps, in 2,000 random
games, are all steps the model allows.

## 1. What was modelled

- **The table:** the phases, who holds each seat, who is connected, and every timer.
- **Around it:** a player's newer and older connections, inputs waiting their turn, what each page was last
  sent, the bots' waits, and the end of the game.
- **Not the cards.** Where the rules engine would decide something, such as whether a call was right, every answer
  is tried. So the model allows all that a real table can do, and some things it cannot.
- **Time** in one of two ways. *On the clock*, timers keep the real ones' order and may be noticed late. *In any
  order*, a running timer may run out at any moment, which covers every speed of player, bot and network.

## 2. What was tried

| What | Seats | Time | Inputs waiting | States |
| --- | --- | --- | --- | --- |
| The table | 3, one a bot's | on the clock | | 10,600 |
| The table | 4, all people's | on the clock | | 488,853 |
| The table | 6, all people's | any order | | 330,237 |
| The server | 3, one a bot's | any order | up to 2 | 795,409 |
| The server | 3, one a bot's | any order | up to 3 | 4,564,678 |
| The server | 3, all people's | any order | up to 2 | 7,485,616 |
| The server | 4, all people's | any order | 1 | 18,661,740 |

In every one of these states, and at every step between them:

1. The turn timer runs exactly while a person has the turn, and never beside another phase's (R.8.4).
2. A seat a bot takes stays the bot's, and nothing its person sent is applied after that. Nobody loses a seat but by a
   turn that ran out or by being away too long (R.8.4).
3. A move sent during a window is never applied, and a window ends only when its time is up (R.8.3).
4. Each seat declares or votes at most once, and only if it may (R.4.3, R.5.2).
5. On the clock, a timer is recorded at its deadline, and the log never goes back (R.8.5).
6. Once nothing is waiting, every player's page shows the game as it is ([server.md](server.md) §4).
7. A bot moves only on the state it waited for, and never declares in someone else's window (R.8.8).
8. The game ends once, nothing happens after it, and everyone is let go ([server.md](server.md) §6).
9. Until then a timer is running, or the bot whose turn it is will move or press. So the game never gets stuck.

## 3. What it found

**Two faults, both mended by D175.** They were noticed while the server was being read to plan the model. The plan then
said that the model of the server as it was had to find both by itself, or it was leaving out too much. It did:

- **A late move played as the bot's,** in 5 steps: a move arrives, the server turns to it, the player's time proves to
  have run out, a bot takes the seat, and the move is applied.
- **A newer page shown nothing,** in 8: a player connects and is shown the game, opens Fish again, and the server, which
  counts them as connected, sends the new page nothing.

**A test that was missing.** A bot that takes over from someone who holds only whole sets has nothing to ask for, and
no timer runs on its turn. It must decide to press Call as it takes the seat, or the game stops for good. The server
does so, but no test would have noticed if it did not. `test_game.py` now has one.

**Nothing else.** No further fault was found, in the model or by the runs of §4.

## 4. Is the model the real server?

A model proves nothing about a server that behaves differently. So `scripts/server_runs.py` plays random games on the
real code (hub, game, table, rules engine and bots, all six seats, on a made-up clock), and the checker follows them.

- **2,000 games, 882,939 steps:** each is a step the model allows, ending in the state the model says.
- **The server before D175** is refused by the mended model, and followed to the end by the model of it as it was.

Only steps the games took are covered by this. They met every way of changing phase that the rules have, except the
end at 1,000 asks (R.8.2).

## 5. Would it notice a mistake?

| Planted in | Mistakes | Caught |
| --- | --- | --- |
| The model of the table | 16 | 16 |
| The model of the server | 19 | 19 |
| The real server's code | 20 | 17 |

Five of the first 35 got past the checks as first written, and the checks were tightened. Of the three in the real code
that were not caught, one changes nothing, since a later check refuses the move too. The model leaves the other two
open: how long a timer runs, which `test_table.py` checks, and whether a bot decides to press (§3).

## 6. What it does not show

- **The real six seats with messages were not tried in full,** nor four seats with two inputs waiting: there are
  too many orders. Six seats were tried for the table alone, and in the random games of §4. The rules treat seats
  alike, so a fault that needs more than four people is unlikely, but not ruled out.
- **Restarts, the database, the lobby's queues and real sockets are left out.** So is what a browser does with what it
  is sent.
- **The lengths of the timers** are only as good as the tests on them.
- **It is not independent.** The same assistant wrote the server and the model. Following the real server's games is
  what ties the two together.

## 7. When the server changes

After a change to `table.py`, `game.py` or `hub.py`, follow 200 of the new server's games
([languages/tla](../languages/tla/README.md), about 2 minutes). If a step is refused, either the change has a fault,
or the model has to follow it and be tried in full again. None of this runs in `check.sh`, since it needs Java.

Then send a crowd at it ([crowd.md](crowd.md) §6), which tries what the model leaves out: real connections, many
tables at once, restarts and the database.
