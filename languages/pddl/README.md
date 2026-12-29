# The fewest asks to a split, for a planner (LG25)

How soon can everybody know more than the table has seen, and know that everybody does? What came of it is in
[docs/common.md](../../docs/common.md) §9.

| File | Holds |
| --- | --- |
| [fish.pddl](fish.pddl) | asking in full-size Fish, and the split in one set |
| [endgame.pddl](endgame.pddl) | the last two sets: a deal, a second one beside it, and asks that cannot tell them apart |

[`scripts/shortest_split.py`](../../scripts/shortest_split.py) writes the deals, runs the planner and plays its
plans in the real engine. The planner is [Fast Downward](https://www.fast-downward.org), from the Python package
index:

```bash
uv run --with up-fast-downward python scripts/shortest_split.py twelve
uv run --with up-fast-downward python scripts/shortest_split.py late --deals 10 --seconds 45 --tries 8 --workers 2
uv run python scripts/shortest_split.py rules --deals 40 --workers 2
cargo build --release --manifest-path languages/rust/endings/Cargo.toml
uv run python scripts/shortest_split.py endings --seconds 240 --workers 2
```

They take about 10 seconds, 12 minutes, 3 minutes and 25 minutes.

## What made it fast enough

- **The planner is told how to count.** Its own estimates are far too low here. It is given, for each card by
  itself, how many asks that card still needs. An ask is about one card, so the six numbers can be added, and they
  never ask too much. For seed 0 they add up to twelve before the first ask, so a plan of twelve is at once known to
  be the shortest.
- **The ring comes first.** The planner names the ring it is after before any ask, at no cost.
