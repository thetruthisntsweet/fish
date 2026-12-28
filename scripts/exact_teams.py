"""What the miniatures are worth in exact fractions, with Julia (LG6; docs/miniature.md §3).

    cargo build --release --manifest-path languages/rust/reply/Cargo.toml
    uv run python scripts/exact_teams.py hand --julia julia
    uv run python scripts/exact_teams.py random --julia julia
    uv run python scripts/exact_teams.py main --julia julia --out /tmp/exact.jsonl
    uv run python scripts/exact_teams.py all --julia julia --out /tmp/exact.jsonl

Each game is solved as in ``fast_teams.py``. The game and the plans in the two final lotteries are
then written to a file in whole numbers, and ``languages/julia/exact.jl`` proves from it alone what
they prove: the most each team can earn against the other's lottery, as a fraction.

**No decimal number goes over.** Everything about a game is a simple fraction to begin with, such as
a deal's 1/720, and is written as one only if it gives back the very number the solver used. A
plan goes over as its choices, which Julia plays by itself. The weights of a lottery are the one
thing the linear program finds, and ``corner`` works out the fractions they stand for. Any weights
that add up to 1 are a lottery, so they need no proof; if they are not the best ones, the two bounds
show it.

``hand``: games whose value is worked out on paper, and one with a blind team. ``random``: the
random games of GT2's tests, beside the Python solver, and some poor lotteries. ``main``: the games
behind the figures that docs/miniature.md rests on. ``all``: every game behind its tables.
"""

import argparse
import itertools
import json
import random
import re
import subprocess
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from fractions import Fraction
from pathlib import Path
from typing import Final, cast, override

import numpy as np
from fast_teams import Case, Fast, build, cases, solve, test_teams, unsolved

from fish_research.teams import End, Floats, Game, Solver

JULIA: Final = Path(__file__).parents[1] / "languages/julia/exact.jl"
SIMPLE: Final = 10_000
"""No number in a game needs a larger one under the line."""
ENTRY: Final = 10**7
"""Nor does what one plan earns against another. If one did, the two bounds would be apart."""

type Weighted = tuple[float, list[list[int]]]
"""How often a plan is played, and its choices: for each, the history, the sets of types the team
has kept, and what it does."""


class Told(Fast):
    """A ``Fast`` that keeps the plans of the final lotteries, last guesses included."""

    def __init__(self, game: Game, blind: tuple[bool, bool] = (False, False)) -> None:
        super().__init__(game, blind)
        self.lotteries: tuple[list[Weighted], list[Weighted]] = ([], [])
        self.corners: list[list[Fraction] | None] = [None, None]
        self._where = {id(node.end): i for i, node in enumerate(game.nodes) if node.end}
        self._guessed: list[list[int]] = []

    @override
    def replay(self, side: int, other: Floats) -> Floats:
        self._guessed = []
        return super().replay(side, other)

    @override
    def _guesses(self, end: End, own: Floats, here: list[Floats]) -> Floats:
        """As ``Solver._guesses``, noting the types each player names for each of its own."""
        if self._replaying:
            likely = own
            for axis, kept in enumerate(here):
                likely = likely * kept.reshape([-1 if a == axis else 1 for a in range(own.ndim)])
            names: list[int] = []
            for guesser in range(own.ndim):
                others = [n for a, n in enumerate(own.shape) if a != guesser]
                flat = np.moveaxis(likely, guesser, 0).reshape(own.shape[guesser], -1)
                for t, best in enumerate(flat.argmax(axis=1).tolist()):
                    named = [int(x) for x in np.unravel_index(best, others)] if others else []
                    names += [*named[:guesser], t, *named[guesser:]]
            state = [sum(1 << t for t, x in enumerate(kept) if x) for kept in here]
            self._guessed.append([self._where[id(end)], *state, len(names), *names])
        return super()._guesses(end, own, here)

    def keep(self, side: int, weight: float) -> None:
        """For ``solve`` to call after each plan is played again."""
        self.lotteries[side].append((weight, self._played(side) + self._guessed))

    def settle(self, table: Floats, ours: Floats, theirs: Floats) -> None:
        """For ``solve`` to call with its last table."""
        self.corners = [
            corner(t, lottery) or corner(t, lottery, dust=1e-9)
            for t, lottery in ((table, ours), (-table.T, theirs))
        ]

    def _played(self, side: int) -> list[list[int]]:
        seats, nodes = self.game.teams[side], self.game.nodes
        out: list[list[int]] = []
        for (i, left, rest), taken in self._told.items():
            node, others = nodes[i], iter(rest)
            state: list[int] = []
            for s in seats:
                if s == node.seat:
                    state.append(left)
                    continue
                kept = next(others)
                # 0 stands for a player who has not moved, and so has kept every type.
                state.append(kept if s in node.acted else (1 << node.types[s]) - 1)
            out.append([i, *state, len(taken), *taken])
        return out


