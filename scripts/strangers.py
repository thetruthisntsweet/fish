"""Two strangers in Fish's last set, each thinking about the other (LG16; docs/strangers.md).

    npm install --prefix /tmp/webppl webppl@0.9.15
    uv run python scripts/strangers.py check --webppl /tmp/webppl/node_modules/.bin/webppl

``languages/webppl/strangers.wppl`` has the levels of reasoning. ``Levels`` is the same model,
written apart from it on tables. ``check`` compares the two, and holds what everyone has seen to the
real engine and to Layers 1 and 2: every position is reached by legal play in the engine, from a
last set at 4-4.

    uv run python scripts/strangers.py every /tmp/strangers.jsonl

``every`` works out levels 1 to 4 at each position after one to three public asks, for each weight
and lean. Positions that differ only in the names of cards or of teammates are taken once.

    uv run python scripts/strangers.py habits

``habits`` starts from askers who lean a little one way, where reasoning alone sends nothing: only
the hand sizes are known. It prints how the message grows or fades from level to level.

    uv run python scripts/strangers.py plants --webppl ...

``plants`` puts one mistake at a time in a copy of the WebPPL and counts the positions at which
Python then differs.

No game of a person is used.
"""

import argparse
import itertools
import json
import subprocess
import tempfile
from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
from random import Random
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from fish_agents.layer2 import count_deals
from fish_rules.cards import SEATS, team_of
from fish_rules.deduce.solve import deduce
from fish_rules.engine import apply, legal_actions
from fish_rules.events import Ask, AskEvent
from fish_rules.state import State, new_game
from fish_rules.view import project

PROGRAM: Final = Path(__file__).parents[1] / "languages/webppl/strangers.wppl"
CARDS: Final = range(6)
FIRST: Final = 100
"""The number of the first public ask, so that nobody takes it for the start of a game."""

WEIGHTS: Final = (0, 0.5, 1, 3)
LEANS: Final = (1, 3, 10)
TOO_SMALL: Final = "All paths explored by Enumerate have probability zero"
"""What WebPPL says when an ask is less likely than its smallest number, as the strongest leans make
some. It then stops, and only the levels before that are compared."""
TINY: Final = 0.02
SHOWS: Final = 1e-9
HABITS: Final = ("none", "near", "low")

type Floats = NDArray[np.float64]
type Ints = NDArray[np.int64]
type Seen = tuple[int, int, int, bool]
"""A public ask: asker, target, card and whether it hit."""


@dataclass(frozen=True, slots=True)
class Position:
    """The last set, as the table sees it: ``sizes`` before the asks in ``seen``."""

    sizes: tuple[int, ...]
    seen: tuple[Seen, ...]
    asker: int

    def as_data(
        self, *, weight: float, lean: float, levels: int, habit: str = "none", strength: float = 0
    ) -> dict[str, object]:
        seen = [dict(zip(("asker", "target", "card", "hit"), a, strict=True)) for a in self.seen]
        return {"sizes": self.sizes, "seen": seen, "asker": self.asker, "weight": weight,
                "lean": lean, "levels": levels, "habit": habit, "strength": strength}  # fmt: skip


# ---------------------------------------------------------------- positions, from the real engine


def last_set(deal: Sequence[int], asker: int) -> State:
    """The real game at 4-4, with set 0 dealt as ``deal`` says and ``asker`` on turn."""
    hands = tuple(tuple(c for c in CARDS if deal[c] == seat) for seat in SEATS)
    return replace(new_game(0), hands=hands, scored_by=(None, 0, 0, 0, 0, 1, 1, 1, 1),
                   current=asker, events=FIRST)  # fmt: skip


def spreads() -> Iterator[tuple[int, ...]]:
    """Ways to spread six cards by number, seat 0 on turn. Teammates, and opponents, are put in
    order, since swapping two of either changes nothing."""
    for sizes in itertools.product(range(7), repeat=6):
        if (sum(sizes) == 6 and sizes[0] and any(sizes[3:]) and sizes[1] >= sizes[2]
                and sizes[3] >= sizes[4] >= sizes[5]):  # fmt: skip
            yield sizes


