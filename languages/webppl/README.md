# Two strangers thinking about each other, in WebPPL (LG16)

An asker in Fish's last set thinks about what a teammate will make of its ask, and the teammate thinks back about why it was
chosen. In WebPPL one piece of reasoning can sit inside another, so the program reads much like that sentence. What came of
it is in [docs/strangers.md](../../docs/strangers.md).

| File | Holds |
| --- | --- |
| [strangers.wppl](strangers.wppl) | the levels of reasoning, at one position |

[`scripts/strangers.py`](../../scripts/strangers.py) writes a position above the program, runs it, and compares it with the
same model on tables.

## Running it

It needs Node and WebPPL 0.9.15, the newest, from 2022:

```bash
npm install --prefix /tmp/webppl webppl@0.9.15
uv run python scripts/strangers.py check --webppl /tmp/webppl/node_modules/.bin/webppl
```
