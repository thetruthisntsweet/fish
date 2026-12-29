# The corpus in SQL (LG18)

Reads the released corpus into four tables and counts what the datasheet reports, with nothing of Fish installed. A start for
readers, and what came of the comparison with our Python, are in [docs/corpus-sql.md](../../docs/corpus-sql.md).

| File | Holds |
| --- | --- |
| [tables.sql](tables.sql) | the file as four tables: games, seats, actions and server log |
| [sets.sql](sets.sql) | which set each game is in, and how far it gets towards the primary set |
| [counts.sql](counts.sql) | the datasheet's counts, one named query each |
| [fields.sql](fields.sql) | every field that is in the file |

They are written for [DuckDB](https://duckdb.org) 2.0.1. Set `export` to the file first, then run `tables.sql`, and
`sets.sql` before `counts.sql`. `fields.sql` needs only `export`.