def simple(x: float) -> Fraction:
    """The fraction this number stands for."""
    out = Fraction(x).limit_denominator(SIMPLE)
    if abs(float(out) - x) > 1e-15 * max(1.0, abs(x)):
        raise ValueError(f"{x!r} is no simple fraction")
    return out


def near(found: Sequence[float]) -> list[Fraction]:
    """Fractions next to these that add up to 1."""
    out = [Fraction(round(x * 10**12), 10**12) for x in found]
    out[out.index(max(out))] += 1 - sum(out)
    return out


def corner(table: Floats, lottery: Floats, dust: float = 0.0) -> list[Fraction] | None:
    """The exact weights behind a lottery over the rows that the linear program found.

    Its answer is a corner: it is settled by which rows it uses and which columns hold it to the
    value and no more. So the weights solve plain equations, one for each such column (what it pays
    is the value) and one that says they add up to 1. None if they do not settle it. A weight of at
    most ``dust`` is taken for 0, which the linear program does not always reach."""
    lottery = np.append(lottery, np.zeros(len(table) - len(lottery)))
    used = np.flatnonzero(lottery > dust)
    pays = lottery[used] @ table[used]
    holds = np.flatnonzero(pays < pays.min() + 1e-8)
    n = len(used)
    # A row for each equation: the weights, then the value, then the right-hand side.
    todo = [[Fraction(1)] * n + [Fraction(0), Fraction(1)]]
    for column in table[np.ix_(used, holds)].T.tolist():
        entries = [Fraction(x).limit_denominator(ENTRY) for x in column]
        todo.append([*entries, Fraction(-1), Fraction(0)])
    done: list[list[Fraction]] = []
    for c in range(n + 1):
        k = next((k for k, row in enumerate(todo) if row[c]), None)
        if k is None:
            return None  # more than one answer
        top = todo.pop(k)
        top = [x / top[c] for x in top]
        for rows in (todo, done):
            for r, row in enumerate(rows):
                if row[c]:
                    rows[r] = [x - row[c] * y for x, y in zip(row, top, strict=True)]
        todo = [row for row in todo if any(row)]
        done.append(top)
    if todo:
        return None  # no answer
    found = dict(zip(used.tolist(), (row[-1] for row in done[:n]), strict=True))
    if min(found.values()) <= 0:
        return None
    return [found.get(k, Fraction(0)) for k in np.flatnonzero(lottery).tolist()]