def reached(rng: Random, asks: int) -> tuple[Position, State, tuple[AskEvent, ...]] | None:
    """A position after ``asks`` legal asks picked at random, with a deal it came from."""
    sizes = rng.choice(list(spreads()))
    deal = [seat for seat in SEATS for _ in range(sizes[seat])]
    rng.shuffle(deal)
    state = last_set(deal, 0)
    events: list[AskEvent] = []
    for _ in range(asks):
        if state.current is None:
            return None
        legal = [a for a in legal_actions(state, state.current) if isinstance(a, Ask)]
        if not legal:
            return None
        state, records = apply(state, rng.choice(legal))
        events += [r for r in records if isinstance(r, AskEvent)]
    if state.current is None or not any(
        isinstance(a, Ask) for a in legal_actions(state, state.current)
    ):
        return None
    seen = tuple((e.asker, e.target, e.card, e.success) for e in events)
    return Position(sizes, seen, state.current), state, tuple(events)


def renamed(sizes: tuple[int, ...], seen: tuple[Seen, ...], asker: int) -> Position:
    """The one position that stands for all that are the same but for names."""
    best: tuple[tuple[int, ...], tuple[Seen, ...], int] | None = None
    for left in itertools.permutations(range(3)):
        for right in itertools.permutations(range(3, 6)):
            to = (*left, *right)
            cards: dict[int, int] = {}
            asks = tuple((to[a], to[t], cards.setdefault(c, len(cards)), h) for a, t, c, h in seen)
            moved = tuple(sizes[to.index(seat)] for seat in SEATS)
            best = min(best or (moved, asks, to[asker]), (moved, asks, to[asker]))
    assert best
    return Position(*best)


def every_position(asks: int) -> list[Position]:
    """Every position that ``asks`` legal asks can lead to with an ask still to come."""
    found: set[Position] = set()

    def on(sizes: tuple[int, ...], seen: tuple[Seen, ...], asker: int) -> None:
        deals = Levels.fitting(Position(sizes, seen, asker))
        if not deals:
            return
        now = [deals[0].count(seat) for seat in SEATS]
        targets = [t for t in SEATS if team_of(t) != team_of(asker) and now[t]]
        if not now[asker] or not targets:
            return
        if len(seen) == asks:
            found.add(renamed(sizes, seen, asker))
            return
        cards = sorted({c for *_, c, _ in seen})
        for target in targets:
            for card in (*cards, len(cards)):
                on(sizes, (*seen, (asker, target, card, True)), asker)
                on(sizes, (*seen, (asker, target, card, False)), target)

    for sizes in spreads():
        on(sizes, (), 0)
    return sorted(found, key=lambda p: (p.sizes, p.seen, p.asker))


# ---------------------------------------------------------------- the model on tables


