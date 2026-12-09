# B2 exact-count prototype (scratch, November 2026)

The record behind D133 ([decisions.md](../../../../docs/decisions.md)): the prototype whose runs
gave the exact-count costs that T5.3 and the CC1 and A4 goals cite. It counts exactly the deals
consistent with Layer 1's constraints, and gives exact card marginals, set by set with an
"AtLeastOne" mask.

This is dated scratch code, kept unchanged so those figures can be checked. It is not library
code. Nothing imports it. Ruff, Pyright and pytest skip `packages/*/prototypes`, and CI never
runs it. T5.3 builds the real exact count in `fish-agents`, and T5.3's own tests replace
`check.py`. This folder stays as the record of the figures; don't delete it or update it to
match the repo.

| File | What it does |
|---|---|
| `count.py` | The exact count and marginals, in pure Python with exact integers. Reads Layer 1's own `Constraints` (`fish_rules.deduce.history`). |
| `count_np.py` | The same count vectorised with NumPy in float64 (relative error about 1e-15). |
| `check.py` | Correctness: closed forms at the deal, brute force on 400 small synthetic positions, and agreement with Layer 1's support on 2,702 real game positions. |
| `timing.py` | Times Layer 1 and the exact count at every decision point of random games, for every seat's view and the public view, with full memory and with the last 8 events. |
| `bound.py`, `bounds.py` | The worst-case number of hand-size states at one card (the CC1 bounds). Two versions of the same calculation; both give the same three numbers. |

## Running

From the repository root, with the workspace environment synced (`uv sync`):

```bash
cd packages/fish-research/prototypes/b2_count
uv run python check.py        # about 3 minutes
uv run python bounds.py       # a few seconds
uv run python timing.py 10    # about 25 minutes in pure Python
```

`timing.py` imports `fish_rules.deduce.games._recent`, a private helper. If that name changes,
adjust the import here rather than making the helper public for this script.

## Which numbers are cited

- **Seat view (9 ms median, 40 ms mean):** the `seat full marginals` row of
  `python timing.py 10`.
- **Seat view at the deal (about 185 ms):** the costliest single position; time `marginals` on
  a seat's constraints at the deal (`knowledge(new_game(seed), (), 0)`).
- **Public view (6–13 times that):** the `public full marginals` row divided by the seat row.
- **State bounds (55,252; 6,000; 11,606):** `python bounds.py`, which reproduces all three
  exactly.

The November figures came from a 10-game run on 17 November 2026, on a 2-core Intel Xeon
virtual machine at 2.10 GHz (exact chip model not shown), 7 GB of memory, Python 3.14.6, pure
Python on one core.
Timings depend on the sample of games and on the machine; the counts and bounds do not. D133
records a reference run of the same command at a known commit and machine.

## Runs at the commit that added this folder (9 December 2026)

```
deal closed forms: ok 126.24901296145188
brute force: 400 positions ok (246 feasible)
real positions: 2702 ok (support == Layer 1 at the anchor)
```

```
six seats, any sizes: (55252, (9, 9, 9, 9, 9, 9))
five seats, nine each: 6000
five seats, any sizes: (11606, (11, 11, 11, 11, 10))
```

`python timing.py 10`, about 27 minutes on a Linux x86-64 cloud machine (Intel Xeon at
2.30 GHz, 2 cores, Python 3.14.6). The ten games are fixed by their seeds, so this is the same
sample as the November run; only the machine differs.

```
10 playout games; times in ms per decision point
view    memory  what            n   median     mean      p90      p99      max
public  full    layer1        619     0.99     0.98     1.22     1.37     1.94   median    1.0x Layer 1
public  full    count         619    34.24   264.95   862.78  1517.94  1901.13   median   34.5x Layer 1
public  full    marginals     619    68.65   563.95  1796.79  3329.37  3969.14   median   69.2x Layer 1
public  last-8  layer1        619     0.83     0.84     1.39     1.77     2.38   median    1.0x Layer 1
public  last-8  count         619    80.89   293.16   946.54  1816.15  2176.22   median   97.7x Layer 1
public  last-8  marginals     619   172.79   635.62  2101.15  3651.36  4345.26   median  208.7x Layer 1
seat    full    layer1       3714     0.90     0.90     1.12     1.50     4.23   median    1.0x Layer 1
seat    full    count        3714     5.44    21.68    66.93   110.15   155.35   median    6.0x Layer 1
seat    full    marginals    3714    11.33    47.34   150.97   242.41   315.36   median   12.6x Layer 1
seat    last-8  layer1       3714     0.64     0.65     1.04     1.26     2.25   median    1.0x Layer 1
seat    last-8  count        3714    10.08    24.34    71.87   114.91   169.23   median   15.7x Layer 1
seat    last-8  marginals    3714    21.80    53.98   162.18   254.62   366.93   median   33.9x Layer 1
```

Seat view, full memory, marginals: median 11.33 ms, mean 47.34 ms (November: 9 and 40).
Public view over seat view: 6.1 times at the median, 11.9 times at the mean (November: 6–13).
Seat view at the deal, timed alone over the same ten seeds: median 281 ms (November: about 185).
Absolute times move by different factors at different positions, so measure any speed-up against
this prototype on the same machine.
