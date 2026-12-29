# Players who ask at random, in ProbLog (LG23)

Beside H1a stands a reference: what could be learned about hidden cards if people asked at random (D164). Here it is told
as a story, with no formula, and ProbLog works the chances out. What came of it is in
[docs/placebo.md](../../docs/placebo.md) §9.

| File | Holds |
| --- | --- |
| [asker.pl](asker.pl) | the story: an even deal, and players who pick evenly among their legal asks |
| [run.py](run.py) | runs it on cases, and adds up the ways it can have gone |

[`scripts/random_asker.py`](../../scripts/random_asker.py) writes the cases and compares the answers with ours.

## Running it

It needs the Python packages `problog` 2.3.0 and `pysdd` 1.0.7, which `uv` fetches for the run.

```bash
uv run python scripts/random_asker.py
uv run python scripts/random_asker.py --real
```

On two cores the first took 11 minutes and the second 37. `--share 0.1` runs a tenth of the first, in about two
minutes, and `--games 1` one whole game of each kind.
