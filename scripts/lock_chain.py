"""DY1's lock as a chain in PRISM, beside DY1's formula (LG5; docs/dy1.md §9).

    uv run --with stormpy==2.0.0 python scripts/lock_chain.py

``languages/prism/lock.prism`` is the chain of docs/dy1.md §5: from the lock on, every locked set is
proved at each ask with the same chance. Storm works out its answers. This script compares them
with DY1's formula for the chance that a locked game still finishes, for every lock of DY1's run:

- **as fractions**, for every kind of lock at every memory, after 0 to k asks, where k is how many
  sets are locked. That settles every number of asks. Sets once proved stay proved, so the chance
  of being out by ask t is a sum of c_j (1 - rate)^(jt) for j from 0 to k, and two such sums that
  agree at k + 1 values of t are the same;
- **as fractions, at the asks really left**, for the locks of at most two sets;
- **as decimals, at the asks really left**, for every lock.

It also asks for each team's chance of proving the sets it needs, which is 0 for one of the two, and
for how long a lock lasts if there is no limit on asks. Then it holds the chain up to the games: how
many locks had opened 0, 10, 30, 100 and 300 asks after they began.

``--from dy1.json`` first takes the locks out of the full file from ``scripts/dy1.py --json``,
into docs/dy1-locks.json. Bot games only.
"""

import argparse
import json
import subprocess
import sys
import tempfile
from bisect import bisect_left
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import comb
from pathlib import Path
from typing import Any, Final

from fish_research.dy1 import AGES, ASK_LIMIT, RUNOUT, LockStart, predicted_finish

ROOT: Final = Path(__file__).parents[1]
RUN: Final = ROOT / "languages/prism/run.py"
LOCKS: Final = ROOT / "docs/dy1-locks.json"
PUBLISHED: Final = ROOT / "docs/dy1-summary.json"
FEW: Final = 2
CLOSE: Final = 1e-11

sys.set_int_max_str_digits(0)  # the fractions run to tens of thousands of digits


@dataclass(frozen=True, slots=True)
class Lock:
    memory: str
    seed: int
    start: LockStart
    finished: bool
    asks: int
    """Asks in the whole game."""
    calls: tuple[tuple[int, int, bool, bool], ...]
    """Calls made locked: after how many asks, the caller's team, whether it was right, and whether
    R.6.2 forced it."""


@dataclass(frozen=True, slots=True)
class Locks:
    rates: dict[str, Fraction]
    """For each memory, sets proved in locks over the chances to (``dy1.lock_rate``)."""
    locks: tuple[Lock, ...]


def take(full: Path, out: Path) -> None:
    """The locks of ``scripts/dy1.py``'s full file."""
    data = json.loads(full.read_text(encoding="utf-8"))
    published = json.loads(PUBLISHED.read_text(encoding="utf-8"))
    if any(
        data["summaries"][memory][field] != published["summaries"][memory][field]
        for memory in published["summaries"]
        for field in ("asks", "hits", "calls_locked", "calls_unlocked", "locked_games")
    ):
        raise SystemExit(f"{full} is not the run behind docs/dy1.md")
    memories: dict[str, Any] = {}
    for memory, games in data["courses"].items():
        memories[memory] = {
            "proved": sum(call["locked"] and call["source"] != RUNOUT
                          for game in games for call in game["calls"]),
            "chances": sum(game["set_asks_locked"] for game in games),
            "locks": [
                [
                    game["seed"],
                    game["lock"]["after_asks"],
                    game["lock"]["need"],
                    game["lock"]["held"],
                    game["finished"],
                    game["asks"],
                    [[c["after_asks"], c["team"], c["correct"], c["source"] == RUNOUT]
                     for c in game["calls"] if c["locked"]],
                ]
                for game in games if game["lock"]
            ],
        }  # fmt: skip
    rows = ",\n".join(
        f'"{memory}": {{"proved": {m["proved"]}, "chances": {m["chances"]}, "locks": [\n'
        + ",\n".join(json.dumps(lock, separators=(",", ":")) for lock in m["locks"])
        + "\n]}"
        for memory, m in memories.items()
    )
    out.write_text("{\n" + rows + "\n}\n", encoding="utf-8")


