# The corpus

What every website game records, how corpus membership and the analysis sets are worked out
from it, and what is released. This is the design T1.6 fixes before the server writes a
single game (T3.1, T3.2). Games logged in an older format cannot be fixed afterwards, so a
field the research questions need and this document does not list will never exist.

Section numbers below are cited by the code that implements them. The research questions,
analysis sets and the definition of response time are in the planning document (T1.1); the
rules are the Canonical Ruleset v1.2.

## 1. Principles

- **A game is its log.** The seed and the ordered engine actions reproduce every state
  (determinism.md §8). The log is at once the replay, the audit trail and the corpus
  record; nothing is stored that the log could contradict.
- **The engine decides, the server only keeps time** (D23). The server stamps every action
  with its own clock and records why it was applied. Every rule outcome comes from replay.
- **Nothing is decided by hand.** Corpus membership and every analysis set are computed from
  stored flags (§6). Withdrawing consent appends a row; the next export leaves the game out.
- **Written once.** Every table that records play or consent is append-only (D15, the
  `fish_forbid_change` trigger). A correction is a new row that supersedes an old one, never
  an edit.
- **Hidden information stays on the server.** The log holds every hand, because the seed
  does. Nothing derived from it reaches a client during play; the projection (D31) is the
  only way out.

## 2. Players

| Field | Meaning | Source |
|---|---|---|
| `player_id` | internal identifier, random, never shown | sign-up (T3.1) |
| `signed_up_at` | wall-clock time of sign-up | server |
| `signup_number` | 0, 1, 2, … in sign-up order | server |
| `cohort` | in the held-out cohort (§2.1) | frozen draw at sign-up |
| contact | email for sign-in links | sign-up; a separate table, never exported (§7) |

**2.1 Held-out cohort.** At sign-up, before a first game, a player is assigned to the
held-out cohort by a frozen draw (`fish_rules.cohort`, `fish-cohort-v1`): sign-ups are taken
in blocks of 20 by `signup_number`, and in each block 3 positions, drawn from stream
`cohort` of the cohort seed with the block number as the index, are in the cohort. This
gives exactly 15% at every multiple of 20 sign-ups (about 750 of 5,000), which a 15% coin
flip per player would only approximate, and nobody can choose their own assignment. The
cohort seed is a fixed 64-bit value held in the server's settings and published with the
frozen corpus, so the assignment can be checked. Cohort players are matched only with each
other (T3.1).

