-- One row for each game with what decides where it belongs (docs/corpus.md §6). Run tables.sql first.

-- The split: the first 8 bytes, read as a number, of the SHA-256 of 'fish-partition-v1', then the
-- partition seed, then the game's seed, each seed as 8 bytes with the largest first.
CREATE OR REPLACE MACRO eight_bytes(n) AS unhex(lpad(to_hex(n::UBIGINT), 16, '0'));
CREATE OR REPLACE MACRO split_point(seed) AS (
    '0x' || left(
        sha256(
            encode('fish-partition-v1') || eight_bytes(4550962349483549771) || eight_bytes(seed)
        ),
        16
    )
)::UBIGINT;
CREATE OR REPLACE MACRO split_of(seed) AS CASE
    WHEN split_point(seed) < 12912720851596686131 THEN 'train'
    WHEN split_point(seed) < 15679732462653118873 THEN 'validation'
    ELSE 'test'
END;

CREATE OR REPLACE TABLE game_sets AS
WITH people AS (
    SELECT
        game,
        count(person) AS people,
        count(*) FILTER (WHERE cohort) AS held_out,
        count(agent) > 0 AS bot_at_start,
        coalesce(bool_or(note = 'yes'), false) AS note_yes,
        coalesce(bool_or(note IN ('declined', 'unanswered')), false) AS note_missing
    FROM seats
    GROUP BY game
),
handed_over AS (
    SELECT DISTINCT game FROM server_log WHERE type = 'handover'
)
SELECT
    game,
    CASE
        WHEN held_out = people THEN 'cohort-test'
        WHEN held_out > 0 THEN 'mixed'
        ELSE split_of(seed)
    END AS set,
    -- the first step a corpus game fails on the way to the primary set (docs/selection.md)
    CASE
        WHEN completion <> 'finished' THEN 'unfinished'
        WHEN matchmaking <> 'solo' THEN 'room'
        WHEN bot_at_start OR handed_over.game IS NOT NULL THEN 'bot'
        WHEN note_yes THEN 'note_yes'
        ELSE 'primary'
    END AS step,
    note_missing
FROM games
JOIN people USING (game)
LEFT JOIN handed_over USING (game);
