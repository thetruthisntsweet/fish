# The corpus in SQL (LG18)

The corpus is one file with a game on each line ([corpus.md](corpus.md) §7). It can be read without Fish: a few lines of
SQL turn it into four tables. The same queries give the datasheet's counts a second time, beside those of our own Python.
Everything below was run on made-up games. The frozen export comes after T4.5.

## 1. A start for readers

DuckDB runs SQL on a file, with no server. With Python:

```bash
pip install duckdb
```

```python
import duckdb

db = duckdb.connect()
db.execute("SET VARIABLE export = 'corpus.jsonl.gz'")
db.execute(open("languages/sql/tables.sql").read())
print(db.sql("SELECT month, count(*) AS games FROM games GROUP BY month ORDER BY month"))
```

[tables.sql](../languages/sql/tables.sql) makes these:

| Table | One row for each | Holds |
|---|---|---|
| `games` | game | seed, month, how it ended, who won, how the players joined, versions |
| `seats` | seat in a game | the person's pseudonym or the bot, the note answer, consent |
| `actions` | action, in order | what was done, by whom, and when in microseconds since the start |
| `server_log` | row of the server's log | round trips, refused inputs, connections, bots' waits, seats a bot took over |

Seats are 0 to 5, and seats 0, 1 and 2 are a team. Cards are 0 to 53, six to a set
([determinism.md](determinism.md) §6). Five queries to try:

```sql
-- games in each month
SELECT month, count(*) FROM games GROUP BY month ORDER BY month;
-- asks in a game, on average
SELECT round(avg(asks), 1)
FROM (SELECT count(*) AS asks FROM actions WHERE type = 'Ask' GROUP BY game);
-- minutes a game takes, middle value
SELECT round(median(minutes), 1)
FROM (SELECT max(sent_us) / 60e6 AS minutes FROM actions GROUP BY game);
-- the ten cards asked for most
SELECT card, count(*) AS asks FROM actions
WHERE type = 'Ask' GROUP BY card ORDER BY asks DESC, card LIMIT 10;
-- people by how many games they played
SELECT games, count(*) AS people
FROM (SELECT count(*) AS games FROM seats WHERE person IS NOT NULL GROUP BY person)
GROUP BY games ORDER BY games;
```

**What SQL cannot say.** Whether an ask hit, whether a call was right, and how long somebody could have acted all need the
deal and the rules. `fish-rules` works them out from the same file (`fish_rules.corpus`).

**The sets.** Work on belief or play should use the sets of [corpus.md](corpus.md) §6 and not all games.
[sets.sql](../languages/sql/sets.sql) says which set each game is in, the split included, and
[counts.sql](../languages/sql/counts.sql) has the datasheet's counts.

## 2. Beside our own Python

SQL reads what the file says. Python replays every game and asks the project's own code: `analysis_flags`, `game_set`,
`sizes`, `participation`, and `left_out`'s steps. `scripts/corpus_sql.py` compares them on 447 games with no person in
them: 47 of a made-up crowd on the real server, exported by the real export ([crowd.md](crowd.md)), and 400 made up to have
what is rare. Those have mixed games, held-out tables, rooms, handovers, games stopped at 1,000 asks, and seeds at both ends of
the range.

- **All 19 counts agree,** down to each step on the way to the primary set and how many games each person played.
- **The split agrees at 100,000 seeds.** Seeds go up to 2^64 - 1. Many programs read numbers that large only roughly, and
  then a game lands in the wrong set, so the file writes seeds as text.
- **The file holds only the fields that corpus.md §7 names.** It did not name them all before. Now it does.

**Games left out before the corpus** (abandoned, withdrawn and so on) are not in the file, by design. Those counts stay
with `fish_server.left_out` ([selection.md](selection.md)).

## 3. Mistakes planted in a copy

| Mistake | Shows in |
|---|---|
| a game twice | nearly every count, and the two queries that should give nothing (`same_seed`, `same_game`) |
| a game missing | nearly every count |
| one note answer changed | the steps to the primary set, the note answers |
| a game's handovers removed | the steps, the handovers, people in a primary game |
| a person given a second name | people, games for each person |
| a field that should not be there | the list of fields |
| seeds read as ordinary numbers | the sets, the steps, what is counted for train |
| mixed games put with the held-out ones | the sets, the steps |
| a seat a bot took over not counted as a bot's | the steps, people in a primary game |
| only the actions named `Call` counted as calls | calls |

The first six are in the file and are seen because a count changes from what it was. A wrong file is wrong for SQL and
Python alike, so the two still agree on it. The last four are in the queries, and there the two part. The last is an easy
one to make: on the website a call begins with a press, and `Call` is only for run-out.

## 4. The one place for typed text

The website has no chat. But when the server gets a message that it cannot read during a game, it keeps the first 1,000
characters as they came, in a `rejected` row. No page of ours sends such a message. Somebody who writes to the server by
hand could put anything there, and it would be released. `unread_input` in counts.sql lists them. On 29 December 2026 the
copy of the export on the researcher's laptop had none. The query runs again on the frozen export, before anything is
released.

## 5. At the freeze

After T4.5 and before T7.1 the queries run on the frozen export, and both sets of counts go side by side. Until the S11
analysis, games and people are counted in every set, and asks and calls only for the whole corpus and for train
([corpus.md](corpus.md) §6). The queries are written that way.

## 6. Running it

```bash
uv run python scripts/corpus_sql.py make /tmp/made.jsonl
uv run --with duckdb==2.0.1 python scripts/corpus_sql.py compare /tmp/made.jsonl
uv run --with duckdb==2.0.1 python scripts/corpus_sql.py plants /tmp/made.jsonl
uv run --with duckdb==2.0.1 python scripts/corpus_sql.py count /tmp/made.jsonl
```

Each takes a few seconds. `make --crowd` puts a crowd's export first (`scripts/crowd.py --keep`, then
`fish_server.corpus_export`).
