# Review of the statistics, 29 December 2026

Two scripts by the external statistician who reviewed the confirmatory tests and their simulation. He is a mentor of the
primary researcher, had no part in the project before, and asked not to be named. He gave both scripts under the Apache
License 2.0, this repository's own. They are kept byte for byte as he sent them on 30 December 2026, so the formatters
leave this folder alone.

| Script | What it shows | SHA-256 begins |
| --- | --- | --- |
| `check_rosters.py` | The informative "null" of the SS1 extension was not one ([ss1x.md](../../docs/ss1x.md) §10), and the registered tests miss dependence through shared tables. Uses this repository's estimator on scores and rosters of its own | `dbaf9a08530c8f88` |
| `check_cr2_example.py` | For two players and two games with a correlation of 0.5 within players, the CR2 two-way variance is expected to be 7/9 of the true one (0.2917 against 0.375). Uses nothing of this repository | `50d83506af79444c` |

```bash
uv run python reviews/2026-12-29-statistics/check_rosters.py        # about a minute
uv run python reviews/2026-12-29-statistics/check_cr2_example.py
```

Run here on 30 December 2026, both gave the figures of his review. What came of it: decisions D182 and D183, and
[shared-tables.md](../../docs/shared-tables.md).
