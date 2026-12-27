# The game server's order of events, in TLA+ (LG9)

A model of one table of the website's game and the server around it ([docs/server.md](../../docs/server.md) §4 to §6),
and a checker, TLC, that tries every order in which presses, moves, votes, dropped connections, messages and
timers can come. The cards are left out: wherever the rules engine would decide something, every answer is tried.

What came of it is in [docs/server-model.md](../../docs/server-model.md).

| Module | Holds |
| --- | --- |
| `Table.tla` | the table and its timers |
| `Server.tla` | the server round it: connections old and new, inputs waiting their turn, what each page was last sent, the bots' waits, and the end |
| `Trace.tla` | follows runs of the real server through `Server.tla` |

What has to be true is at the end of the first two, numbered as in the LG9 plan (§5).

| Setup | What | States | Takes |
| --- | --- | --- | --- |
| `Table3.cfg` | three seats, two people and a bot, on the clock | 10,600 | 4 seconds |
| `Table4.cfg` | four seats, all people, on the clock | 488,853 | 1 minute |
| `Table6.cfg` | the real six seats, all people, timers in any order | 330,237 | 1 minute |
| `Server3.cfg` | the server: three seats, two people and a bot, two inputs waiting | 795,409 | 30 seconds |
| `Server4.cfg` | the server: four seats, all people, one input waiting | 18,661,740 | 9 minutes |
| `Server3Was.cfg` | the server as it was until D175 | stops | 1 second |

No order breaks a rule in the first five. `Server3Was.cfg` finds D175's late move, and with `NothingLate` taken out
of its last lines, D175's blank page: each in the fewest steps that show it. Three seats were also run with three
inputs waiting (4,564,678 states) and with people in every seat (7,485,616), and nothing was found.

A seat a bot takes stays the bot's, so a table that begins with people only reaches every mix.

**On the clock** each timer has a length in steps that keeps the real order (window 1, choice 2, assignment and
coming back 3, turn 4), and the server may notice a timer up to 4 steps late. **In any order** a running timer may run
out at any moment, which covers every length and every speed of player, bot and network, but not the checks
about time itself (line 5).

## Is it the real server?

`scripts/server_runs.py` plays random games on the server's own code: the hub, the game, the table, the rules
engine and the bots, with all six seats, a made-up clock, and no sockets or database. Pages open twice, close and
come back; moves arrive on time, late, or make no sense; and the loop reaches its timers on time or late. It writes
down the state after every step. `Trace.tla` then checks that each step is one the model allows, ending in that
state. If every step of the server is a step of the model, what holds for the model holds for the server.

- **2,000 games, 882,939 steps: every one is allowed** (seeds 20261221 and 20261222, 27 December 2026).
- **The server before D175** is refused by the mended model, and followed to the end by the model of the server as it
  was.
- **Mistakes planted in the real code** (20): 17 are refused at some step, or stop the server with an error. One
  changes nothing, since a later check refuses the move too. The model leaves the other two open: how long a timer
  runs, which `test_table.py` checks, and whether a bot decides to press, for which `test_game.py` gained a test.

The games met every way of changing phase that the rules have, but for two: none reached 1,000 asks, and only one
went into run-out on a call that timed out.

## Run it

It needs Java 11 or later and [tla2tools.jar](https://github.com/tlaplus/tlaplus/releases) (made with TLC2 of
27 December 2026, 52a6ba2). From this folder:

```
java -XX:+UseParallelGC -jar tla2tools.jar -workers auto -metadir /tmp/tlc -config Table6.cfg Table.tla
java -XX:+UseParallelGC -jar tla2tools.jar -workers auto -metadir /tmp/tlc -config Server3.cfg Server.tla
```

To follow the real server, from the top of the repository, with
[CommunityModules-deps.jar](https://github.com/tlaplus/CommunityModules/releases) as well (made with the release of
16 December 2026):

```
uv run python scripts/server_runs.py /tmp/runs.ndjson --runs 200
cd languages/tla && RUNS=/tmp/runs.ndjson java -Xss16m -XX:+UseParallelGC \
  -cp tla2tools.jar:CommunityModules-deps.jar tlc2.TLC -workers auto -metadir /tmp/tlc -config Trace.cfg Trace.tla
```

It takes about 2 minutes for 200 games. "Deadlock reached" there means that the server took a step the model does
not allow; the last state shown gives the run and the step before it.

"No error has been found" means that every state was reached and every check held. Otherwise TLC prints the shortest
order of events that breaks one.