def read(path: Path = LOCKS) -> Locks:
    data = json.loads(path.read_text(encoding="utf-8"))
    return Locks(
        rates={k: Fraction(m["proved"], m["chances"]) for k, m in data.items()},
        locks=tuple(
            Lock(
                memory=memory,
                seed=seed,
                start=LockStart(after, (need[0], need[1]), (held[0], held[1])),
                finished=finished,
                asks=asks,
                calls=tuple((a, t, c, f) for a, t, c, f in calls),
            )
            for memory, m in data.items()
            for seed, after, need, held, finished, asks, calls in m["locks"]
        ),
    )


def formula(start: LockStart, rate: Fraction, asks: int) -> Fraction:
    """``dy1.predicted_finish`` in fractions, for a game with ``asks`` asks left."""
    p = 1 - (1 - rate) ** asks
    neither = Fraction(1)
    for need, held in zip(start.need, start.held, strict=True):
        enough = sum(
            (
                comb(held, j) * p**j * (1 - p) ** (held - j)
                for j in range(min(need, held), held + 1)
            ),
            Fraction(0),
        )
        neither *= 1 - enough
    return 1 - neither


def constants(start: LockStart, rate: Fraction) -> dict[str, Any]:
    return {
        "need0": start.need[0], "need1": start.need[1],
        "held0": start.held[0], "held1": start.held[1],
        "rate": f"{rate.numerator}/{rate.denominator}",
    }  # fmt: skip


def by(asks: int) -> str:
    return f'P=? [F<={asks} "over"]'


def storm(questions: list[dict[str, Any]]) -> list[list[Any]]:
    with tempfile.TemporaryDirectory() as folder:
        asked, said = Path(folder) / "questions.jsonl", Path(folder) / "answers.jsonl"
        asked.write_text("".join(json.dumps(q) + "\n" for q in questions), encoding="utf-8")
        subprocess.run([sys.executable, str(RUN), str(asked), str(said)], check=True)
        return [json.loads(line) for line in said.read_text(encoding="utf-8").splitlines()]


def check(found: Locks) -> bool:
    kinds = sorted({(k.memory, k.start.need, k.start.held) for k in found.locks})
    questions: list[dict[str, Any]] = []
    expected: list[Sequence[Fraction | float]] = []

    for memory, need, held in kinds:
        start, rate = LockStart(0, need, held), found.rates[memory]
        short = 0 if held[0] < need[0] else 1
        questions.append({
            "exact": True,
            "constants": constants(start, rate),
            "ask": [by(t) for t in range(sum(held) + 1)] + [f'P=? [F "won{short}"]'],
        })  # fmt: skip
        expected.append([formula(start, rate, t) for t in range(sum(held) + 1)] + [Fraction(0)])
    ends = [len(questions)]
    for exact in (True, False):
        for lock in found.locks:
            if exact and sum(lock.start.held) > FEW:
                continue
            rate, left = found.rates[lock.memory], ASK_LIMIT - lock.start.after_asks
            questions.append({
                "exact": exact, "constants": constants(lock.start, rate), "ask": [by(left)],
            })  # fmt: skip
            expected.append([
                formula(lock.start, rate, left) if exact
                else predicted_finish(lock.start, float(rate))
            ])  # fmt: skip
        ends.append(len(questions))

    answers = storm(questions)
    different = 0
    worst = 0.0
    finish: Counter[str] = Counter()
    for i, (question, want, got) in enumerate(zip(questions, expected, answers, strict=True)):
        if question["exact"]:
            off = [ask for ask, a, b in zip(question["ask"], want, got, strict=True)
                   if a != Fraction(b)]  # fmt: skip
        else:
            gap = abs(want[0] - got[0])
            worst = max(worst, float(gap))
            off = question["ask"] if gap > CLOSE else []
            lock = found.locks[i - ends[1]]
            if lock.start.waiting:
                finish[lock.memory] += got[0]
        if off:
            different += 1
            if different <= 5:
                print(f"DIFFERENT {question['constants']}: {off}")
    one = sum(
        sum(h >= n for n, h in zip(k.start.need, k.start.held, strict=True)) == 1
        for k in found.locks
    )
    asked = sum(len(q["ask"]) for q in questions[: ends[0]])
    print(f"{ends[0]} kinds of lock, {asked:,} answers as fractions")
    print(f"{ends[1] - ends[0]:,} locks as fractions at the asks left")
    print(f"{ends[2] - ends[1]:,} locks as decimals, {worst:.0e} apart at most")
    print(f"{different} different")
    print(f"{one:,} of {len(found.locks):,} locks leave exactly one team able to win")
    print("Locks with both teams holding cards:")
    for memory in found.rates:
        mine = [k for k in found.locks if k.memory == memory and k.start.waiting]
        print(f"{memory:>8}: {len(mine):3} locked, {finish[memory]:6.1f} should finish, "
              f"{sum(k.finished for k in mine):3} did")  # fmt: skip
    return not different and one == len(found.locks)


