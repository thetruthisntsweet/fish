"""GT2's solver with the slow step in Rust (LG12; docs/miniature.md §3, languages/rust/README.md).

    cargo build --release --manifest-path languages/rust/reply/Cargo.toml
    uv run python scripts/fast_teams.py check --workers 2
    uv run python scripts/fast_teams.py random
    uv run python scripts/fast_teams.py time
    uv run python scripts/fast_teams.py new --out /tmp/new.jsonl

Python builds the game, solves each table of plans and decides when to stop, as in
``fish_research.teams``. Only the best replies come from Rust.

**The proof does not rest on the Rust.** Two things could go wrong there: a plan that is not a plan,
and a reply that is not the best. So at the end Python plays every plan in the two final lotteries
again from the choices Rust says it makes, refusing any choice the rules do not allow, and finds the
best reply to each lottery itself. Those two replies are the bounds. If the Rust were wrong the
bounds would not meet, or the replay would stop; they could not meet in the wrong place.

``check`` solves the games of ``docs/miniature.json`` and ``docs/misses.json`` in Python and asks
Rust for every best reply on the way; in the largest, Python redoes a tenth of them. ``random``
does the same on 300 random games. ``time`` measures the two slowest.
"""

import argparse
import importlib.util
import json
import multiprocessing as mp
import pickle
import random
import re
import resource
import struct
import subprocess
import tempfile
import time
from array import array
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field, replace
from hashlib import sha256
from pathlib import Path
from types import ModuleType
from typing import Final, cast, override

import numpy as np
from miniature import FIRST, HOPELESS
from miniature import GAMES as SOLVED
from misses import GAMES as ASKED
from scipy.sparse import csr_array, vstack

from fish_research.mini import E, Mini
from fish_research.minitree import Calls, Misses, tree
from fish_research.misses import TINY, calls_for, one_side
from fish_research.teams import Floats, Game, Node, Solver, matrix_game

RUST: Final = Path(__file__).parents[1] / "languages/rust/reply/target/release/reply"
DOCS: Final = Path(__file__).parents[1] / "docs"
LARGE: Final = 10_000
"""Histories above which Python does not redo every reply: it needs a second or more for each."""


def write_game(game: Game, blind: tuple[bool, bool], path: Path) -> None:
    """The game as ``languages/rust/reply/src/game.rs`` reads it: how many whole numbers there are,
    then those, then the fractions. What the ends pay is left out, as Rust is never told."""
    whole, parts = array("i"), array("d")
    put = whole.append
    put(sum(len(seats) for seats in game.teams))
    for seats in game.teams:
        put(len(seats))
        whole.extend(seats)
    whole.extend(blind)
    put(len(game.nodes))
    for node in game.nodes:
        whole.extend(node.types)
        whole.extend(s in node.acted for s in range(len(node.types)))
        put(-1 if node.seat is None else node.seat)
        if node.end is None:
            put(0)
        elif node.end.owner is None:
            put(1)
        else:
            put(2 + node.end.owner)
            parts.extend((node.end.right, node.end.wrong))
        put(len(node.options))
        for option in node.options:
            whole.extend((option.legal, option.ranked, len(option.links)))
            for link in option.links:
                put(link.child)
                parts.append(link.chance)
                for seat, types in link.relabel:
                    put(seat)
                    whole.extend(types)
    with path.open("wb") as file:
        file.write(struct.pack("<Q", len(whole)))
        file.write(whole.tobytes())
        file.write(parts.tobytes())


SAVE: Final = 120
"""Seconds between two saves of a long run."""

FRESH: Final = 20
MANY: Final = 400
"""For ``Core``: how many plans to add at a time, and how many to carry on with."""

type Told = dict[tuple[int, int, tuple[int, ...]], list[int]]
"""For a history, the mover's types there and its teammates': the types that take each option."""


