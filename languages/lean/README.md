# The ring theorem, in Lean (LG7)

EL1's theorem says when the public view splits into groups of deals that nobody can tell apart from the inside. Here it
is proved in Lean 4, step by step. What came of it is in [docs/common.md](../../docs/common.md) §10.

| File | Holds |
| --- | --- |
| [Ring.lean](Ring.lean) | the definitions and the theorem. Read this one to see what is proved |
| [Count.lean](Count.lean) | counting cards, and going round a ring |
| [Loops.lean](Loops.lean) | loops of seats, and passing one card along each step |
| [Rings.lean](Rings.lean) | the first half: a ring splits the deals |
| [Only.lean](Only.lean) | the second half: nothing else does |
| [Theorem.lean](Theorem.lean) | both together, and one or two seats |
| [Small.lean](Small.lean) | programs for small positions, proved to answer what the definitions say |
| [Run.lean](Run.lean) | reads positions and answers |
| [Lock.lean](Lock.lean) | in a lock exactly one team can win ([docs/dy1.md](../../docs/dy1.md) §9) |

No library is used but the one that comes with Lean.

## Running it

It needs Lean 4.33.0, which conda-forge has as `lean4`. Give the folder that holds `lean` and `leanc`:

```bash
uv run python scripts/ring_lean.py --lean ~/miniforge3/envs/lean/bin
```

Lean checks the proof in a few seconds. The comparison on small positions takes about three minutes.
