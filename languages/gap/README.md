# The symmetry groups, in GAP (LG4)

GAP is a program for working with groups. It checks that the changes of names the rules cannot tell apart are the
ones we say, and counts the deals that are truly different. What came of it is in
[docs/symmetry.md](../../docs/symmetry.md) §8.

| File | Holds |
| --- | --- |
| [groups.g](groups.g) | the card group and the seat group from a few generators, and questions about them |
| [deals.g](deals.g) | how many deals are truly different, by writing them out and by averaging over the group |

[`scripts/groups.py`](../../scripts/groups.py) writes the library's own lists in front of them, runs them, and compares
every answer.

## Running it

It needs GAP 4.16.1, which conda-forge has as `gap-defaults`.

```bash
uv run python scripts/groups.py --gap gap
uv run python scripts/groups.py --gap gap --fish
```

The first takes a few seconds and compares 55 answers. The second also counts the deals of the whole of Fish, in about
three minutes, and compares 57.

## Three things to know when reading it

- **GAP counts from 1.** Seat 0 is point 1, and card 0 is point 1.
- **It reads from left to right.** `a * b` is a, then b. In the library `a.compose(b)` is b, then a.
- **A deal is a set of hands with each seat's point in its hand.** So one permutation moves cards and seats together.
