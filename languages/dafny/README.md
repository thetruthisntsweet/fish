# Layer 1's method, in Dafny (LG8)

Layer 1 says which seats could hold each card. Here its method is written again in Dafny and proved right for every
position. What came of it, with the proof in plain words, is in
[docs/deduction.md](../../docs/deduction.md#the-method-proved-lg8).

| File | Holds |
| --- | --- |
| [Deals.dfy](Deals.dfy) | what a position is, when a deal fits, and what has to be answered. Read this one to see what is proved |
| [Slow.dfy](Slow.dfy) | a program that lists every deal |
| [Left.dfy](Left.dfy) | the first half: what the fast program leaves out is impossible |
| [Named.dfy](Named.dfy) | the second half: what it names is possible |
| [Search.dfy](Search.dfy) | the fast program |
| [Run.cs](Run.cs) | reads positions and answers |

## Running it

It needs Dafny 2.3.0, Z3 and Mono. Ubuntu has all three as packages: `dafny`, `z3` and `mono-mcs`.

```bash
uv run python scripts/proved_layer1.py --small 20000 --games 48
uv run python scripts/proved_layer1.py --small 2000 --games 8 --plants
```

The first has the proof checked and compares both programs with the Python, in about three minutes. The second plants six
mistakes, one at a time, and takes about as long. A newer Dafny has not been tried.