@dataclass(frozen=True, slots=True)
class _Choices:
    """Stands in for ``teams._Splitting``: the choices are Rust's, and are checked here."""

    i: int
    told: Told
    blind: bool

    def chosen(self, node: Node, left: int, rest: tuple[int, ...]) -> list[int]:
        taken = self.told[self.i, left, rest]
        if sum(taken) != left or any(
            t & ~o.legal for t, o in zip(taken, node.options, strict=True)
        ):
            raise RuntimeError("a type does what it may not")
        together = 0
        for part in taken:
            if part & together:
                raise RuntimeError("a type does two things")
            together |= part
        if self.blind and not one_order(node, taken):
            raise RuntimeError("a blind player looked at its hand")
        return taken


def one_order(node: Node, taken: Sequence[int]) -> bool:
    """Whether some order of the ranked options has every type take the first it may."""
    todo = {j for j, option in enumerate(node.options) if option.ranked}
    left = sum(taken[j] for j in todo)
    while left:
        # An option can come next if every type still waiting that may take it does take it.
        ready = [j for j in todo if taken[j] and not left & node.options[j].legal & ~taken[j]]
        if not ready:
            return False
        for j in ready:
            todo.remove(j)
            left &= ~taken[j]
    return True


class Fast(Solver):
    """A ``Solver`` that can ask Rust for its best replies. The Python ones are still there."""

    def __init__(self, game: Game, blind: tuple[bool, bool] = (False, False)) -> None:
        super().__init__(game, blind)
        self._told: Told = {}
        self._replaying = False
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "game"
            write_game(game, blind, path)
            self.rust = subprocess.Popen(
                [RUST, path], stdin=subprocess.PIPE, stdout=subprocess.PIPE
            )
            sizes = list(struct.unpack("<2Q", self._read(16)))
        if sizes != self.size:
            raise RuntimeError(f"Rust read another game: {sizes} cells and not {self.size}")

    def close(self) -> None:
        self.rust.communicate()

    def _read(self, n: int) -> bytes:
        assert self.rust.stdout is not None
        got = self.rust.stdout.read(n)
        if len(got) != n:
            raise RuntimeError("the Rust program stopped")
        return got

    def faced(self, side: int, other: Floats) -> Floats:
        """What each way for ``side`` to reach each end is worth against the lottery ``other``."""
        return self._pays @ other if side == 0 else -(self._pays.T @ other)

    def ask(self, side: int, other: Floats, *, tell: bool = False) -> tuple[float, Floats]:
        """``best_reply``, from Rust. With ``tell``, its choices are kept for ``replay``."""
        assert self.rust.stdin is not None
        self.rust.stdin.write(bytes((side, tell)))
        self.rust.stdin.write(self.faced(side, other).astype("<f8").tobytes())
        self.rust.stdin.flush()
        (value,) = struct.unpack("<d", self._read(8))
        out = np.frombuffer(self._read(8 * self.size[side]), "<f8") / self._times[side]
        groups, sizes = self._orbits[side]
        reach = (np.bincount(groups, weights=out, minlength=self.size[side]) / sizes)[groups]
        if tell:
            (n,) = struct.unpack("<Q", self._read(8))
            self._told = self._choices(side, np.frombuffer(self._read(4 * n), "<u4").tolist())
        return value, reach

    def _choices(self, side: int, words: list[int]) -> Told:
        told: Told = {}
        seats, at = self.game.teams[side], 0
        while at < len(words):
            i = words[at]
            node = self.game.nodes[i]
            state = words[at + 1 : at + 1 + len(seats)]
            at += 4  # teams smaller than three are filled up
            assert node.seat is not None
            left = state[seats.index(node.seat)]
            rest = tuple(
                mask if s in node.acted else 0
                for mask, s in zip(state, seats, strict=True)
                if s != node.seat
            )
            told[i, left, rest] = words[at : at + len(node.options)]
            at += len(node.options)
        return told

    def replay(self, side: int, other: Floats) -> Floats:
        """How the plan last told reaches the ends, played by Python alone."""
        self._replaying = True
        try:
            return self.reach(side, np.append(self.faced(side, other), 0.0), {})
        finally:
            self._replaying = False

    @override
    def _splitting(self, side: int, i: int, faced: Floats, values: dict[int, Floats]):  # pyright: ignore
        if not self._replaying:
            return super()._splitting(side, i, faced, values)
        return _Choices(i, self._told, self.blind[side])