def write(solver: Told, path: Path) -> None:
    """The game and both lotteries, as ``exact.jl`` reads them."""
    game = solver.game
    with path.open("w", encoding="ascii") as file:

        def put(*numbers: int | Fraction) -> None:
            for x in numbers:
                file.write(
                    f"{x.numerator} {x.denominator} " if isinstance(x, Fraction) else f"{x} "
                )

        def put_relabel(relabel: Sequence[tuple[int, Sequence[int]]]) -> None:
            for seat, types in relabel:
                put(seat, *types)

        for seats in game.teams:
            put(len(seats), *seats)
        put(*map(int, solver.blind), len(game.nodes))
        for node in game.nodes:
            put(*node.types, *(int(s in node.acted) for s in range(len(node.types))))
            put(-1 if node.seat is None else node.seat)
            end = node.end
            put(int(end is not None))
            if end is not None:
                if end.record:
                    raise ValueError("a note is not an end")
                put(-1 if end.owner is None else end.owner, simple(end.right), simple(end.wrong))
                put(len(end.pays))
                for types, p in end.pays:
                    put(*types, simple(p))
                put(len(end.same))
                for relabel in end.same:
                    put_relabel(relabel)
            put(len(node.options))
            for option in node.options:
                put(option.legal, int(option.ranked), len(option.links))
                for link in option.links:
                    put(link.child, simple(link.chance))
                    put_relabel(link.relabel)
            file.write("\n")
        for lottery, exact in zip(solver.lotteries, solver.corners, strict=True):
            weights = exact or near([w for w, _ in lottery])
            put(sum(weight > 0 for weight in weights))
            for weight, (_, choices) in zip(weights, lottery, strict=True):
                if not weight:
                    continue
                put(weight, len(choices))
                for choice in choices:
                    put(*choice)
            file.write("\n")


@dataclass(frozen=True, slots=True)
class Exact:
    """The bounds Julia proves, whether they are one fraction, and how long it took."""

    low: Fraction
    high: Fraction
    seconds: float
    kinds: tuple[str, ...]


def prove(julia: str, paths: Sequence[Path]) -> list[Exact]:
    done = subprocess.run(
        [julia, JULIA, *paths], capture_output=True, text=True, check=False, encoding="utf-8"
    )
    if done.returncode:
        raise RuntimeError(done.stderr[:2000])
    out: list[Exact] = []
    for line in done.stdout.splitlines():
        _, low, high, _, seconds, *kinds = line.split("\t")
        a, b = (Fraction(x.replace("//", "/")) for x in (low, high))
        out.append(Exact(a, b, float(seconds), tuple(kinds)))
    return out


def solved(game: Game, blind: tuple[bool, bool] = (False, False)) -> Told:
    solver = Told(game, blind)
    solve(solver, table_done=solver.settle, plan=solver.keep)
    solver.close()
    return solver


BY_HAND: Final = {
    "A 3": Fraction(1, 6),
    "B 3": Fraction(1, 3),
    "D 4": Fraction(1, 90),
    "D 4, blind 0": Fraction(1, 180),
}
"""docs/miniature.md §7 has the working for the first three. The last has none: it is the value the
solver found (§6), kept here because it has a blind team."""


def hand(julia: str) -> bool:
    by_name: dict[str, Case] = {case[0]: case for case in cases()}
    games = {name: (*build(by_name[name]), value) for name, value in BY_HAND.items()}
    kuhn = cast("Callable[[], Game]", test_teams().kuhn)()
    games["Kuhn poker"] = (kuhn, (False, False), Fraction(-1, 18))
    good = True
    with tempfile.TemporaryDirectory() as folder:
        paths = [Path(folder) / str(k) for k in range(len(games))]
        for path, (game, blind, _) in zip(paths, games.values(), strict=True):
            write(solved(game, blind), path)
        for (name, (_, _, value)), found in zip(games.items(), prove(julia, paths), strict=True):
            print(f"{name}: {found.low} to {found.high}, expected {value}, {found.kinds}")
            good &= found.low == found.high == value
    return good


MAIN: Final = (
    "E, next call decides 4",
    "E, next call decides 4, banned 1",
    "E 3",
    "E 3, banned 1",
    "E, next call decides 4, anyone",
    "E, next call decides 4, anyone, banned 0",
    "E, next call decides 4, anyone, banned 1",
)
"""The games behind the figures that docs/miniature.md rests on."""


