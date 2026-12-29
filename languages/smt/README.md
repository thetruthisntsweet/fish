# Why a miss was certain, in SMT-LIB (LG21)

Which past events show that an ask could not hit? Z3 is given what the asker was shown and says which of it is enough.
What came of it is in [docs/reasons.md](../../docs/reasons.md).

| File | Holds |
| --- | --- |
| [eight-of-spades.smt2](eight-of-spades.smt2) | one ask, as an example: the long reason of docs/reasons.md §1 |

[`scripts/reasons.py`](../../scripts/reasons.py) writes a file like this for every ask. It needs Z3 and nothing else:

```bash
z3 languages/smt/eight-of-spades.smt2
```

`unsat` means that the ask could not hit.

## Reading a file

- **`c51.0.3`** says that seat 3 held card 51 after it had moved 0 times. A card has one seat between two moves, and that is
  the whole of "a card stays where it is".
- **`e28`** says that event 28 is remembered. `(=> e28 ...)` is what it said, which counts only then.
- **`pbeq`** counts: exactly so many of these are true. It is Z3's own and not standard SMT-LIB, so another solver would
  need the sums written out.
- **The last line** asks whether the card could be with the player who was asked, with all events remembered. Leave some
  out of the list to see what they were worth.
