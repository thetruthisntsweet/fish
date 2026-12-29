# L1 in one line of APL (LG3)

L1 scales Layer 1's table until every seat's column adds up to its hand size. APL says that in one line. What came of
it is in [docs/l1.md](../../docs/l1.md) §9.

| File | Holds |
| --- | --- |
| [l1.apl](l1.apl) | the line, with its rule for stopping written out |
| [passes.apl](passes.apl) | the same scaling stopped where the Python stops, to count the passes |

[`scripts/l1_apl.py`](../../scripts/l1_apl.py) takes positions from bot games, runs both files on them, and compares every
table with the Python one.

## Running it

It needs Node and the npm package `apl` 0.1.15. The SHA-256 of `apl-0.1.15.tgz` is
`3016984971981a6a8d18bcc9f4b5b15de51ec9d29334064fe5c7f6ea56b630f4`.

```bash
npm pack apl@0.1.15 && tar xzf apl-0.1.15.tgz
uv run python scripts/l1_apl.py --apl package/lib/apl.js
```

That takes about five minutes.

## In another APL

This is the small case of docs/l1.md §3, for an APL where ≡ allows for rounding, such as Dyalog's:

```apl
L1←{n←⍺ ⋄ {t÷⍉(⌽⍴t)⍴+/t←⍵×(⍴⍵)⍴n÷+⌿⍵}⍣≡⊢⍵}
2 1 1 L1 4 3⍴1 1 0 1 1 0 0 1 1 1 0 1
```

It should show, to four places:

```
0.6983 0.3017 0
0.6983 0.3017 0
0      0.3966 0.6034
0.6034 0      0.3966
```

## Three ways this APL differs from the usual ones

- **≡ is exact,** so the line would seldom stop. `Same` in `l1.apl` is the usual rule written out.
- **A name set inside a function can change one outside it** that is spelled the same. So the script's names are not used
  in the programs. Before that was so, the pass counter read 1 every time.
- **`0÷0` is an error,** where the usual answer is 1. So a seat with no cards is given no column.