class Levels:
    """The levels at one position. A row for each deal that fits what everyone has seen, all of them
    equally likely, and a column for each ask. Chances are kept as logarithms: a strong lean makes
    some of them smaller than an ordinary number can be."""

    def __init__(
        self,
        position: Position,
        weight: float,
        lean: float,
        habit: str = "none",
        strength: float = 0,
    ) -> None:
        self.weight, self.lean = weight, lean
        self.deals = np.array(self.fitting(position), dtype=np.int64)
        me = position.asker
        sizes = [int((self.deals[0] == seat).sum()) for seat in SEATS]
        self.mates = [s for s in SEATS if team_of(s) == team_of(me) and s != me]
        self.others = [s for s in SEATS if team_of(s) != team_of(me)]
        self.asks = [(t, c) for t in self.others if sizes[t] for c in CARDS]
        cards = np.array([c for _, c in self.asks])
        targets = np.array([t for t, _ in self.asks])
        self.legal = self.deals[:, cards] != me
        self.hit = self.deals[:, cards] == targets
        # the same number for deals in which a seat holds the same cards
        self.group = {
            seat: np.unique((self.deals == seat) @ (1 << np.arange(6)), return_inverse=True)[1]
            for seat in SEATS
        }
        self.me = me
        self.known = {s: self._over(self.group[s], np.ones(len(self.deals))) for s in SEATS}
        self.word = np.where(self.legal, 0.0, -np.inf)
        self.asking = [self._in_proportion(self.word + strength * self._pull(habit, cards))]

    @staticmethod
    def fitting(position: Position) -> list[tuple[int, ...]]:
        fitting: list[tuple[int, ...]] = []
        dealt = [seat for seat in SEATS for _ in range(position.sizes[seat])]
        for deal in set(itertools.permutations(dealt)):
            now = list(deal)
            for asker, target, card, hit in position.seen:
                if now[card] == asker or asker not in now or (now[card] == target) != hit:
                    break
                if hit:
                    now[card] = asker
            else:
                fitting.append(tuple(now))
        return sorted(fitting)

    def _pull(self, habit: str, cards: Ints) -> Floats:
        """What an asker of level 0 leans to: 1 for a card next to one of its own in rank, or more
        the lower the card is."""
        if habit == "near":
            mine = np.pad(self.deals == self.me, ((0, 0), (1, 1)))
            return (mine[:, cards] | mine[:, cards + 2]).astype(float)
        if habit == "low":
            return np.broadcast_to((5 - cards) / 5, self.legal.shape)
        return np.zeros(self.legal.shape)

    @staticmethod
    def _in_proportion(logs: Floats) -> Floats:
        """Each row's logarithms, less the same number, so that the row's chances add up to 1."""
        return logs - np.logaddexp.reduce(logs, axis=1, keepdims=True)

    @staticmethod
    def log_over(group: Ints, logs: Floats) -> Floats:
        """For each deal, the logarithm of the sum over its group."""
        top = np.full(group.max() + 1, -np.inf)
        np.maximum.at(top, group, logs)
        shifted = np.exp(logs - np.where(np.isfinite(top), top, 0)[group])
        with np.errstate(divide="ignore"):
            return (np.log(np.bincount(group, shifted)) + top)[group]

    @staticmethod
    def _over(group: Ints, weights: Floats) -> Floats:
        """For each deal, the sum of the weights of its group."""
        return np.bincount(group, weights)[group]

    def learned(self, level: int, seat: int) -> Floats:
        """How much surer of each deal, if true, ``seat`` is after each ask, in bits. Below level 0
        it takes the ask at its word."""
        chosen = self.word if level < 0 else self.asking[level]
        out = np.zeros_like(chosen)
        for ask in range(len(self.asks)):
            both = 2 * self.group[seat] + self.hit[:, ask]
            some = self.legal[:, ask]
            with np.errstate(invalid="ignore"):  # where the ask was not legal
                now = chosen[:, ask] - self.log_over(both, chosen[:, ask])
            out[some, ask] = (now[some] + np.log(self.known[seat][some])) / np.log(2)
        return out

    def next_level(self) -> None:
        """The asker one level up, who thinks of teammates that take it to be at this one."""
        level = len(self.asking) - 1
        told = np.mean([self.learned(level, mate) for mate in self.mates], axis=0)
        worth = self.hit + self.weight * told
        mine = self.group[self.me]
        by_hand = np.array([np.bincount(mine, column) for column in worth.T]).T
        worth = by_hand[mine] / self.known[self.me][:, None]
        self.asking.append(self._in_proportion(np.where(self.legal, self.lean * worth, -np.inf)))

    def average(self, level: int, table: Floats) -> float:
        return float((np.exp(self.asking[level]) * table).sum() / len(self.deals))

    def row(self, level: int) -> dict[str, float]:
        """What ``strangers.wppl`` prints for a level."""
        while len(self.asking) <= level:
            self.next_level()

        def message(seats: Sequence[int]) -> float:
            return self.average(level, np.mean(
                [self.learned(level, s) - self.learned(-1, s) for s in seats], axis=0))  # fmt: skip

        word = np.mean([self.learned(-1, mate) for mate in self.mates], axis=0)
        return {
            "level": level,
            "deals": len(self.deals),
            "hits": self.average(level, self.hit.astype(float)),
            "word": self.average(level, word),
            "mates": message(self.mates),
            "others": message(self.others),
        }


