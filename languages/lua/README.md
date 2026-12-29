# Numbers filled in by Pandoc, in Lua (LG19)

Each number in a text is a name, and Pandoc looks it up in its results file while it builds. How to use it, and what a trial on
one of our own pages found, is in [docs/numbers.md](../../docs/numbers.md).

| File | Holds |
| --- | --- |
| [numbers.lua](numbers.lua) | the program that Pandoc runs |
| [example.md](example.md) | a short text with names for numbers |
| [example-numbers.txt](example-numbers.txt) | where each of them is |

## Running it

It needs [Pandoc](https://pandoc.org) 3.1 or later, which has Lua inside it. From the top of the repository:

```bash
pandoc languages/lua/example.md --lua-filter languages/lua/numbers.lua -t plain
uv run python scripts/fill_numbers.py trial
uv run python scripts/fill_numbers.py plants
```
