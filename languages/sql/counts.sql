-- The datasheet's counts, one query each (docs/datasheet-plan.md §2 and §3). Run tables.sql and
-- sets.sql first. A line that starts with "-- @" names the query after it.
--
-- The test sets are locked until the S11 analysis (docs/corpus.md §6). So games and people are
-- counted in every set, and what happened in the games only for the whole corpus and for train.

-- @games: games in the corpus
SELECT count(*) AS games FROM games;

-- @months: games by the month they were played in
SELECT month, count(*) AS games FROM games GROUP BY month ORDER BY month;

-- @versions: games by ruleset, server commit, protocol and the bots' delay table
SELECT ruleset, server_commit, protocol_version, bot_delays, count(*) AS games
FROM games GROUP BY ALL ORDER BY ALL;

-- @endings: games the rules ended with a winner, and games stopped at 1,000 asks
SELECT completion, count(*) AS games FROM games GROUP BY completion ORDER BY completion;

-- @joined: games by how their players joined, and whether the table was a held-out one
SELECT matchmaking, cohort_table, count(*) AS games FROM games GROUP BY ALL ORDER BY ALL;

-- @sets: games in each set
SELECT set, count(*) AS games FROM game_sets GROUP BY set ORDER BY set;

-- @steps: games in each set by the first step they fail on the way to the primary set
SELECT set, step, count(*) AS games FROM game_sets GROUP BY ALL ORDER BY ALL;

-- @primary_note_missing: primary games in which somebody did not answer the note question
SELECT set, count(*) AS games FROM game_sets
WHERE step = 'primary' AND note_missing GROUP BY set ORDER BY set;

-- @people: people in a corpus game, and in a primary game, by group (2 is the held-out cohort)
SELECT
    CASE WHEN cohort THEN 'group 2' ELSE 'group 1' END AS people,
    count(DISTINCT person) AS in_corpus,
    count(DISTINCT person) FILTER (WHERE step = 'primary') AS in_primary
FROM seats JOIN game_sets USING (game)
WHERE person IS NOT NULL
GROUP BY ALL ORDER BY ALL;

-- @games_each: how many people played how many corpus games, by group
SELECT people, games, count(*) AS persons
FROM (
    SELECT CASE WHEN cohort THEN 'group 2' ELSE 'group 1' END AS people, count(*) AS games
    FROM seats WHERE person IS NOT NULL GROUP BY cohort, person
)
GROUP BY ALL ORDER BY people, games DESC;

-- @seats: seats by who sat down in them
SELECT CASE WHEN person IS NOT NULL THEN 'person' ELSE agent END AS holder, memory, k,
    count(*) AS seats
FROM seats GROUP BY ALL ORDER BY ALL;

-- @handovers: seats a bot took over, by the reason
SELECT entry->>'reason' AS reason, count(*) AS seats, count(DISTINCT game) AS games
FROM server_log WHERE type = 'handover' GROUP BY ALL ORDER BY ALL;

-- @notes: answers to the note question, one for each person's seat
SELECT note, count(*) AS seats FROM seats
WHERE person IS NOT NULL GROUP BY note ORDER BY note;

-- @consents: people's seats by the version of the text they agreed to
SELECT consent_version, consent, count(*) AS seats FROM seats
WHERE person IS NOT NULL GROUP BY ALL ORDER BY ALL;

-- @play: asks, calls and Call presses, for the whole corpus and for train
-- A call is counted when it is assigned or the time to assign it runs out.
WITH counted AS (
    SELECT game, count(*) FILTER (WHERE type = 'Ask') AS asks,
        count(*) FILTER (WHERE type IN ('Assign', 'AssignTimeout')) AS calls,
        count(*) FILTER (WHERE type = 'Declare') AS presses,
        count(*) AS actions
    FROM actions GROUP BY game
)
SELECT 'corpus' AS games, sum(asks)::BIGINT AS asks, sum(calls)::BIGINT AS calls,
    sum(presses)::BIGINT AS presses, sum(actions)::BIGINT AS actions
FROM counted
UNION ALL
SELECT 'train', coalesce(sum(asks), 0)::BIGINT, coalesce(sum(calls), 0)::BIGINT,
    coalesce(sum(presses), 0)::BIGINT, coalesce(sum(actions), 0)::BIGINT
FROM counted JOIN game_sets USING (game) WHERE set = 'train';

-- @log: rows of the server log by kind, for the whole corpus
SELECT type, count(*) AS rows FROM server_log GROUP BY type ORDER BY type;

-- @same_seed: seeds that more than one game has (there should be none)
SELECT seed, count(*) AS games FROM games GROUP BY seed HAVING count(*) > 1 ORDER BY seed;

-- @same_game: game names used more than once (there should be none)
SELECT game, count(*) AS lines FROM games GROUP BY game HAVING count(*) > 1 ORDER BY game;

-- @unread_input: rejected inputs that no website page would send (there should be none).
-- An input is kept as it came, so this is the one place where somebody could have typed anything.
SELECT game, row_number, entry->>'reason' AS reason, left(entry->>'input', 60) AS input
FROM server_log
WHERE type = 'rejected' AND entry->>'reason' = 'malformed'
ORDER BY game, row_number;
