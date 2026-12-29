# GT2's slow step in Rust (LG12)

GT2 solves small versions of Fish exactly ([docs/miniature.md](../../docs/miniature.md) §3). Nearly all the time goes
on one step: finding a team's best reply to the other team's lottery over plans. `reply` is that step in Rust.
Everything else is still Python: the game, the linear programs, and when to stop.

| File | Holds |
| --- | --- |
| `reply/src/game.rs` | the game, as Python writes it to a file |
| `reply/src/solve.rs` | what a team can win from every history, and a plan that wins it |
| `reply/src/main.rs` | answers one question after another until it is closed |

**Also here:** `splits`, for LG10. It tries every way a small game of asks can go, and stops at the first position in
which the public view is not common knowledge and the cards form no ring ([docs/common.md](../../docs/common.md) §8).
It is written from the rules, apart from the Alloy and the Python:

```bash
cargo build --release --manifest-path languages/rust/splits/Cargo.toml
languages/rust/splits/target/release/splits 4 2 4 9 even  # seats, sets, cards in a set, most asks
```

**And** `endings`, for LG25. It looks for ends of games, two sets left, that split after few asks, and for legal runs
of asks to them. `scripts/shortest_split.py endings` runs it and plays each run in the real engine
([docs/common.md](../../docs/common.md) §9). Build it as above.

The rest of this page is about `reply`.

[`scripts/fast_teams.py`](../../scripts/fast_teams.py) is the Python side.

## The proof does not rest on the Rust

A value is proved by two best replies. If team 0 can earn at most v against one lottery of team 1's, and team 1 can
hold it to v, the value is v. The Rust could be wrong in two ways, and Python looks for both at the end:

- **A plan that is not a plan.** Every plan in the two final lotteries is played again by Python from the choices
  Rust says it makes. A type that does what it may not, two things or nothing stops the run, and so does a blind
  player that looks at its hand. The lotteries are then built from what Python saw, not from what Rust said.
- **A reply that is not the best.** Python finds the two last best replies itself. Those are the bounds.

So a fault in the Rust can leave the bounds apart, or stop the run. It cannot make them meet at a wrong value.

This is not an independent check of the Python solver. The Rust follows the same method and was written with the
Python in view. What checks the method is in docs/miniature.md §7.

## What came of it

On all 333 games behind the tables of docs/miniature.md §4 and §5 that Python had solved:

- **306 with up to 10,000 histories.** Python solved each, and Rust was asked for every best reply on the way.
- **27 larger ones.** Rust's replies were used, and Python redid about a tenth of them.
- **13,698 best replies compared.** The most any two differed in value is 3e-16. Rust's plan always earned that value.
  In 185 cases it was another plan, as good.
- **The values** are Python's to 4e-13, and those of the tables to the six places they give.

The slowest game solved before, *E, next call decides* with anyone calling and 3 asks, took 428 s once its tree was
built. It now takes 56 s, proof included, on the same machine.

**Random games.** In a miniature every branch is certain, so those games never test how the Rust handles chance. The
300 random games of GT2's own tests do. Rust and Python agree on those too, at 2,872 best replies.

## Mistakes planted on purpose

Ten mistakes were put into copies of the Rust, one at a time. Each was tried on 16 solved miniatures and 120 random
games. *Seen* counts the games where comparing Rust with Python, reply by reply, showed it.

| Mistake | Seen, miniatures | Seen, random games |
| --- | --- | --- |
| An action is never tried | 9 of 16 | 102 of 120 |
| The best split is one hand short | 4 | 15 |
| A relabelling is applied the wrong way round | 7 | 0 (they have none) |
| The chance of a branch is left out | **0** | 59 |
| The wrong sign for the other team | 16 | 120 |
| The plan returned is not the one that earned the value | 16 | 106 |
| The value reported is too low | 16 | 120 |
| A plan takes what the rules forbid | 16 | 52 |
| A plan is counted twice at an end | 16 | 120 |
| A blind player looks at its hand | 2 (of 4 with a blind team) | 17 (of 40) |

With none planted, nothing was seen. The zero in the fourth row is why the random games were added to the script.

**None of the ten got a wrong value past Python,** in 1,360 solutions. Each time the value was right, or the bounds
stayed apart, or the run stopped. Two were also tried on the largest game below. With an action never tried the
bounds were -0.9 and 1, and with the value too low they were -0.058 and -0.021. The true value, -1/30, is between
both pairs.

## Games Python could not reach

Each value is to the team that moves first, proved as above. Every bound is in
[docs/fast_teams.json](../../docs/fast_teams.json).

| Game | Histories | Value | Certain misses banned, first team / second | Muted, first / second |
| --- | --- | --- | --- | --- |
| E, next call decides, anyone may call, 4 asks | 121,252 | -1/30 | -1/30 / -1/30 | -1/30 / -1/30 |
| D, 7 asks | 73,463 | -1/120 | -1/120 / -1/120 | -1/120 / -1/120 |

So in both, banning or muting certain misses costs neither team anything. The two muted games of D were solved later,
with LG6, which proves all ten of these values as exact fractions ([languages/julia](../julia/README.md)).

With a thousand plans on each side the linear program became the slow step. `Core` in the script solves it on the
plans that matter and adds any other that would do better.

## Run it

From the top of the repository, with [Rust](https://rustup.rs) installed:

```
cargo build --release --manifest-path languages/rust/reply/Cargo.toml
uv run python scripts/fast_teams.py random
uv run python scripts/fast_teams.py time
uv run python scripts/fast_teams.py check --workers 2 --out /tmp/replies.jsonl
uv run python scripts/fast_teams.py new --out /tmp/new.jsonl
```

`random` takes a quarter of a minute, `time` about 3 minutes and `check` about an hour. `new` takes about two and a
half hours for all ten, and up to 4 GB. `check` and `new` go on from what is in `--out` if they are stopped.