def kinds_of_hand(position: Position) -> int:
    """How many kinds of hand the asker may have. Two hands are of one kind if changing the names of
    cards turns one into the other and leaves all that everyone has seen as it was."""
    deals = Levels.fitting(position)
    every = set(deals)
    hands = {tuple(c for c in CARDS if deal[c] == position.asker) for deal in deals}
    kept = [
        names
        for names in itertools.permutations(CARDS)
        if all(tuple(deal[c] for c in names) in every for deal in deals)
    ]
    kinds = {min(tuple(sorted(names.index(c) for c in hand)) for names in kept) for hand in hands}
    return len(kinds)


# ---------------------------------------------------------------- the checks


def webppl(
    program: str, data: dict[str, object], change: tuple[str, str] | None = None
) -> list[dict[str, float]]:
    text = PROGRAM.read_text("utf-8")
    if change:
        if text.count(change[0]) != 1:
            raise ValueError(f"{PROGRAM.name} has changed: {change[0]!r} is not there once")
        text = text.replace(*change)
    with tempfile.TemporaryDirectory() as made:
        file = Path(made) / "position.wppl"
        file.write_text(f"var position = {json.dumps(data)};\n{text}")
        done = subprocess.run([program, str(file)], capture_output=True, text=True, check=False)
    if done.returncode and TOO_SMALL not in done.stdout + done.stderr:
        raise RuntimeError((done.stdout + done.stderr)[:2000])
    rows = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    # the other sign of a number too small: an average that is not a number, printed as null
    return list(itertools.takewhile(lambda row: None not in row.values(), rows))


PLANTS: Final = {
    "a teammate also sees the asker's hand": (
        "  var now = heard(level, seat, hand, ask, deal[ask.card] == ask.target);",
        "  var now = known(asker, handOf(deal, asker));"),
    "an asker may ask for a card it holds": ("uniformDraw(_.difference(cards, hand))",
                                             "uniformDraw(cards)"),
    "level 2 thinks about level 0": ("learned(level - 1, mate", "learned(0, mate"),
    "the answer to the ask not heard": (" && (deal[ask.card] == ask.target) == hit);", ");"),
    "what is told counted twice": ("position.weight * told", "2 * position.weight * told"),
    "a habit left out of the message": (
        "learned(level, seat, deal, ask) - learned(-1, seat, deal, ask)",
        "learned(level, seat, deal, ask) - learned(0, seat, deal, ask)"),
}  # fmt: skip


def plants(program: str, workers: int) -> None:
    rng = Random("lg16 plants")
    chosen = [f[0] for n in range(40) if (f := reached(rng, n % 4))][:16]
    settings: dict[str, Any] = {"weight": 1, "lean": 1, "levels": 2, "habit": "near",
                                "strength": 1}  # fmt: skip
    right = [[Levels(p, 1, 1, "near", 1).row(k) for k in range(3)] for p in chosen]
    missed: list[str] = []
    print(f"| Mistake | Positions that differ, of {len(chosen)} |\n|---|---|")
    for mistake, change in (("none", None), *PLANTS.items()):

        def differs(one: tuple[Position, list[dict[str, float]]], change: Any = change) -> bool:
            rows = webppl(program, one[0].as_data(**settings), change)
            return len(rows) != len(one[1]) or any(
                abs(a[key] - b[key]) > 1e-9 for a, b in zip(rows, one[1], strict=True) for key in a
            )

        with ThreadPoolExecutor(workers) as pool:
            count = sum(pool.map(differs, zip(chosen, right, strict=True)))
        print(f"| {mistake} | {count} |", flush=True)
        if (count == 0) != (change is None):
            missed.append(mistake)
    if missed:
        raise SystemExit(f"not as it should be: {missed}")


def seen_the_same(position: Position, state: State, events: Sequence[AskEvent]) -> None:
    """Layer 1 and Layer 2 on what everyone has seen, beside the deals that fit here."""
    deals = Levels(position, 0, 0).deals
    if not events:
        return  # nothing has been seen, and Layer 1 starts from an event
    view = project(state, 0, events[-1])
    found = deduce(view, events, use_hand=False)
    ours = [{int(s) for s in deals[:, card]} for card in CARDS]
    if ours != [set(found.possible(card)) for card in CARDS]:
        raise AssertionError(f"{position}: not the same seats as Layer 1")
    if len(deals) != count_deals(found.constraints):
        raise AssertionError(f"{position}: not as many deals as Layer 2")