@dataclass(slots=True)
class Plans:
    """A team's plans, mostly zeros, and for each the other team's lottery it was a reply to."""

    size: int
    rows: list[csr_array] = field(default_factory=list[csr_array])
    against: list[Floats] = field(default_factory=list[Floats])
    seen: set[bytes] = field(default_factory=set[bytes])

    def add(self, reach: Floats, against: Floats) -> bool:
        """False if the plan is there already."""
        key = sha256((np.round(reach, 9) + 0.0).tobytes()).digest()  # + 0.0: no -0.0
        if key in self.seen:
            return False
        self.seen.add(key)
        self.rows.append(csr_array(reach[None]))
        self.against.append(against)
        return True

    def mixed(self, lottery: Floats) -> Floats:
        """How the lottery over the first of these plans reaches the ends."""
        out = np.zeros(self.size)
        for k in np.flatnonzero(lottery):
            row = self.rows[k]
            out[row.indices] += lottery[k] * row.data
        return out


class Core:
    """``matrix_game`` on the few plans that matter. A table of a thousand plans a side takes the
    linear program seconds, and its best lotteries use a few dozen. So it is given some of the
    plans, and then any others that would do better against its answer, until there are none."""

    def __init__(self) -> None:
        self.kept: tuple[list[int], list[int]] = ([], [])

    def solve(self, table: Floats) -> tuple[Floats, Floats]:
        rows, cols = (
            sorted({*kept, *range(max(0, n - FRESH), n)})
            for kept, n in zip(self.kept, table.shape, strict=True)
        )
        while True:
            x, y = matrix_game(table[np.ix_(rows, cols)])
            earns, costs = table[:, cols] @ y, x @ table[rows]
            value = float(x @ table[np.ix_(rows, cols)] @ y)
            more = [int(i) for i in np.argsort(-earns)[:FRESH] if earns[i] > value + 1e-11]
            less = [int(j) for j in np.argsort(costs)[:FRESH] if costs[j] < value - 1e-11]
            more, less = sorted({*more} - {*rows}), sorted({*less} - {*cols})
            if not more and not less:
                break
            rows, cols = rows + more, cols + less
        out = np.zeros(table.shape[0]), np.zeros(table.shape[1])
        out[0][rows], out[1][cols] = x, y
        if max(len(rows), len(cols)) > MANY:  # start again from those in use
            rows, cols = np.flatnonzero(out[0]).tolist(), np.flatnonzero(out[1]).tolist()
        self.kept = rows, cols
        return out


@dataclass(frozen=True, slots=True)
class Proved:
    """``low`` and ``high`` are Python's own. ``rounds``: of the double oracle. ``replayed``: plans
    played again. ``apart``: the most by which one of them reached an end more or less often than
    Rust said. ``solving`` and ``proving``: seconds."""

    low: float
    high: float
    rounds: int
    replayed: int
    apart: float
    solving: float
    proving: float

    @property
    def value(self) -> float:
        return (self.low + self.high) / 2


