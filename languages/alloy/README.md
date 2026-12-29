# The smallest games that split, in Alloy (LG10)

What the table has seen is not always all that everybody knows that everybody knows. Alloy looks for the smallest
games in which it is not. What came of it is in [docs/common.md](../../docs/common.md) §8.

| File | Holds |
| --- | --- |
| [split.als](split.als) | what a deal, an ask and a split are, the questions, and checks of the model on itself |

[`scripts/smallest_split.py`](../../scripts/smallest_split.py) writes every deal of a size below the model, puts one question at
a time, and compares the answers with the expected ones and with Python.

## Running it

It needs Java 17 or later and the jar of Alloy 6.2.0, from [alloytools.org](https://alloytools.org/download.html). Its
SHA-256 is `6b8c1cb5bc93bedfc7c61435c4e1ab6e688a242dc702a394628d9a9801edb78d`.

```bash
uv run python scripts/smallest_split.py --alloy org.alloytools.alloy.dist.jar
uv run --with python-sat python scripts/smallest_split.py --alloy org.alloytools.alloy.dist.jar --long
```

The first takes about two minutes. The second adds three slow questions, about half an hour in all.

## Three things that made it fast enough

- **The deals are written out.** Alloy could find them itself, but then it looks for them again in every question.
- **`apart` and not `split`.** Common knowledge is "reached by any number of steps", which Alloy says in one sign. To
  look for a split it is quicker to ask for a group of deals that no step leaves. Two checks show that it is the same.
- **One choice of hand sizes at a time.** They are public, so deals with other sizes are never in question.