def check(program: str, count: int, workers: int) -> None:
    rng = Random("lg16")
    chosen: list[tuple[Position, dict[str, Any]]] = []
    layers = 0
    while len(chosen) < count:
        found = reached(rng, len(chosen) % 5)
        if found:
            seen_the_same(*found)
            layers += bool(found[2])
            settings = {
                "weight": rng.choice(WEIGHTS),
                "lean": rng.choice(LEANS),
                "levels": 3,
                "habit": rng.choice(HABITS),
                "strength": rng.choice((0.25, 1, 2)),
            }
            chosen.append((found[0], settings))
    with ThreadPoolExecutor(workers) as pool:
        theirs = list(pool.map(lambda one: webppl(program, one[0].as_data(**one[1])), chosen))
    furthest, rows, some, short = 0.0, 0, 0, 0
    for (position, settings), printed in zip(chosen, theirs, strict=True):
        levels = Levels(position, *(settings[k] for k in ("weight", "lean", "habit", "strength")))
        short += len(printed) <= settings["levels"]
        for level, row in enumerate(printed):
            ours = levels.row(level)
            apart = max(abs(ours[key] - row[key]) for key in ours)
            furthest, rows = max(furthest, apart), rows + 1
            some += ours["mates"] > 1e-6
            if apart > 1e-9:
                raise AssertionError(f"{position} {settings}: {ours} and {row}")
    print(f"{layers} positions after asks: the same seats as Layer 1, as many deals as Layer 2")
    print(f"{count} positions, {rows} levels: WebPPL and Python differ by {furthest:.1e} at most")
    print(f"{some} of the levels have a message; at {short} positions WebPPL ran out of numbers "
          "small enough before the last level")  # fmt: skip


def at(position: Position) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    kinds = kinds_of_hand(position)
    for weight, lean in itertools.product(WEIGHTS, LEANS):
        levels = Levels(position, weight, lean)
        for level in range(1, 5):
            row = levels.row(level)
            out.append({"sizes": position.sizes, "seen": position.seen, "asker": position.asker,
                        "kinds": kinds, "weight": weight, "lean": lean, **row})  # fmt: skip
    return out


def every(out: Path, workers: int) -> None:
    positions = [p for asks in (1, 2, 3) for p in every_position(asks)]
    rows: list[dict[str, Any]] = []
    with out.open("w", encoding="utf-8") as file, ProcessPoolExecutor(workers) as pool:
        for got in pool.map(at, positions, chunksize=8):
            rows += got
            file.writelines(json.dumps(row) + "\n" for row in got)
    each = len(WEIGHTS) * len(LEANS) * 4
    first = rows[::each]
    speaks = [
        any(r["mates"] > SHOWS for r in rows[n : n + each]) for n in range(0, len(rows), each)
    ]
    print("| Public asks | Positions | The asker may hold several kinds of hand | A message |\n"
          "|---|---|---|---|")  # fmt: skip
    for asks in (1, 2, 3):
        here = [n for n, r in enumerate(first) if len(r["seen"]) == asks]
        several = sum(first[n]["kinds"] > 1 for n in here)
        print(f"| {asks} | {len(here):,} | {several:,} | {sum(speaks[n] for n in here):,} |")
    if speaks != [r["kinds"] > 1 for r in first]:
        raise SystemExit("a message and several kinds of hand do not go together")
    print("\nThe message where there is one, in bits: the average over those positions")
    print("| Weight | Lean | Level 1 | Level 2 | Level 4 |\n|---|---|---|---|---|")
    for weight, lean in itertools.product(WEIGHTS, LEANS):
        cells: list[str] = []
        for level in (1, 2, 4):
            found = [r["mates"] for r in rows if r["kinds"] > 1
                     and (r["weight"], r["lean"], r["level"]) == (weight, lean, level)]  # fmt: skip
            cells.append(f"{np.mean(found):.3f}")
        print(f"| {weight} | {lean} | " + " | ".join(cells) + " |")


