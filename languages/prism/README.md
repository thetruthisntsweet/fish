# The lock as a chain, in PRISM (LG5)

Bots that remember little can lock a game: every ask misses, and it ends only if enough sets are proved or a team runs
out of cards. This is the chain of [docs/dy1.md](../../docs/dy1.md) §5 in PRISM's language. What came of it is in §9 there.

| File | Holds |
| --- | --- |
| [lock.prism](lock.prism) | the chain |
| [run.py](run.py) | puts questions about it to Storm, and works nothing out itself |

[`scripts/lock_chain.py`](../../scripts/lock_chain.py) asks the questions and compares the answers with DY1's formula and
with the games.

## Running it

[Storm](https://www.stormchecker.org) is a model checker that reads PRISM's language. It comes with the Python package
`stormpy` 2.0.0, which `uv` fetches for the run.

```bash
uv run --with stormpy==2.0.0 python scripts/lock_chain.py
```

That takes about a minute. It has not been run in PRISM itself, which should read the file as it is:

```bash
prism lock.prism -pf 'P=? [F<=600 "over"]' -const need0=2,need1=2,held0=2,held1=1,rate=0.001
```
