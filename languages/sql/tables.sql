-- The corpus as four tables (LG18). Written from docs/corpus.md and docs/determinism.md §8.
--
--     SET VARIABLE export = 'corpus.jsonl';   -- or corpus.jsonl.gz
--     .read tables.sql
--
-- The file has one game on each line. A list in it (seats, actions, server log) becomes a table with
-- one row for each entry, numbered from 0 as in the documentation.

CREATE OR REPLACE TEMP TABLE record AS
SELECT *
FROM read_json(
    getvariable('export'),
    format = 'newline_delimited',
    maximum_object_size = 268435456,
    columns = {
        corpus: 'VARCHAR',
        ruleset: 'VARCHAR',
        action_encoding: 'VARCHAR',
        -- a seed goes up to 2^64 - 1, more than BIGINT holds, so it is written as text
        seed: 'VARCHAR',
        outcome: 'VARCHAR',
        winner: 'TINYINT',
        game: 'STRUCT(id VARCHAR, month VARCHAR, completion VARCHAR, matchmaking VARCHAR,
                      cohort_table BOOLEAN, server_commit VARCHAR, protocol_version INTEGER,
                      bot_delays VARCHAR)',
        seats: 'STRUCT(person VARCHAR, cohort BOOLEAN, agent VARCHAR, memory VARCHAR, k INTEGER,
                       note VARCHAR,
                       consent STRUCT("version" VARCHAR, us_resident_adult BOOLEAN,
                                      agrees BOOLEAN, no_outside_communication BOOLEAN))[]',
        actions: 'STRUCT("type" VARCHAR, seat TINYINT, target TINYINT, card TINYINT,
                         set_id TINYINT, chosen TINYINT, holders TINYINT[])[]',
        causes: 'STRUCT(seat TINYINT, timer VARCHAR)[]',
        times: 'BIGINT[][]',
        log: 'JSON[]'
    }
);

CREATE OR REPLACE TABLE games AS
SELECT
    game.id AS game,
    seed::UBIGINT AS seed,
    ruleset,
    game.month AS month,
    game.completion AS completion,
    game.matchmaking AS matchmaking,
    game.cohort_table AS cohort_table,
    game.server_commit AS server_commit,
    game.protocol_version AS protocol_version,
    game.bot_delays AS bot_delays,
    outcome,
    winner
FROM record;

-- Who sat down. A seat a bot took over later is in server_log, as a 'handover'.
CREATE OR REPLACE TABLE seats AS
SELECT
    game.id AS game,
    n - 1 AS seat,
    seats[n].person AS person,
    seats[n].cohort AS cohort,
    seats[n].agent AS agent,
    seats[n].memory AS memory,
    seats[n].k AS k,
    seats[n].note AS note,
    seats[n].consent."version" AS consent_version,
    seats[n].consent.us_resident_adult
        AND seats[n].consent.agrees
        AND seats[n].consent.no_outside_communication AS consent
FROM record, range(1, len(seats) + 1) AS numbers(n);

-- Times are in microseconds since the game started. Exactly one of by_seat and by_timer is set.
CREATE OR REPLACE TABLE actions AS
SELECT
    game.id AS game,
    n - 1 AS seq,
    actions[n]."type" AS type,
    actions[n].seat AS seat,
    actions[n].target AS target,
    actions[n].card AS card,
    actions[n].set_id AS set_id,
    actions[n].chosen AS chosen,
    actions[n].holders AS holders,
    causes[n].seat AS by_seat,
    causes[n].timer AS by_timer,
    times[n][1] AS received_us,
    times[n][2] AS sent_us
FROM record, range(1, len(actions) + 1) AS numbers(n);

-- after_actions: how many actions had been applied when it happened.
CREATE OR REPLACE TABLE server_log AS
SELECT
    game.id AS game,
    n - 1 AS row_number,
    log[n]->>'type' AS type,
    (log[n]->>'seat')::TINYINT AS seat,
    (log[n]->>'after')::INTEGER AS after_actions,
    (log[n]->>'at_us')::BIGINT AS at_us,
    log[n] AS entry
FROM record, range(1, len(log) + 1) AS numbers(n);

DROP TABLE record;
