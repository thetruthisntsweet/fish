-- Every field in the file, however deep. The list to hold it to is in docs/corpus.md §7.
-- [] stands for the entries of a list. What a rejected input holds is not listed: it is kept as it
-- came, and @unread_input in counts.sql shows the odd ones.

SELECT DISTINCT replace(substr(node.fullkey, 3), '[0]', '[]') AS field
FROM (
    SELECT json_group_structure(json) AS shape
    FROM read_json_objects(
        getvariable('export'), format = 'newline_delimited', maximum_object_size = 268435456
    )
) AS whole, json_tree(whole.shape) AS node
WHERE node.fullkey <> '$' AND node.fullkey NOT LIKE '%.input_%' AND node.fullkey NOT LIKE '%]'
ORDER BY field;
