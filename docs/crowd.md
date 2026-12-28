# A crowd with bad connections (LG14)

People lose their signal, close laptops and open Fish twice. Here hundreds of made-up players do all of that, on
purpose, to the real server over real connections. Whatever they do, does every game end properly, with a record that
can be trusted?

**The short answer.** Yes, apart from one fault in the live server, which is mended (D176). A player who pressed Leave
as their table formed was shown the lobby though they were seated, and a bot could then take the seat.

Each player is a small Elixir process that can be killed at any moment. How they are written and how to run them is in
[languages/elixir](../languages/elixir/README.md). They only ever reach a server on the same machine, with a database of
its own. No person's game is involved.

## 1. A calm crowd

**A calm crowd,** in which nobody misbehaves: 300 players for 90 seconds, 50 tables at once. All 512 games finished by
the rules, every one exports as a corpus record, the integrity check passes, and the server logged no error.

**What the players were shown is what was recorded.** Each of the 206,930 views sent to a player is a view of its seat
at some point of the stored game, in the right order. Changing one view, swapping two, mixing up two players, hiding the
end from one, or losing a game's last move is each noticed.

**The page was not enough to write a player from.** [server.md](server.md) §5 named the messages but not all of their
fields, and those had to be looked up in the code. They are on the page now.

## 2. A bad crowd

Everyone has a bad connection. Every few seconds a tab is killed, falls silent, is opened twice, reads slowly, sends
nonsense, or leaves the queue as a table forms. What each player noted is then held to the server's own terms. They
are listed at the top of [scripts/crowd.py](../scripts/crowd.py): who may lose a seat and when, what someone who comes
back is told, and what is left once everyone has gone.

Five runs with 60 to 300 people made 445 games, 5,024 killed tabs and 7,374 returns to a game.

**What held.** Every game got an ending, every finished one exports and replays, and every view shown was recorded. No
seat went to a bot early, late or from someone who was there. Everyone who lost a seat was told. No connection was left
open, the server logged no error, and a calm crowd could play afterwards.

**One fault, now mended** (D176). A player who pressed Leave as their table formed was answered with the lobby, though
they were seated. The website then showed the lobby, and nothing brought the table back until something changed there.
If it was their own turn nothing did, so after 60 seconds a bot took the seat. It needs no crowd: it was made to happen
with six players.

**One thing to know.** Someone who joins and is gone within the same moment can still be dealt in, since the server
hears of it only after it has checked that they may play. With 60 people that takes 4 ms as a rule and 0.3 s at most,
and with 300 up to 1.3 s. A bot has the seat 30 seconds later, as if they had left just after the deal.

**The checks can fail.** Hiding what a tab was shown, or an ending, or the message about a lost seat, and moving a
handover 10 seconds, removing it or giving it to someone who was there, are each noticed.

## 3. The server's own bad days

Here the players behave, and something happens to the server while games are running. They come back and play on.

| What | Players | Games held then | What became of them |
| --- | --- | --- | --- |
| Told to stop, as by a deploy | 300 | 65 | 41 ended abandoned before it was gone, and 24 had just finished |
| Killed, as in a crash | 180 | 30 | all abandoned by the sweep, about six minutes later |
| No database for 10 seconds | 180 | 30 | all finished, with no move lost |
| No database for 100 seconds | 180 | 30 | all abandoned, and none stored as finished with a move missing |

- **A deploy:** all 300 players were sent code 1012, which the website shows as a restart.
- **After a crash** the last moves a player saw may not be stored. Such a game is never in the corpus.
- **Without its database** the server drops whoever tries to join or to open Fish, without saying why. Those already at
  a table notice nothing for about a minute. Answers to the question about notes are lost in that time, and count as
  unanswered.

**Memory.** 720 games on one server, 50 or so at a time: 90 MB at the start, 115 MB after 360 games, and 115 MB at the
end.

## 4. Would the crowd notice a fault?

The same crowd of 90 people was sent to other copies of the server.

| Copy | What the crowd reported |
| --- | --- |
| **The real server before D175** | 60 tabs shown nothing, which is D175's first fault, and 61 times D176's |
| A seat is never given to a bot | 61 people away too long who kept the seat |
| The bot takes the seat though its person is back in time | 89 people there who lost it |
| A game's ending is written before its last move | 22 people who saw a game end that is stored as abandoned |
| Leaving the page does not leave the queue | 4 people dealt into a game after they had gone |
| A connection is never forgotten | 49 people away too long who kept the seat, and more |
| The server as it is now | nothing |

D175's second fault, a late move played as the bot's, has a gap of a few milliseconds. The crowd did not show it.

## 5. What it does not show

- **It is random, not complete.** [LG9](server-model.md) tried every order of events at a small table. This tries many
  orders on the real thing. Each covers what the other cannot.
- **The website is left out.** What a browser or a phone does with what it is sent was read in its code for D176, and
  not tried.
- **So is the internet.** Both ends are on one machine. Render's own network may close or hold connections in ways this
  does not.
- **They are not people.** Random players answer in milliseconds and never think, so a game that takes people twenty
  minutes is over in seconds.
- **It is not independent.** The same assistant wrote the server and the crowd.

## 6. When the server changes

After a change to `table.py`, `game.py`, `hub.py`, `lobby.py` or `app.py`, before it is deployed:

```
uv run python scripts/crowd.py bad --players 180 --seconds 120
uv run python scripts/crowd.py stopped --players 180 --seconds 60
```

About 6 minutes for both. After a change to what is written, or when, also `killed` and the two cuts of §3. This goes
beside the 200 games of server-model.md §7. None of it runs in `check.sh`, since it needs Elixir.