def solve(
    solver: Fast,
    gap: float = 1e-10,
    *,
    loud: bool = False,
    keep: Path | None = None,
    table_done: Callable[[Floats, Floats, Floats], None] | None = None,
    plan: Callable[[int, float], None] | None = None,
) -> Proved:
    """``Solver.solve`` with Rust's replies, then the proof. With ``keep``, the plans found so far
    are saved there every few minutes, and a run that was stopped goes on from them.
    ``table_done`` is given the last table and the two lotteries. ``plan`` is then told the side
    and weight of each plan in them, just after it is played again."""
    began = time.perf_counter()
    plans = (Plans(solver.size[0]), Plans(solver.size[1]))
    for side in (0, 1):
        plans[side].add(solver.ask(side, np.zeros(solver.size[1 - side]))[1], np.zeros(0))
    table = np.zeros((0, 1))
    low, high, rounds = -np.inf, np.inf, 0
    best = [np.ones(1), np.ones(1)]
    core = Core()
    before = 0.0
    if keep is not None and keep.exists():
        # Our own file, written below.
        plans, table, low, high, rounds, best, before = pickle.loads(keep.read_bytes())
        print(f"  going on from round {rounds}, {before:.0f} s in", flush=True)
    began -= before
    saved = time.perf_counter()
    while True:
        if keep is not None and time.perf_counter() - saved > SAVE:
            saved = time.perf_counter()
            state = (plans, table, low, high, rounds, best, saved - began)
            part = keep.with_suffix(".part")
            part.write_bytes(pickle.dumps(state))
            part.replace(keep)
        # The payoffs of what is new, and of nothing else.
        rows, cols = table.shape
        new_rows, new_cols = len(plans[0].rows), len(plans[1].rows)
        wider = np.zeros((new_rows, new_cols))
        wider[:rows, :cols] = table
        if new_cols > cols:
            worth = solver._pays @ plans[1].rows[-1].toarray()[0]  # pyright: ignore
            wider[:, -1] = vstack(plans[0].rows) @ (solver._weight * worth)  # pyright: ignore
        if new_rows > rows:
            worth = (plans[0].rows[-1].toarray()[0] * solver._weight) @ solver._pays  # pyright: ignore
            wider[-1] = vstack(plans[1].rows) @ worth
        table = wider
        rounds += 1
        mix = core.solve(table)
        up, ours = solver.ask(0, plans[1].mixed(mix[1]))
        down, theirs = solver.ask(1, plans[0].mixed(mix[0]))
        if up < high:
            high, best[1] = up, mix[1]
        if -down > low:
            low, best[0] = -down, mix[0]
        if loud and rounds % 20 == 0:
            seconds = time.perf_counter() - began
            print(f"  round {rounds}: {low:.9f} to {high:.9f}, {seconds:.0f} s", flush=True)
        if high - low <= gap:
            break
        added = [plans[0].add(ours, mix[1]), plans[1].add(theirs, mix[0])]
        if not any(added):
            break
    solved = time.perf_counter()
    if table_done is not None:
        table_done(table, best[0], best[1])

    # The proof. Each plan with a share in a lottery is asked for again and played by Python.
    replayed, apart = 0, 0.0
    lotteries: list[Floats] = []
    for side in (0, 1):
        mine, lottery = plans[side], np.zeros(solver.size[side])
        for k in np.flatnonzero(best[side]):
            other = plans[1 - side].mixed(mine.against[k])
            solver.ask(side, other, tell=True)
            reach = solver.replay(side, other)
            apart = max(apart, float(np.abs(reach - mine.rows[k].toarray()[0]).max(initial=0.0)))
            lottery += best[side][k] * reach
            replayed += 1
            if plan is not None:
                plan(side, float(best[side][k]))
        lotteries.append(lottery)
    high, _ = solver.best_reply(0, lotteries[1])
    low = -solver.best_reply(1, lotteries[0])[0]
    done = time.perf_counter()
    return Proved(low, high, rounds, replayed, apart, solved - began, done - solved)


# ---------------------------------------------------------------- the games already solved