# ---------------------------------------------------------------- how long a lock lasts


def between(chances: Sequence[float]) -> tuple[int, int]:
    """The middle 95% of how many of these happen, each on its own."""
    ways = [1.0]
    for p in chances:
        ways = [a * (1 - p) + b * p for a, b in zip([*ways, 0.0], [0.0, *ways], strict=True)]
    total, low = 0.0, None
    for n, p in enumerate(ways):
        total += p
        if low is None and total > 0.025:
            low = n
        if total >= 0.975:
            return low or 0, n
    raise AssertionError("the chances add up to less than they should")


def lasting(found: Locks) -> None:
    """The chain's opened locks beside the real ones, and how long they would last with no limit."""
    print("\nOpened by so many asks after the lock: the games, and the chain's middle 95%")
    print(
        "| B1 memory | Locks | " + " | ".join(map(str, AGES[:-1])) + " | Half | Mean | 99 in 100 |"
    )
    for memory, rate in found.rates.items():
        mine = [k for k in found.locks if k.memory == memory and k.start.waiting]
        if not rate:
            continue
        cells: list[str] = []
        for age in AGES[:-1]:
            real = sum(k.finished and k.asks - k.start.after_asks <= age for k in mine)
            low, high = between([predicted_finish(k.start, float(rate), age) for k in mine])
            cells.append(f"{real} ({low} to {high})")
        kinds = Counter((k.start.need, k.start.held) for k in mine)
        starts = {kind: LockStart(-(10**9), *kind) for kind in kinds}

        def share(asks: int, kinds: Counter[Any] = kinds, starts: dict[Any, LockStart] = starts,
                  rate: Fraction = rate, locks: int = len(mine)) -> float:  # fmt: skip
            return sum(n * predicted_finish(starts[k], float(rate), asks)
                       for k, n in kinds.items()) / locks  # fmt: skip

        means = storm([
            {"exact": True, "constants": constants(starts[k], rate), "ask": ['R=? [F "over"]']}
            for k in kinds
        ])  # fmt: skip
        mean = sum(n * float(Fraction(m[0])) for n, m in zip(kinds.values(), means, strict=True))
        until = [bisect_left(range(10**9), goal, key=share) for goal in (0.5, 0.99)]
        print(f"| {memory} | {len(mine)} | " + " | ".join(cells)
              + f" | {until[0]:,} | {mean / len(mine):,.0f} | {until[1]:,} |")  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("--from", dest="full", type=Path, help="the full file of scripts/dy1.py")
    args = parser.parse_args()
    if args.full:
        take(args.full, LOCKS)
    found = read()
    if not check(found):
        raise SystemExit("Storm and docs/dy1.md do not agree")
    lasting(found)


if __name__ == "__main__":
    main()
