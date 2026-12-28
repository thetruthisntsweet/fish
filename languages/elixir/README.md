# Made-up players for the server, in Elixir (LG14)

Each player is one small Elixir process with a real WebSocket to a real Fish server on the same machine. It joins the
queue, answers pings, and takes random moves from those the server offers. [`scripts/crowd.py`](../../scripts/crowd.py)
makes an empty database, starts the server, sends the players in, and checks what was stored once they have gone.

| File | Holds |
| --- | --- |
| `socket.ex` | a WebSocket by hand: it can connect to 127.0.0.1 and nowhere else |
| `player.ex` | one player, written from [docs/server.md](../../docs/server.md) §5 |
| `person.ex` | someone with a bad connection, who opens, loses and reopens tabs |
| `board.ex` | where players leave room codes for each other |
| `notes.ex` | what every player did and was shown, written to one file |
| `crowd.exs` | starts them all and waits until they have gone home |

It uses no packages.

## Run it

It needs [Elixir](https://elixir-lang.org/install.html) and the local database ([docs/setup.md](../../docs/setup.md)).
From the top of the repository:

```
set -a; source .env; set +a
uv run python scripts/crowd.py calm --players 60
uv run python scripts/crowd.py bad --players 180 --seconds 120
uv run python scripts/crowd.py stopped --players 180 --seconds 60
uv run python scripts/crowd.py killed --players 180 --seconds 60
uv run python scripts/crowd.py cut --without 10 --players 180 --seconds 60
uv run python scripts/crowd.py cut --without 100 --players 180 --seconds 60
```

It drops its database when it is done. `--seconds` says how long new games go on starting; a bad crowd then has a minute
to finish. `killed` and the long `cut` take about 9 minutes, most of it waiting for the server's sweep. If Elixir is
not on the path, add `--elixir` and where it is.

## What came of it

One new fault in the live server, now mended, and otherwise good news: [docs/crowd.md](../../docs/crowd.md).