class Both(Fast):
    """Solves in Python and asks Rust the same at every step or, with ``every``, solves with Rust
    and asks Python at every so many steps."""

    def __init__(self, game: Game, blind: tuple[bool, bool], every: int = 0) -> None:
        super().__init__(game, blind)
        self.every = every
        self.asked = self.replies = self.other_plans = 0
        self.worst: dict[str, float] = {"value": 0.0, "earned": 0.0, "replayed": 0.0}

    def beside(self, side: int, other: Floats) -> tuple[float, Floats]:
        """Python's reply, after holding Rust's to it."""
        value, plan = super().best_reply(side, other)
        fast, reach = super().ask(side, other, tell=True)
        pair = (reach, other) if side == 0 else (other, reach)
        earned = float(self.payoffs(pair[0][None], pair[1][None])[0, 0]) * (1 - 2 * side)
        for key, off in (
            ("value", abs(fast - value)),
            ("earned", abs(earned - value)),
            ("replayed", float(np.abs(self.replay(side, other) - reach).max(initial=0.0))),
        ):
            self.worst[key] = max(self.worst[key], off)
        self.replies += 1
        self.other_plans += bool(np.abs(reach - plan).max(initial=0.0) > 1e-9)
        return value, plan

    @override
    def best_reply(self, side: int, other: Floats) -> tuple[float, Floats]:
        return super().best_reply(side, other) if self.every else self.beside(side, other)

    @override
    def ask(self, side: int, other: Floats, *, tell: bool = False) -> tuple[float, Floats]:
        if self.every and not tell:
            self.asked += 1
            # Two running, as the teams take turns.
            if self.asked % self.every < 2:
                self.beside(side, other)
        return super().ask(side, other, tell=tell)


type Case = tuple[str, Mini, Calls, tuple[Misses, Misses], tuple[float, float], tuple[bool, bool]]
"""A name, and what ``tree`` and ``Solver`` are given."""


def cases() -> list[Case]:
    """Every game behind the two published tables."""
    free, none, sees = (Misses.FREE, Misses.FREE), (0.0, 0.0), (False, False)
    out: list[Case] = []
    for hopeless, games in ((False, SOLVED), (True, HOPELESS)):
        for name, limit, anyone in games:
            m = Mini(FIRST[name].shape, limit, anyone, before=FIRST[name].before)
            calls = Calls.ALL if hopeless and m.shape.sets > 1 else calls_for(m)
            who = ", anyone" if anyone else ""
            label = f"{name} {limit}{who}{', hopeless calls' if hopeless else ''}"
            out.append((label, m, calls, free, none, sees))
    for name, m in ASKED:
        label, calls = f"{name} {m.limit}{', anyone' if m.anyone else ''}", calls_for(m)
        if name.startswith("E"):  # the others are among those above
            out.append((label, m, calls, free, none, sees))
        for side in (0, 1):
            for change in (Misses.BANNED, Misses.MUTED):
                misses = one_side(side, change, Misses.FREE)
                out.append((f"{label}, {change} {side}", m, calls, misses, none, sees))
            if (name, m.limit, m.anyone) == ("E, next call decides", 4, False):
                continue  # these were never asked about it
            for tiny in (TINY, -TINY):
                prize = one_side(side, tiny, 0.0)
                out.append((f"{label}, prize {tiny:+} {side}", m, calls, free, prize, sees))
            blind = one_side(side, True, False)
            out.append((f"{label}, blind {side}", m, calls, free, none, blind))
    return out


def build(case: Case) -> tuple[Game, tuple[bool, bool]]:
    _, m, calls, misses, prize, blind = case
    return tree(m, calls, misses, prize=prize), blind


def published() -> dict[str, float]:
    """The values in the two tables, for the games they give or imply one for."""
    out: dict[str, float] = {}
    for row in json.loads((DOCS / "misses.json").read_text(encoding="utf-8")):
        label = f"{row['game']} {row['limit']}{', anyone' if row['anyone'] else ''}"
        out[label] = row["value"]
        for change in ("banned", "muted", "blind"):
            for side, cost in enumerate(row.get(f"cost_{change}", ())):
                out[f"{label}, {change} {side}"] = row["value"] - cost * (1 - 2 * side)
    for row in json.loads((DOCS / "miniature.json").read_text(encoding="utf-8")):
        who = ", anyone" if row["anyone"] else ""
        more = ", hopeless calls" if row["hopeless"] else ""
        out[f"{row['game']} {row['limit']}{who}{more}"] = row["low"]
    return out