def everything() -> list[str]:
    """The games behind every table of docs/miniature.md §4 to §6. Those with a prize for each
    certain miss are left out: they only give a slope."""
    return [case[0] for case in (*cases(), *unsolved()) if ", prize" not in case[0]]


SLOW: Final = ("D 7", "E, next call decides 4, anyone")
"""Games to finish one at a time, as each takes many minutes."""


def add(out: Path | None, row: dict[str, object]) -> None:
    if out is not None:
        with out.open("a", encoding="utf-8") as file:
            file.write(json.dumps(row) + "\n")


def named(julia: str, names: Sequence[str], out: Path | None, together: int = 1) -> bool:
    """Prove these games. ``out`` keeps each result, and beside it the plans found so far for a
    game that was cut off. ``together``: how many to give Julia at once, as it starts slowly."""
    by_name: dict[str, Case] = {case[0]: case for case in (*cases(), *unsolved())}
    done: dict[str, bool] = {}
    if out is not None and out.exists():
        done = {r["game"]: r["exact"] for r in map(json.loads, out.read_text().splitlines())}
    todo = [name for name in names if name not in done]
    small = [n for n in todo if not n.startswith(SLOW)]
    alone = [(n,) for n in todo if n.startswith(SLOW)]
    for some in (*itertools.batched(small, together, strict=False), *alone):
        with tempfile.TemporaryDirectory() as folder:
            rows: list[dict[str, object]] = []
            paths: list[Path] = []
            for name in some:
                began = time.perf_counter()
                game, blind = build(by_name[name])
                solver = Told(game, blind)
                keep = None
                if out is not None:
                    keep = out.with_name(out.stem + "-" + re.sub(r"\W+", "-", name) + ".pickle")
                found = solve(solver, table_done=solver.settle, plan=solver.keep, keep=keep)
                solver.close()
                paths.append(Path(folder) / str(len(paths)))
                write(solver, paths[-1])
                rows.append(
                    {
                        "game": name,
                        "histories": len(game.nodes),
                        "plans": [len(lottery) for lottery in solver.lotteries],
                        "corners": [exact is not None for exact in solver.corners],
                        "python": [found.low, found.high],
                        "solving_seconds": round(time.perf_counter() - began),
                    }
                )
            for row, proved in zip(rows, prove(julia, paths), strict=True):
                low, high = cast("list[float]", row["python"])
                # A fault in the Julia could make its two bounds meet at a wrong value.
                if max(abs(float(proved.low) - low), abs(float(proved.high) - high)) > 1e-8:
                    raise RuntimeError(f"{row['game']}: Julia and Python differ")
                row |= {
                    "low": str(proved.low),
                    "high": str(proved.high),
                    "exact": proved.low == proved.high,
                    "numbers": proved.kinds,
                    "julia_seconds": proved.seconds,
                }
                done[str(row["game"])] = proved.low == proved.high
                print(json.dumps(row), flush=True)
                add(out, row)
    print(f"{sum(done[name] for name in names)} of {len(names)} exact")
    return all(done[name] for name in names)


def rounded(game: Game, ranked: random.Random | None) -> Game:
    """The game with every number a whole number of thousandths."""

    def near(x: float) -> float:
        return round(x * 1000) / 1000

    nodes = []
    for node in game.nodes:
        end = node.end
        if end is not None:
            pays = tuple((types, near(p)) for types, p in end.pays)
            end = replace(end, pays=pays, right=near(end.right), wrong=near(end.wrong))
        options = node.options
        if ranked is not None:
            options = tuple(replace(o, ranked=ranked.random() < 0.7) for o in options)
        nodes.append(replace(node, end=end, options=options))
    return Game(game.teams, tuple(nodes))


@dataclass(slots=True)
class Tally:
    games: int = 0
    exact: int = 0
    widest: float = 0.0
    apart: float = 0.0
    kinds: set[str] = field(default_factory=set[str])