**2.2 Consent, seat flags and withdrawal.** As the Consent Screen (§3) and the Research
Plan (§6) set them out; three append-only tables (T3.2, replacing T1.6's first design, D68).

| Record | Fields |
|---|---|
| acceptance (`consents`) | `player_id`, `at`, `version` (the text shown: `v1.0`, or `v1.0-pilot` on staging), and the screen's three confirmations: `us_resident_adult` (lives in the US and is a legal adult there), `agrees` (to take part, including the CC BY 4.0 release), `no_outside_communication`. Written only when all three are ticked, so they are always true. No date of birth is stored. Also `terms_version`, the terms of use and privacy policy agreed to with it (T3.8; empty before them), never exported |
| seat flags (`seat_consents`) | for each person's seat, the version and the three confirmations, copied from that person's latest acceptance when the game starts, with the acceptance it came from |
| withdrawal (`withdrawals`) | `player_id`, `at`, `channel` (`website` or `email`); a record of its own, never a change to an acceptance, and not undone by a later one |

The age gate is the screen's first confirmation; nothing else about age is kept.

## 3. Games

| Field | Meaning | Used for |
|---|---|---|
| `game_id` | internal identifier | |
| `seed` | the game seed (64 bits) | replay; the hands |
| `ruleset`, `action_encoding`, `state_encoding` | versions the game was played under | replay (R.10.2) |
| `server_commit`, `protocol_version` | the code that ran it | reproducibility (T1.1 §5.5) |
| `bot_delays` | the version of the bots' delay table (R.8.8; `fish_agents.delays`): `uniform-1.5-4s-v1` on the pilot site, the pilot's percentiles on the study's | reproducibility: a game's bot waits follow from its seed and this |
| `matchmaking` | `solo` or `group` | analysis sets (§6) |
| `cohort_table` | the table was formed by cohort matchmaking | cohort test set |
| `created_at`, `started_at`, `ended_at` | wall-clock times | operations; release keeps the month only |
| `completion` | `finished` (R.7.1), `unfinished` (1,000 asks, R.8.2) or `abandoned` (the server stopped the game) | analysis sets |

`finished` and `unfinished` are *completed* games: the rules ended them. An abandoned game
stops part-way and is kept in the log but never enters the corpus. The server abandons a game
when it restarts, when it cannot write the game's log, and when a bot has replaced every
person in it, since nobody is left to play with (D97).

## 4. Seats

| Field | Meaning | Source |
|---|---|---|
| `seat` | 0–5 | |
| controller | a person (`player_id`) or a bot (`agent`, its version, e.g. `b1-v1`) | matchmaking |
| `memory` | `human` for a person; `full`, `last-k` with its k, or `none` for a bot (T2.8) | matchmaking |
| `bot_filled` | a bot held the seat from the start; derived from the controller, not stored. Never on the website, where bots only replace people (D95) | matchmaking |

**4.1 Handovers.** Under R.8.4 a person who does not act within the 60-second turn timer,
or does not reconnect within 30 seconds, is replaced by a B1 bot for the rest of the game
and does not reclaim the seat. The replacement is an appended *handover* row: the seat, the
new controller and its memory setting, the number of actions applied so far, the server
time and the reason (`turn_timeout` or `disconnect`). Who controlled a seat at any action is
therefore known exactly, and a game has a handover if any seat ever had one.

**4.2 The note-taking answer.** When the rules end a game (finished or unfinished), every
person who still holds their seat and is connected is asked "Did you take notes during this
game?" (question `v1`, T3.2). The answer is appended as `yes`, `no` or `declined`, with the
question's version and time. A person who leaves, or starts another game, before answering,
and a person whose seat a bot took, has no row (`unanswered`). Abandoned games ask nothing:
they never enter the corpus.

## 5. Actions and time

**5.1 The action log.** One append-only row per engine action, numbered 0, 1, 2, … in the
order applied, including the control actions the server applies itself.

| Field | Meaning |
|---|---|
| `seq` | position in the game's action list |
| `action` | the action as `fish-actions-v1` data |
| `cause` | `{"seat": s}` for an input from seat s, including the Call press that opens a window; `{"timer": t}` for the server's timers (`window`, `assignment`, `choice`) |
| `received_us` | when the input reached the server, or the timer fired |
| `sent_us` | when the update it produced was handed to the transport for every connected seat |

Both times are microseconds since the game started, on the server's monotonic clock, so they
are unaffected by clock adjustments; the game's wall-clock start is in §3. Received times
never go back, sent times never go back, and each action is sent no earlier than received.
Whether a person or a bot gave a seat input is not stored: the seats and handovers (§4)
decide it.

A Call press (R.8.3) is recorded as `OpenWindow`, when no window is open, followed by the
presser's `Declare`, both caused by the presser and with the same received time; a press
inside an open window is a `Declare` alone. Windows close only by the window timer, and
nobody passes on the website.

**5.2 Server log rows.** Things that happen but are not engine actions, each with the
number of actions applied so far and a server time (`at_us`), in an append-only table:

| Row | Fields |
|---|---|
| `rtt` | seat, the round trip in microseconds; every connected person is measured every 5 seconds (R.8.7) and after each reconnection |
| `rejected` | seat, the input as received, and why: illegal, a stale Call press, or malformed |
| `bot_delay` | seat, the delay drawn before a bot's action or Call press, and whether the decision was dropped because a window, assignment or choice had begun (R.8.8) |
| `connection` | seat, `connected`, `disconnected` or `reconnected` |
| `handover` | as §4.1 |

**5.3 Response time.** As defined in T1.1: from the moment a player could first act at a
decision point to the moment their action reaches the server, on the server clock. From the
log:

- the *start* of a seat's decision point is the `sent_us` of the action after which the seat
  could act and stayed able to act until it did (the deal counts as an action sent at 0);
- for a Call press, the start is the `sent_us` of the action that produced the most recent
  numbered event (determinism.md §8);
- the response time is the action's `received_us` minus the start; it belongs to the
  press's `Declare`, not its `OpenWindow`;
- it is computed only for a person's input: bot actions and timer actions have none.

No call-entry freeze (the assignment step, R.4.3) ever falls inside a decision point: only
the caller can act during one, and it ends with the call, a numbered event, so T1.1's rule
that the freeze is not counted holds without subtracting anything. A declaration window does
fall inside the current player's decision point, since they could press during it. A value
can be negative when an input arrived while the update it answers was still being sent.

The round-trip times beside it let an analysis allow for each player's network delay.
Response times are computed from the log by `fish_rules.corpus.response_times`, never stored,
so there is one definition.

Some response times are never shown to other players: a press that lost its window, who opened
it, and each vote. A model may be given only what everyone saw, which is
`fish_rules.corpus.public_waits` ([timing.md](timing.md)).

## 6. Membership and analysis sets

Membership is computed at every export from the seats' flags and the withdrawals
(`fish_server.corpus_export`, §7). The analysis-set flags that depend only on the game (completed, finished, solo, any bot, note answers,
cohort) are computed from the record itself by `fish_rules.corpus.analysis_flags`, so every
reader gets the same sets without trusting a stored copy.

- **Corpus game.** Completed (§3), played under the current ruleset version (games under
  another are analysed separately, R.10.2: only staging's test games were played under v1.1),
  started within the collection days, from opening night, 13 December 2026, to 14 February
  2027, by the Eastern date it started (D138; the study's site's `FISH_COLLECTION`: the site
  took tables from 8 December, and from 15 February it takes none), not excluded after a fault (`game_exclusions`: a recorded decision, with its reason,
  T4.4), at least one person played in it, every person's seat has its consent flags (§2.2),
  and nobody who held a seat in it has withdrawn. Flags are
  copied when the game starts, so accepting afterwards does not bring a game in. One
  withdrawal removes every game that person played, whole: their actions are part of every
  other seat's history.
- **Primary set** (T1.1): corpus games that finished (R.7.1), were joined through solo
  matchmaking, had no bot in any seat at any point, and in which nobody answered `yes` to
  the note-taking question.
- **Sensitivity sets:** group-joined games; games with a `yes` note answer; games with a
  handover to a bot (RQ1 only, bot actions not scored; no website seat is bot-filled). Games where some answers
  are `unanswered` or `declined` are counted and reported, and a second sensitivity run
  excludes them.
- **Cohort test set:** corpus games in which every person was in the held-out cohort.
- **Mixed games:** games with both cohort and non-cohort people (possible only through group
  joins) are in no set: not the cohort test set, nor training, validation or the
  in-population test set. They are counted and reported (D145).
- **In-population split:** every other corpus game, assigned to train 70%, validation 15%
  and test 15% in expectation by a hash of its deal seed, which every record carries and
  which never changes between exports (D141, D145; `fish_rules.partition`,
  `fish-partition-v1`): u = the first 8 bytes, big-endian, of SHA-256 of the ASCII bytes
  `fish-partition-v1`, then the partition seed 4550962349483549771, then the game's seed,
  each seed as 8 bytes big-endian; `train` if u < 12912720851596686131 (⌊0.70 · 2^64⌋),
  `validation` if u < 15679732462653118873 (⌊0.85 · 2^64⌋), `test` otherwise, in exact
  integer arithmetic. The partition seed is not drawn: it is the first 8 bytes, big-endian,
  of SHA-256 of `fish-partition-v1`, so nobody chose it and anyone can check it. A game's
  set depends only on its own seed and people, so adding, excluding or withdrawing a game
  moves no other game, and anyone can recompute the split from the released corpus. Two
  games with the same seed, which the integrity check `seeds` flags, always land in the same
  set, so one deal is never in both training and a test set. The realized sizes are
  reported. Until the loaders below are used, no human game is used for any model.
- **Locked test sets:** no behavioural analysis, outcome metric, model evaluation, feature
  selection, tuning or other research decision uses either test set before the S11 analysis.
  Backups, exports, integrity replays, eligibility checks and the monitoring of
  [collection.md](runbooks/collection.md) may read them (D141). Everything that trains,
  tunes, selects or evaluates a model reads human games through `fish_research.splits.load`,
  which refuses `test` and `cohort-test` unless it is passed `UNLOCK`, and refuses mixed
  games; `sizes` counts every set without unlocking, and `cohort_counts` counts each held-out
  player's games in the cohort test set, sorted and without pseudonyms, for the margin's
  projection (D147) and for monitoring. This guards against accidental use: a
  test checks that no source file but `fish_research.splits` names `UNLOCK` until the S11
  analysis is added as its one caller.
- **Synthetic set:** bot-only games are played under environment mechanics, not website
  mechanics, so they are not `fish-corpus-v2` records. Their format, `fish-synthetic-v1`,
  shares the game record of determinism.md §8 ([synthetic.md](synthetic.md)).
- **Frozen export and manifests (D144):** withdrawal closes at 23:59 Eastern on 14 February
  2027 (05:00 UTC on 15 February, when the website stops taking withdrawals); a request by
  email counts if received by then, and every request is processed by the end of 16
  February. The frozen export is the first taken after that, named by its SHA-256, and the
  released corpus is that file. Before it, human games are used only for development. Every
  model and recorded number behind a result, a decision or the release is trained or computed
  from the frozen export alone, starting from weights that have seen no human data, before
  any test set is opened. Each carries a manifest (`fish_research.manifest`,
  `fish-manifest-v1`): the export's name, date and SHA-256, the partition and sets it read,
  and the deal seed of every game it used (release ids are renumbered on every export, so
  they cannot serve; the seed is permanent, D145). `scripts/check_manifest.py` fails if any
  of those games is missing from the newest export (withdrawn, excluded after a fault or
  removed after the freeze), or, given the frozen export's SHA-256, if the manifest was made
  from any other file; it runs before any result is computed and again before release (D146).
  Interim exports and provisional models are deleted when replaced; a manifest holds no
  personal data and is kept with what it describes.
  A removal after the freeze (a player found to be under age) makes a new corpus version
  with a changelog; before S11 the affected models and numbers are recomputed, after it the
  change is reported as a deviation. Cross-play games follow the same rules with 31 March
  as the cut-off.

## 7. What is released

The export is one `fish-corpus-v2` record per game (`fish_rules.corpus`): the game record of
determinism.md §8, so `replay_record` still replays it, plus `corpus`, `game` (§3), `seats`
(§4; each person's with its `consent` flags, §2.2), `times` and `causes` (§5.1, one per
action) and `log` (§5.2). `fish-corpus-v1`, without the seat flags, was retired before any
game was recorded in it (D69).
`read_corpus_record` checks every field and replays the game; `corpus_record` writes one and
reads it back, so no writer can produce a record that does not read.

| Released | Coarsened | Never leaves the server |
|---|---|---|
| seed, actions, causes, versions; seat controllers, memory settings, handovers; matchmaking, cohort table, completion; each person's cohort flag, note answer and seat consent flags (the text's version and the three confirmations); action times and server log rows as microseconds since game start | the game date, to the month | email and contact data; internal player and game ids; wall-clock times; IP addresses, user agents; consent texts and attestation times |

One private file goes with the frozen export and is never released: which games share an evening, without dates or times
(`fish_server.evenings`, D192). It is deleted by 30 June 2027.

**Names in the file.** Every field, as it is written in a record. `[]` stands for the entries of a list. The file holds
nothing else, and `languages/sql/fields.sql` lists what is there.

| Field | Is |
|---|---|
| `corpus`, `ruleset`, `action_encoding` | the versions of this format, the rules and the actions |
| `seed` | the deal seed, as text: it can be larger than many programs' whole numbers |
| `outcome`, `winner` | how the rules ended the game: `finished` with team 0 or 1, or `unfinished` with none |
| `game.id`, `game.month` | `g-000001` and so on in this release, and the month it was played, `2026-12` |
| `game.completion`, `game.matchmaking`, `game.cohort_table` | §3 |
| `game.server_commit`, `game.protocol_version`, `game.bot_delays` | §3 |
| `seats` | six entries, seat 0 first: who sat down (§4) |
| `seats[].person`, `seats[].cohort`, `seats[].note` | the pseudonym, whether held out, and the note answer: `yes`, `no`, `declined` or `unanswered`. Empty for a bot |
| `seats[].agent`, `seats[].memory`, `seats[].k` | the bot's version, empty for a person; the memory setting, and its k if it is `last-k` |
| `seats[].consent.version`, `seats[].consent.us_resident_adult`, `seats[].consent.agrees`, `seats[].consent.no_outside_communication` | the seat's consent flags (§2.2) |
| `actions` | the actions in order, with `actions[].type`, `actions[].seat`, `actions[].target`, `actions[].card`, `actions[].set_id`, `actions[].chosen` and `actions[].holders` as each needs (determinism.md §8). Cards are numbers (determinism.md §6) |
| `causes` | for each action, `causes[].seat` or `causes[].timer` (§5.1) |
| `times` | for each action, when it was received and when the update was sent (§5.1) |
| `log` | the server log rows (§5.2), each with `log[].type`, `log[].seat`, `log[].after` (actions applied so far) and `log[].at_us` |
| `log[].rtt_us` | in an `rtt` row: the round trip |
| `log[].input`, `log[].reason` | in a `rejected` row: what came, as it came, and why it was refused. `log[].reason` is also why a `handover` happened |
| `log[].delay_us`, `log[].dropped` | in a `bot_delay` row |
| `log[].state` | in a `connection` row |
| `log[].agent`, `log[].memory`, `log[].k` | in a `handover` row: the bot that took the seat |

- **Players** appear under a pseudonym drawn at random for each release, the same for every
  game of that release and unrelated to any internal identifier, so per-player analyses
  (T1.1 §5.1, the most-frequent-players check) still work.
- **Consent** is in the record: each person's seat carries the flags it copied when the game
  started (Research Plan §6), and every released game passed §6.
- **Re-export.** A release is regenerated from the log, never edited. After a withdrawal,
  the next export simply leaves the game out.

**Running the export.** `python -m fish_server.corpus_export --out corpus.jsonl` writes the
corpus, one record per line in order of start time. Everyone who plays has agreed to the
CC BY 4.0 release, so this one export is both the research corpus and what is released. It
connects as the server's own login, which can only read and insert, refuses to overwrite a
file, and prints how many games it exported and why each one left out was left out: not
ended, abandoned, played under another ruleset, started outside the collection days, excluded
after a fault, no person played, a person's seat without consent flags, or a person who
withdrew. Its last line names the collection days it used (`any` where `FISH_COLLECTION` is
unset). Release game ids are `g-000001`, `g-000002`, … in that order. Every record is read
back before it is written; a stored game the log cannot reproduce stops the export with an
error instead. It builds and
writes one game at a time, so it needs little memory however large the corpus is: it runs on
the server's own instance during the study, beside games in progress. It writes under a
temporary name and renames the file when complete, so a failed export leaves no file. A name
ending `.gz` is gzipped. It prints the file's size and SHA-256, and `scripts/check_export.py`
checks a copy against them ([runbooks/backups.md](runbooks/backups.md)).

## 8. Who builds what

| Task | Part |
|---|---|
| T1.5 | the consent text and its versions (§2.2) |
| T1.6 | this design; the record format (`fish_rules.corpus`) and cohort draw (`fish_rules.cohort`); the tables; membership and export; the datasheet plan |
| T3.1 | writing players, games, seats, actions and server log rows; cohort matchmaking |
| T3.2 | consent, seat flags and withdrawals (§2.2); the logging pipeline and completion status |
| T3.3 | the consent screen, whose first confirmation is the age gate |
| T3.5 | handovers to B1 (`b1-v1`, last-8 memory), bot waits (`bot_delay`) |
| T4.4 | weekly integrity checks (`fish_server.integrity`) and the handover share |
| T4.5 | the freeze, the split seed, anonymisation |
| T7.1 | the release datasheet, following [datasheet-plan.md](datasheet-plan.md) |

## 9. Tables

`fish_server.db` defines the tables and migration 0003 creates them. A test checks that the
two agree. Every table but `player_contacts` is append-only (§1).

| Table | Holds | Becomes in the record |
|---|---|---|
| `players` | `player_id`, `signup_number` (from the `signup_numbers` sequence), `cohort`, `signed_up_at` (§2) | each person's pseudonym and cohort flag |
| `player_contacts` | the email address for sign-in links; the only table rows can be deleted from | nothing |
| `consents`, `withdrawals` | §2.2 | membership only (§6) |
| `seat_consents` | §2.2, one row per person's seat, written with the seats | membership (§6) |
| `games` | §3 except the ending; the seed as `numeric(20,0)`, since 64-bit seeds do not fit PostgreSQL's signed `bigint` | `seed`, versions, `game` |
| `game_endings` | `completion` and `ended_at`, one row written when the game ends | `game.completion`; a game with no row has not ended |
| `game_exclusions` | a game left out after a fault, with the reason and when (`fish_server.exclude`, migration 0009) | membership only (§6) |
| `seats` | the six controllers at the start (§4) | `seats` |
| `note_answers` | one row per seat that answered (§4.2) | the seat's `note`; no row is `unanswered` |
| `actions` | §5.1, with the cause as `cause_seat` or `cause_timer` | `actions`, `times`, `causes` |
| `server_log` | §5.2: `after_seq`, `at_us`, `seat`, `type`, and the type's own fields as `data` | `log` |

Check constraints repeat what a single row can show of the record format: seats 0 to 5, a
person's seat has memory `human` and no agent, `k` exactly when memory is `last-k`, exactly
one cause, an action sent no earlier than received, the allowed names of every enumerated
field. Whatever needs the whole game, such as legality and times never going back, is checked
by `fish_rules.corpus` when the record is read (subtask 4). A sign-up number drawn for a
sign-up that then fails is never reused, so the cohort is exactly 3 in every block of 20
numbers rather than of 20 players.
