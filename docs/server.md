# The game server

How the website's server plays a game (T3.1, T3.2, T3.3): the website itself, consent and
signing in, matchmaking, the website's rules around the engine, the messages, what is written
to the database as a game is played, and how a game that cannot go on ends.
The rules are the Canonical Ruleset v1.2 ([rules.md](rules.md)); what is recorded is
[corpus.md](corpus.md). The server is the `fish-server` package, which is not published.

## 1. The pieces

| Module | Does | Touches |
|---|---|---|
| `table` | one game under website mechanics: presses, windows, the timers, people and bots | nothing: times are passed in |
| `game` | one game in progress: who is sent what, pings, the bots, rows to write | nothing: times are passed in |
| `lobby` | the solo queue and group rooms | nothing |
| `protocol` | every message, as Pydantic models (the client's types are generated from them) | nothing |
| `signin`, `auth`, `mailer` | signing in with an emailed link | the database, Resend |
| `study` | the texts a site can show, and each one's last day to withdraw | nothing |
| `consent`, `withdraw` | acceptances of the consent screen, withdrawals | the database |
| `games` | writing a new table's game, seats and seat flags; endings; the sweep | the database |
| `hub` | connections, the lobby and the games in progress, on one event loop | sockets, the database |
| `pages` | the web client's pages and files (`client/dist`) | files |
| `app` | the HTTP endpoints and `/ws` | |

Everything that decides something (the table, the game, the lobby) does no input or output,
so the tests drive it on a fake clock and check every rule exactly; the hub and the app only
move messages and rows.

## 2. The website, consent and signing in

The server serves the web client itself (`fish_server.pages`; the image builds it): `/`,
`/account`, `/information`, `/terms` and `/privacy` are its `index.html`, never cached, and `/assets/` its files,
cached for good since their names change with their contents. One address for the pages, the
endpoints and `/ws` means the session cookie needs nothing more. Any other path is 404.

The client (`client/src`) holds every text a site can show, word for word
(`study/texts.ts`). `/` shows the consent screen to anyone not signed in, and again to a
player whose accepted text is no longer the one shown; nothing is sent or stored before
Continue, and No thanks sends nothing. `/information` shows the text a participant accepted,
with its confirmations, and `/account` the version accepted, "Withdraw from the study" (asked
twice) and Sign out. `/terms` and `/privacy` show the terms of use and privacy policy this site
shows (`legal/legal.ts`; T3.8), agreed to on the consent screen with the study information.
The footer links them all. `GET /study`
gives the version this site shows (`FISH_CONSENT_VERSION`: `v1.0`, or `v1.0-pilot` on
staging), the version of the terms of use and privacy policy agreed to with it
(`terms_version`, T3.8: `FISH_TERMS_VERSION`, by default `v1.0`, or `v1.0-pilot` on a site
showing a pilot text), the last day its participants can withdraw on the website
(`withdraw_until`), and whether they still can (`withdrawal_open`). The versions a site can show, and their last
days, are `fish_server.study`; the server refuses to start with any other.

1. `POST /auth/link` with `{"email": …, "consent": {"version": …, "terms_version": …,
   "us_resident_adult": true, "agrees": true, "no_outside_communication": true}}` emails a
   link (Resend on Render; printed in the server's output locally). It answers 202 whether or
   not the address has played before, and 422, storing nothing, for an acceptance of another
   version of either text or with a box unticked.
   Someone signing in again sends `"consent": null`.
2. The link opens `/sign-in`, a page with one button. Opening it uses nothing: mail scanners
   open links in emails by themselves.
3. Pressing the button posts to `/auth/verify`, which uses the link (once, within 15 minutes)
   and starts a 30-day session in the `HttpOnly` cookie `fish_session`.
4. The first sign-in from an address makes a player: the next sign-up number, and the
   held-out cohort drawn from it at once ([corpus.md](corpus.md) §2.1). Using a link records
   the acceptance it carries (`fish_server.consent`).

Only SHA-256 hashes of links and sessions are stored. Limits: 3 links per address in 15
minutes, 10 requests per network address an hour, and 90 emails a day from the whole server
(`FISH_SIGNIN_DAILY_LIMIT`), under Resend's free 100. `GET /auth/me` says whether a cookie
signs in and where the player stands with the study (the versions of the text and of the
terms shown and last accepted, whether withdrawn, whether they may play); `POST
/auth/sign-out` ends the session.

- **A new version** of the text (Consent Screen §2.8), or of the terms (`fish_server.study.TERMS`
  and `FISH_TERMS_VERSION`): each player accepts the consent screen again, with `POST /consent`,
  before their next game. Each acceptance records both versions; one made before there were
  terms (migration 0007) has none, so it is made again.
- **Withdrawing** on the website: `POST /withdraw` with `{"confirm": true}`, until the end of
  the text's last day in US Eastern time (14 February 2027; 31 March 2027 for the pilot), and
  409 after. By email: in the `fish-staging` (or production) **Shell**,
  `python -m fish_server.withdraw <address>`, which has no deadline: you decide by hand.
  Either way it is a record of its own, made once and never undone; every game the person
  played leaves the corpus at the next export, and they cannot play again.
- **Requests about an address** (T3.8): `python -m fish_server.contacts` shows what is held
  about it, corrects it, or deletes it with its sign-in links and sign-ins; and on 31 March
  2027 deletes every address and sign-in record (`forget-everyone`). It connects as the owner,
  since the server's login may only add to these tables ([runbooks/requests.md](runbooks/requests.md)).
- **Who may play:** only a player whose latest acceptance is of the current text and terms,
  and who has not withdrawn, may join the queue or a room; anyone else is told why.

## 3. Matchmaking

- **Solo:** `join_queue`. There are two queues, the held-out cohort's and everyone else's, so
  cohort players meet only each other. The six who have waited longest form a table; one
  from the cohort queue is a *cohort table*.
- **Group:** `create_room` returns a six-character code (no I, O, 0 or 1); five more join
  with `join_room`. The client shows the code and a link that carries it, `/?room=CODE`
  ([client.md](client.md) §3). A group table is never a cohort table.
- `leave` stops waiting. A player waits in one place at a time, and not while seated. A `leave` from someone already
  seated, whose table formed as they pressed it, is not answered: the lobby would hide their table (D176).
- Seats are drawn with the operating system's randomness, and so is each game's seed.

A table needs six people. Bots never fill an empty seat: they only replace a person who has
left (R.8.4; Research Plan §5; D95).

## 4. The website's rules

The engine has no clock (R.8.6). `Table` adds the website's mechanics and decides no rule
outcome itself (D23):

- **Presses** (R.8.3). Call is always live: a press names a set and opens a 1-second window
  with the presser's declaration; presses inside the window declare too. An action sent
  during a window is discarded and the sender told. Presses during an assignment, a choice
  or run-out are rejected (R.6.2).
- **Stale presses** (R.8.7). A press carries the last event its player saw; it is rejected
  only if a newer event scored its set or moved one of its cards.
- **Timers** (R.8.5): window 1 s, assignment 30 s (R.4.3), choice or vote 15 s (R.5.2), turn
  60 s (R.8.4). Each timer's outcome is recorded at its deadline, and an input first lets
  every timer due by its arrival fire. The turn timer stops for a window, an assignment or a
  choice, and every new turn starts a fresh one.
- **People and bots** (R.8.4). A person away for 30 seconds, or who lets the turn timer run
  out, is replaced by a bot for the rest of the game and released to the lobby. A bot waits
  before every action (R.8.8), drawn from the game's seed and its delay table
  (`fish_server.bots`, `fish_agents.delays`; determinism.md §2): 1.5 to 4 seconds on the
  pilot site, and on the study's as long as the pilot's people took for that kind of decision
  (D118). The table's version is recorded with the game (`games.bot_delays`). Each wait is a
  `bot_delay` row, marked dropped when
  the game moved on before it ended, after which a new one is drawn. The bot is B1 (`b1-v1`)
  remembering the latest 8 events (D95): shown every view its seat is shown from the moment
  it takes the seat, choosing among the actions the website allows (on a turn, only asks),
  with its random choices from the game's `bot_policy` stream, so bots play the same from
  the same seed.
- **Coming back** (R.8.4). A person who reconnects within 30 seconds is sent their seat's
  update at once: the game where it stands, what they may do, and the timers, the turn timer
  having kept running while they were away. One who comes back later, or after their game
  ended without them, is told once ("A bot took over your seat while you were away…", "Your
  game ended while you were away.") and shown the lobby. Opening Fish in a second tab moves
  the game there, shows it at once, and closes the first. The same goes for a person who is back before the
  server has noticed that they were gone (D175).
- **Too late** (R.8.4). An input handled after its sender's seat went to a bot is dropped. Due timers fire
  first, so a move that waited in the queue past the deadline is not played as the bot's (D175).
- **Bots press Call** (R.8.8). After every event, and when it takes a seat, each bot decides
  whether to press: B1 presses for a call it can prove. Once its wait has passed it presses,
  if no window, assignment, choice or run-out is in progress; otherwise the decision is
  dropped (a dropped `bot_delay` row). An event before then replaces the decision, so a bot
  never declares in someone else's window. A bot whose turn offers no ask holds only whole
  sets (R.3.2), so it can always prove one, and presses it (R.9).
- On a turn the current player may only ask: a call starts with a press, like anyone's (R.4.3).

## 5. Messages

Over `/ws`, which needs the session cookie. JSON, every message with a `type`, unknown fields
refused ([`protocol.py`](../packages/fish-server/src/fish_server/protocol.py), protocol 3).

| Client | | Server | |
|---|---|---|---|
| `client_hello` | first, with `protocol_version` | `server_hello` | the versions it runs |
| `join_queue`, `create_room`, `join_room`, `leave` | the lobby | `lobby` | waiting for what, with how many |
| `press` | `set_id` and `seen` | `update` | the seat's `fish-view-v1` view, `actions`, `pressable`, `timers`, `bots` |
| `act` | an action index (`fish-action-index-v1`, from the player's seat) | `rejected` | `illegal`, `stale` or `malformed`; `discarded` in a window |
| `pong` | the `ping`'s nonce | `ping` | every 5 s (R.8.7), numbered 1, 2, 3 for each seat on its own |
| `note_answer` | `yes`, `no` or `declined` | `note_question` | after a game the rules ended, to each person still in it: "Did you take notes during this game?" (`v1`) |
| | | `error` | `protocol_version`, `bad_message`, `not_signed_in`, `not_now` |

Their other fields:

| Message | Fields |
|---|---|
| `join_room` | `code`, the room's six characters |
| `act` | `index` |
| `press` | `seen` is the `number` of the last event the player saw, or `null` before the first |
| `ping`, `pong` | `nonce` |
| `note_question`, `note_answer` | `version` and `text`; `answer` |
| `lobby` | `waiting` (`solo`, `group`, or `null` when waiting for nothing: at first, and after a game or a `leave`), `code` (a room's, else `null`), `people` waiting |
| `rejected` | `reason`, and `discarded`, true for an action sent during a window |
| `error` | `code`, and `message`, in words for the player |
| `update` | each of `timers` has a `name` (`window`, `assignment`, `choice` or `turn`) and `ms_left`; `bots` lists seats |

On a turn, an empty `actions` means that no ask is left, and the player has to press Call.

The view's own `legal` list is the environment's mask; a website client offers exactly
`update.actions` and `update.pressable`.

A seat is sent an `update` only when what it shows has changed: its view, actions,
pressable sets or bots, or when a timer starts, stops or moves. The time left alone doesn't
count. So a declaration in a window, or a vote in a choice, reaches only the seat that made
it (R.8.3, R.5.2). A reconnection or a rejected input gets the state as it is now regardless,
and a person whose seat is handed to a bot gets a last one. Why, and everything else the server
sends: [leaks.md](leaks.md).

## 6. What is written, and when

When a table forms: its `games` row and six `seats` rows. Then, as the game is played, every
action (with its cause and its received and sent times, microseconds since the game started
on the server's monotonic clock) and every server log row (connections, round trips,
rejections, handovers), in order, from a writer thread so the database never holds up a
game. When the rules end the game: its `game_endings` row, after the last action. The export
(`python -m fish_server.corpus_export`) reads all of it back as `fish-corpus-v2` records.

Games are held in the one server process's memory, so a game that cannot go on ends
`abandoned` (corpus.md §3), and its players are told why:

- **A deploy or restart:** every player's connection closes with code 1012 (service
  restart), which the client shows as the server restarting; the server then stops every
  game, writes what it has, and ends it `abandoned`. Deploying during real games cuts them
  off, so deploy between game nights: the study's site only by a tag, outside 7:30 – 10:30
  pm on game nights ([runbooks/launch.md](runbooks/launch.md) §4).
- **Nobody left:** once a bot has replaced every person (R.8.4), the game stops at once
  and ends `abandoned`. A table of bots would play on unwatched, and with last-8 memory often
  to 1,000 asks (D85); it would never enter the corpus.
- **The database unreachable:** each write is retried for about a minute; if it never
  succeeds, the game is stopped and nothing more of it is written.
- **A crash**, or a stop the server could not write: the game has no ending. At start and
  every minute the server marks `abandoned` each game with no ending that is not running in
  it and has written nothing for five minutes. A live game writes every few seconds, so the
  old server's games during a deploy are never caught.

Before an ending is written, the game's stored actions are checked for a gap; a game whose
log could not replay it ends `abandoned`, whatever the rules said.

**The server's own logs** (Render keeps them 7 days) hold no IP addresses, email addresses or
sign-in links, as the privacy policy says (Terms and Privacy §2, §4; `fish_server.logs`).
Uvicorn's access log is off (`--no-access-log`): it would name each visitor's real address,
since `--proxy-headers` gives the server that for the sign-in limit, and each whole URL,
including `/sign-in?token=…`. Instead each request gets one line: method, path, status and
time (`GET /sign-in 200 3 ms`; a WebSocket when it closes, `WebSocket /ws 101 912345 ms`).
Every line from any logger is also scrubbed of anything shaped like an email address, an IP
address or a token in a URL, which covers an error that quotes data, and the database engine
leaves values out of its errors (`hide_parameters`). The server's own messages use the
`fish_server` logger, never `print`.

## 7. Trying it

Locally: start the database, build the client and start the server ([setup.md](setup.md)),
open http://127.0.0.1:8000, accept the consent screen and give any address. The server prints
the sign-in link instead of emailing it; open it and press the button.

On staging, sign in in a browser with a real address, copy the `fish_session` cookie's value
from the developer tools, and run:

    uv run python scripts/try_server.py https://fish-pilot.thedefinitivesanjeevexperience.com --session <value>

It checks the page, `/study`, `/health`, `/health/db` (the database reachable, and at this
checkout's newest migration, so run it from an up-to-date main), `/auth/me` and the socket
(hello, lobby, a room made and left) and prints PASS. UptimeRobot checks `/health` and
`/health/db` every 5 minutes and emails when either fails
([runbooks/monitoring.md](runbooks/monitoring.md)).

## 8. How it is checked

`test_table.py` (every website rule, on a fake clock, and random games that must be corpus
records), `test_protocol.py` (the view mirrors `fish-view-v1` exactly; strict parsing),
`test_signin.py`, `test_consent.py` (acceptances, new versions, withdrawals, who may play),
`test_lobby.py`, `test_bots.py` (bot waits from the seed, R.8.8), `test_game.py` (handovers to
B1, its waits and presses, a game nobody is left in, and random whole games with every bot
action after a wait and every bot-pressed call right), `test_hub.py` (retries, stopping, the
sweep, the note-taking question), `test_endings.py` (endings only on a whole log; the sweep never touching a live
game), `test_ws.py` (real WebSockets, a real database: coming back on one's turn, mid-call
and mid-vote, and after a bot took the seat), and `test_end_to_end.py`: the real
server on a real port, and six people who accept the consent screen, ask for a link over
HTTP, use it, connect with the cookie, are matched by the solo queue, play a whole game and
answer the note-taking question. The export reads the game back as a corpus record that
replays to the same end with every seat's flags and note, and leaves it out once one of them
withdraws. A second test stops the server mid-game, as a deploy does: every connection closes
with 1012 and the game ends `abandoned`. A third has one person leave early: B1 takes their
seat, the other five finish, and the record has the handover, the bot's waits and actions.
A fourth has all six press Call on one set in the same instant: one window opens, every
press is a declaration that no other seat is shown, an ask sent inside the window is
discarded and its sender told, the call that proceeds is the first of the six in the
window's R.8.1 priority order (not the first to arrive), and a press that had not seen an ask
moving a card of its set is rejected as stale (R.8.7). The actions written replay to the
same call.

The website: `test_pages.py` (the pages and files served, nothing else) and `test_study.py`
(every text the server knows is in the client, with the same last day); the client's own
tests (`npm --prefix client test`: the texts against Consent Screen §1 and §4, every screen
against a stand-in server); and `test_browser.py`, which `pytest -m browser` runs after the
client is built: the real server and database, driven in Chromium at phone width. The key
points fit on the first screen in both texts, and one person accepts, signs in by the emailed
link, rereads the text, withdraws and signs out, with the database checked at each step.

For D175, `test_ws.py` opens a second tab on the player's own turn, and `test_game.py` sends moves that are
handled just after the deadline. For D176, `test_ws.py` presses Leave as the table forms.

**Every order of events** (LG9). A model of one table in TLA+ was tried in full: no order of presses, moves, votes,
connections and timers breaks a rule of §4 or leaves a player stuck, for up to four seats with messages and all six
without. The real server's steps in 2,000 random games are all steps of that model ([server-model.md](server-model.md),
which also says what to do after a change to the server).

**A crowd with bad connections** (LG14). Up to 300 made-up players on real connections, who vanish, fall silent, come
back and open Fish twice, and a server that is killed, stopped or cut off from its database ([crowd.md](crowd.md)).
