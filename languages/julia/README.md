# What the miniatures are worth, in exact fractions (LG6)

[docs/miniature.md](../../docs/miniature.md) proves each value to within a billionth. `exact.jl` proves it as a
fraction, in Julia, where fractions of any size are part of the language. It uses no packages.

| File | Holds |
| --- | --- |
| `exact.jl` | reads a game and a lottery for each team, and prints the two bounds they prove |

[`scripts/exact_teams.py`](../../scripts/exact_teams.py) solves the games and writes the files.

## How it works

1. A file holds the game, the few plans each team mixes, and how often it plays each. All of it is whole numbers.
2. Julia plays each plan by itself, from its choices. It refuses a plan that does what the rules do not allow, and
   weights that do not add up to exactly 1.
3. It finds the most each team can earn against the other's lottery, over every plan. If the two bounds are the same
   fraction, that is the value.

How the lotteries were found does not matter. Bad ones leave the bounds apart.

**Where the exact weights come from.** The linear program gives weights such as 0.2352941176. What settles them is
which plans it uses, and which plans of the other team hold it to the value and no more. That is a set of plain
equations, and `corner` in the script solves them in fractions.

**Whole numbers, and none can overflow.** Fractions are slow, so all are put over one denominator. The largest total
that could come up is worked out first, and decides whether 64 bits are enough, or 128, or numbers of any size.

**What it does not check.** The game itself comes from Python, so a mistake in how a miniature is built would go
unseen here. `test_teams.py` looks for those. The method is also the same as the Python's and the Rust's.

## What has been tested

- **By hand:** A with three asks is 1/6, B is 1/3, D with four is 1/90, and Kuhn poker is -1/18. All four come out as
  those fractions. D with a blind first team comes out as 1/180, the value the solver found.
- **300 random games** beside the Python solver, with chance moves, last guesses and blind teams. In 297 Julia's two
  bounds are the same fraction. In the other three they are 2 in a hundred million million apart at most. No value is
  farther than that from Python's.

- **Poor lotteries,** each a mix of three plans that are replies to nonsense, in ten miniatures. Best lotteries can hide
  a fault, since many ways of adding up a game agree on its value. Here the two bounds are far apart, and both are
  Python's to within rounding (6e-16).

## Mistakes planted on purpose

**In the input.** Each was tried on up to 111 games, and refused every time it broke a rule: a plan left out, weights
that add up to 1.000000001, a type that does what it may not, a type that does two things. A blind team given the
plans of one that sees was refused in the 15 of 35 games where those plans do look at the hand.

**In the Julia.** *Seen* counts the games where the bounds came apart, or were not Python's, or the run stopped.

| Mistake | Seen, 11 miniatures | Seen, 100 random games | Seen with poor lotteries |
| --- | --- | --- | --- |
| An action is never tried | 1 | 23 | yes |
| A deal is counted twice | 8 | 100 | yes |
| A last guess that knows the answer | 3 | 34 | yes |
| A whole number may overflow | 2 | 14 | no, the numbers are small |
| The wrong sign for the second team | 11 | 100 | yes |
| No averaging over relabellings | 0 | 0 | no |

- **A fault in the Julia can prove a wrong fraction.** With a deal counted twice, the bounds met at a wrong value in 67
  games. Only Python's own bounds showed it. So the script stops if the two differ by more than rounding.
- **The last row changes no answer.** Without the averaging a plan reaches some ends more or less often, but in 128
  plans tried over eight miniatures, the best the other team could do against it stayed the same.

## The figures the page rests on

| Game | Histories | Value | With certain misses banned |
| --- | --- | --- | --- |
| E, next call decides, turn player calls, 4 asks | 17,092 | 0 | 1/10, second team banned |
| E, turn player calls, 3 asks | 16,012 | 0 | 1/60, second team banned |
| E, next call decides, anyone may call, 4 asks | 121,252 | -1/30 | -1/30, either team banned |

Each is a proof in whole numbers: the bounds are the same fraction. So the ban costs the second team exactly 1/10 and
exactly 1/60 in the first two, and exactly nothing in the third. The 1/10 is proved by a single plan for each team.

**All the rest.** Every value in the tables of docs/miniature.md §4 to §6 is now a proved fraction: 231 games, all of
them exact, and all in [docs/exact_teams.json](../../docs/exact_teams.json). Banning or muting certain misses costs
something in only the two games above. Blindness costs 1/180 in D at four asks, and 1/180 and 1/450 at five.

## Run it

It needs [Julia](https://julialang.org/downloads/) and the Rust program of [languages/rust](../rust/README.md). From
the top of the repository:

```
cargo build --release --manifest-path languages/rust/reply/Cargo.toml
uv run python scripts/exact_teams.py hand
uv run python scripts/exact_teams.py random
uv run python scripts/exact_teams.py main --out /tmp/exact.jsonl
uv run python scripts/exact_teams.py all --out /tmp/exact.jsonl
```

The first two take about a minute each. `main` takes under an hour, nearly all of it finding the lotteries of the three
largest games. `all` takes two to three hours, and goes on from what is in `--out` if it is stopped. If Julia is not on
the path, add `--julia` and where it is. Written with Julia 1.13.4.