def beside(julia: str, count: int) -> Tally:
    """Random games: how far Julia's two fractions are from Python's two bounds."""
    make = cast("Callable[[random.Random], Game]", test_teams().random_game)
    tally, paths = Tally(), list[Path]()
    values: list[float] = []
    with tempfile.TemporaryDirectory() as folder:
        for seed in range(count):
            rng = random.Random(seed)
            blind = (seed % 6 == 1, seed % 6 == 4)
            game = rounded(make(rng), rng if any(blind) else None)
            if game.nodes[0].end is not None:
                continue
            paths.append(Path(folder) / str(seed))
            write(solved(game, blind), paths[-1])
            values.append(Solver(game, blind).solve(gap=1e-10).value)
        for found, value in zip(prove(julia, paths), values, strict=True):
            tally.games += 1
            tally.exact += found.low == found.high
            tally.widest = max(tally.widest, float(found.high - found.low))
            tally.apart = max(tally.apart, abs(float(found.low) - value))
            tally.kinds |= {*found.kinds}
            if found.low > found.high:
                raise RuntimeError("the lower bound is above the upper")
    return tally


LOOSE: Final = (
    "A 4",
    "A 5",
    "A 6",
    "B 3",
    "B 2, anyone",
    "D 4",
    "D 5",
    "D 5, blind 1",
    "E 1",
    "E 2",
)


def loose(julia: str) -> float:
    """The most by which Julia's bounds are from Python's when the lotteries are poor ones.

    Best lotteries can hide a fault, as many ways of adding up a game agree on its value. So here
    each team mixes three plans that are replies to nonsense, and the two bounds are far apart.
    Both are held to what Python's best replies earn against the same lotteries."""
    by_name: dict[str, Case] = {case[0]: case for case in cases()}
    mix = (Fraction(1, 2), Fraction(1, 3), Fraction(1, 6))
    worst = 0.0
    with tempfile.TemporaryDirectory() as folder:
        paths: list[Path] = []
        bounds: list[tuple[float, float]] = []
        for k, name in enumerate(LOOSE):
            rng = np.random.default_rng(k)
            game, blind = build(by_name[name])
            solver = Told(game, blind)
            reaches: list[Floats] = []
            for side in (0, 1):
                reach = np.zeros(solver.size[side])
                for weight in mix:
                    # Plans of every kind: replies to other teams that do whatever they like.
                    other = rng.random(solver.size[1 - side]) ** 4
                    solver.ask(side, other, tell=True)
                    reach += float(weight) * solver.replay(side, other)
                    solver.keep(side, float(weight))
                reaches.append(reach)
            solver.corners = [list(mix), list(mix)]
            high = solver.best_reply(0, reaches[1])[0]
            low = -solver.best_reply(1, reaches[0])[0]
            bounds.append((low, high))
            solver.close()
            paths.append(Path(folder) / str(k))
            write(solver, paths[-1])
        for (low, high), found in zip(bounds, prove(julia, paths), strict=True):
            worst = max(worst, abs(float(found.low) - low), abs(float(found.high) - high))
    return worst


def main() -> int:
    parser = argparse.ArgumentParser(description="Prove the values of small games as fractions.")
    parser.add_argument("what", choices=("hand", "random", "main", "all"))
    parser.add_argument("--julia", default="julia", help="where Julia is")
    parser.add_argument("--count", type=int, default=300, help="how many random games")
    parser.add_argument(
        "--out", type=Path, help="for main and all: keep each result, and go on from there"
    )
    args = parser.parse_args()
    began = time.perf_counter()
    if args.what == "hand":
        good = hand(args.julia)
    elif args.what == "main":
        good = named(args.julia, MAIN, args.out)
    elif args.what == "all":
        good = named(args.julia, everything(), args.out, together=12)
    else:
        tally = beside(args.julia, args.count)
        print(tally)
        worst = loose(args.julia)
        print(f"poor lotteries: at most {worst:.1e} from Python's bounds")
        good = max(tally.widest, tally.apart, worst) < 1e-7
    print(f"{'right' if good else 'WRONG'}, {time.perf_counter() - began:.0f} s")
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