def growth(habit: str, pull: float) -> list[float]:
    """For each spread where a very small habit shows at all, how many times stronger it is at
    level 3 than at level 2. ``pull`` is the weight times the lean. A message goes with the square
    of what makes it, so this is the root of the messages' ratio."""
    found: list[float] = []
    for sizes in spreads():
        levels = Levels(Position(sizes, (), 0), 1, pull, habit, TINY)
        first, before, now = (levels.row(level)["mates"] for level in (0, 2, 3))
        if first > SHOWS:
            found.append((now / before) ** 0.5 if before > SHOWS**2 else 0)
    return sorted(found)


def sure_of_hand(levels: Levels, level: int) -> float:
    """How often a teammate who thinks at ``level`` is left with one hand the asker may have."""
    levels.row(level)
    chosen, sure = levels.asking[level], np.zeros_like(levels.word)
    mate = levels.mates[0]
    for ask in range(len(levels.asks)):
        both = 2 * levels.group[mate] + levels.hit[:, ask]
        hand = 64 * both + levels.group[levels.me]
        some = levels.legal[:, ask]
        with np.errstate(invalid="ignore"):
            share = levels.log_over(hand, chosen[:, ask]) - levels.log_over(both, chosen[:, ask])
        sure[some, ask] = share[some] > np.log(0.99)
    return levels.average(level, sure)


def habits() -> None:
    one_each = Position((1,) * 6, (), 0)
    print("One card each: the message in bits, and whether opponents learn the same")
    print("| Habit | Strength | Weight x lean | " + " | ".join(f"Level {n}" for n in range(6))
          + " | Sure of the hand at 5 |\n|" + "---|" * 10)  # fmt: skip
    for habit, strength, pull in itertools.product(HABITS[1:], (0.25, 1), (0.5, 1, 1.5, 3, 9)):
        levels = Levels(one_each, 1, pull, habit, strength)
        rows = [levels.row(level) for level in range(6)]
        cells = [f"{r['mates']:.3f}" for r in rows]
        cells.append(f"{sure_of_hand(levels, 5):.0%}")
        same = all(abs(r["mates"] - r["others"]) < 1e-9 for r in rows)
        cells[5] += " (the same)" if same else ""
        print(f"| {habit} | {strength} | {pull} | " + " | ".join(cells) + " |")
    print("\nHow many times stronger a very small habit gets with each level, over the spreads")
    print("| Habit | Weight x lean | Spreads | Least | Middle | Most |\n|" + "---|" * 6)
    for habit, pull in itertools.product(HABITS[1:], (0.5, 1, 1.5, 3)):
        found = growth(habit, pull)
        print(f"| {habit} | {pull} | {len(found)} | {found[0]:.2f} | "
              f"{found[len(found) // 2]:.2f} | {found[-1]:.2f} |")  # fmt: skip


def alike() -> None:
    """Where only the hand sizes are known, there is no message at any level (the proof is in
    docs/strangers.md)."""
    most, count = 0.0, 0
    for sizes in spreads():
        for weight, lean in itertools.product((0.5, 1, 3), (1, 3, 10)):
            levels = Levels(Position(sizes, (), 0), weight, lean)
            most = max(most, *(abs(levels.row(k)[who]) for k in range(5)
                               for who in ("mates", "others")))  # fmt: skip
            count += 1
    print(
        f"{count // 9} spreads, 9 settings, levels 0 to 4: the largest message is {most:.1e} bits"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Strangers in the last set (LG16).")
    parser.add_argument("step", choices=("check", "every", "habits", "plants"))
    parser.add_argument("out", type=Path, nargs="?", help="where every writes")
    parser.add_argument("--webppl", default="webppl")
    parser.add_argument("--positions", type=int, default=60)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if args.step == "check":
        check(args.webppl, args.positions, args.workers)
        alike()
    elif args.step == "plants":
        plants(args.webppl, args.workers)
    elif args.step == "habits":
        habits()
    elif args.out is None:
        parser.error("every needs a file to write")
    else:
        every(args.out, args.workers)


if __name__ == "__main__":
    main()