def compare(case: Case) -> dict[str, object]:
    """Reply by reply in Python's own run, then the whole of it with Rust's replies. In a large
    game there is only the second, and two replies in every twenty are compared."""
    game, blind = build(case)
    large = len(game.nodes) > LARGE
    both = Both(game, blind, 20 if large else 0)
    began = time.perf_counter()
    slow = None if large else both.solve(gap=1e-10)
    middle = time.perf_counter()
    both.every = both.every or 10**9  # from here on Rust drives
    found = solve(both)
    both.close()
    row: dict[str, object] = {
        "game": case[0],
        "histories": len(game.nodes),
        "replies": both.replies,
        "other_plans": both.other_plans,
        **both.worst,
        "low": found.low,
        "high": found.high,
        "rounds": found.rounds,
        "replayed_plans": found.replayed,
        "apart": found.apart,
        "seconds": round(middle - began, 1),
        "rust_seconds": round(found.solving + found.proving, 1),
    }
    if slow is not None:
        row["python"] = slow.value
    known = published().get(case[0])
    if known is not None:
        row["published"] = known
    return row


def test_teams() -> ModuleType:
    """GT2's own tests, for the games they make."""
    path = Path(__file__).parents[1] / "packages/fish-research/tests/test_teams.py"
    spec = importlib.util.spec_from_file_location("test_teams", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def drawn(count: int) -> dict[str, float]:
    """The same on small random games, from GT2's own tests. In these chance moves too, with 0.3
    and 0.7, which it never does in a miniature. Every third game has a blind team, for which some
    of the options are ranked."""
    make = cast("Callable[[random.Random], Game]", test_teams().random_game)
    worst: dict[str, float] = {}
    for seed in range(count):
        rng = random.Random(seed)
        game, blind = make(rng), (seed % 6 == 1, seed % 6 == 4)
        if any(blind):
            nodes = [
                replace(n, options=tuple(replace(o, ranked=rng.random() < 0.7) for o in n.options))
                for n in game.nodes
            ]
            game = Game(game.teams, tuple(nodes))
        if game.nodes[0].end is not None:
            continue
        both = Both(game, blind)
        slow = both.solve(gap=1e-10)
        both.every = 10**9
        found = solve(both)
        both.close()
        apart = max(abs(found.low - slow.value), abs(found.high - slow.value), found.apart)
        for key, off in (*both.worst.items(), ("solution", apart)):
            worst[key] = max(worst.get(key, 0.0), off)
        worst["games"] = worst.get("games", 0) + 1
        worst["replies"] = worst.get("replies", 0) + both.replies
    return worst


def check(workers: int, out: Path | None, match: Sequence[str]) -> bool:
    done: dict[str, dict[str, object]] = {}
    if out is not None and out.exists():
        done = {row["game"]: row for row in map(json.loads, out.read_text().splitlines())}
    todo = [c for c in cases() if c[0] not in done]
    if match:
        todo = [c for c in todo if any(c[0].startswith(start) for start in match)]
    print(f"{len(todo)} games to do, {len(done)} done", flush=True)
    with mp.get_context("spawn").Pool(workers) as pool:
        for row in pool.imap_unordered(compare, todo):
            done[str(row["game"])] = row
            print(json.dumps(row), flush=True)
            if out is not None:
                with out.open("a", encoding="utf-8") as file:
                    file.write(json.dumps(row) + "\n")

    def column(key: str) -> list[float]:
        return [float(str(row[key])) for row in done.values() if key in row]

    def off(key: str) -> float:
        """The farthest the proved bounds are from another answer."""
        rows = [row for row in done.values() if key in row]
        apart = [abs(float(str(r["low"])) - float(str(r[key]))) for r in rows]
        return max(apart, default=0.0)

    replays = max(column("replayed") + column("apart"))
    print(f"games: {len(done)}, {sum(n > LARGE for n in column('histories'))} of them large")
    print(
        f"best replies compared: {sum(column('replies')):,.0f}, "
        f"{sum(column('other_plans')):,.0f} of them by another plan"
    )
    print(f"most apart in value:           {max(column('value')):.1e}")
    print(f"most apart in what is earned:  {max(column('earned')):.1e}")
    print(f"most apart when played again:  {replays:.1e}")
    print(f"widest bounds:                 {off('high'):.1e}")
    print(f"farthest from Python's value:  {off('python'):.1e} ({len(column('python'))} games)")
    print(f"farthest from the tables:      {off('published'):.1e} ({len(column('published'))})")
    exact = max(*column("value"), *column("earned"), replays, off("high"), off("python"))
    return exact < 1e-9 and off("published") < 2e-6  # the tables have six places


def times() -> None:
    """The two slowest games solved so far."""
    for name, m in (
        ("E, next call decides, anyone, 3 asks", Mini(E, 3, True, before=(1, 1))),
        ("D, 6 asks", Mini(FIRST["D"].shape, 6, before=(4, 4))),
    ):
        began = time.perf_counter()
        game = tree(m, calls_for(m))
        built = time.perf_counter()
        solver = Fast(game)
        ready = time.perf_counter()
        found = solve(solver)
        solver.close()
        most = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20
        print(
            f"{name}: {len(game.nodes):,} histories. Tree {built - began:.0f} s, setting up "
            f"{ready - built:.0f} s, {found.rounds} rounds {found.solving:.0f} s, proof "
            f"{found.proving:.0f} s ({found.replayed} plans). {found.low:.12f} to "
            f"{found.high:.12f}. {most:.1f} GB",
            flush=True,
        )


def unsolved() -> list[Case]:
    """The games that were too slow for Python alone."""
    out: list[Case] = []
    free, none, sees = (Misses.FREE, Misses.FREE), (0.0, 0.0), (False, False)
    for name, m in (
        ("E, next call decides 4, anyone", Mini(E, 4, True, before=(1, 1))),
        ("D 7", Mini(FIRST["D"].shape, 7, before=(4, 4))),
    ):
        out.append((name, m, calls_for(m), free, none, sees))
        for change in (Misses.BANNED, Misses.MUTED):
            for side in (0, 1):
                misses = one_side(side, change, Misses.FREE)
                out.append((f"{name}, {change} {side}", m, calls_for(m), misses, none, sees))
    return out


def new(out: Path | None, match: Sequence[str]) -> None:
    """One at a time, as each needs a few GB and every core."""
    done: set[str] = set()
    if out is not None and out.exists():
        done = {json.loads(line)["game"] for line in out.read_text().splitlines()}
    for case in unsolved():
        if case[0] in done or (match and case[0] not in match):
            continue
        began = time.perf_counter()
        print(case[0], flush=True)
        game, blind = build(case)
        solver = Fast(game, blind)
        ready = time.perf_counter()
        print(f"  {len(game.nodes):,} histories, ready after {ready - began:.0f} s", flush=True)
        keep = None
        if out is not None:
            keep = out.with_name(out.stem + "-" + re.sub(r"\W+", "-", case[0]) + ".pickle")
        found = solve(solver, loud=True, keep=keep)
        solver.close()
        row = {"game": case[0], "histories": len(game.nodes), **asdict(found)}
        print(json.dumps(row), flush=True)
        if out is not None:
            with out.open("a", encoding="utf-8") as file:
                file.write(json.dumps(row) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Solve small games with best replies from Rust.")
    parser.add_argument("what", choices=("check", "random", "time", "new"))
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--out", type=Path, help="keep each game's result, and go on from there")
    parser.add_argument(
        "--only",
        nargs="*",
        default=(),
        help="games whose names start like this; for new, the whole name",
    )
    args = parser.parse_args()
    if not RUST.exists():
        parser.error("build the Rust program first: see the top of this file")
    if args.what == "time":
        times()
        return 0
    if args.what == "new":
        new(args.out, args.only)
        return 0
    if args.what == "random":
        worst = drawn(300)
        print(json.dumps(worst))
        return 0 if max(worst[k] for k in ("value", "earned", "replayed", "solution")) < 1e-9 else 1
    return 0 if check(args.workers, args.out, args.only) else 1


if __name__ == "__main__":
    raise SystemExit(main())
