"""The random-asking reference (D164) from its definition, by ProbLog (LG23; docs/placebo.md §9).

    uv run python scripts/random_asker.py
    uv run python scripts/random_asker.py --real

``languages/problog/asker.pl`` tells a story: an even deal, and players who pick evenly among their
legal asks. It has no formula in it. This script gives it what was seen in small games, and compares
the chance of each card at each seat with our method's, which weighs every deal that fits by one
over the number of legal asks, for each ask made. Both are fractions, and have to be the same.

- **By hand**: miniature C after one ask that missed.
- **Miniature B**: every history of up to four asks, as everybody sees it.
- **Miniatures C, D and E**: histories of random play, of one to six asks, as everybody or as one
  player sees them. Most are of C, the only one where such asks can say anything.

Then it asks, in Python alone and of every short history, where such asks say anything at all: where
the chances are not those of counting deals.

``--real`` does the same for late positions of whole games of Fish, against ``fish_research.walk``,
the code that scores the reference on people's games. ProbLog is told the whole public record, the
hand of whoever is looking, and where the hidden cards may have been dealt. Then the way ``walk``
works when too many deals fit to weigh them all, by sampling, is held up to its exact answer.

Bot games and miniatures only, never a person's.
"""

import argparse
import json
import os
import subprocess
import tempfile
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from fractions import Fraction
from itertools import count, product
from pathlib import Path
from random import Random
from statistics import fmean
from typing import Final

import numpy as np

from fish_agents.layer2 import Deals
from fish_agents.memory import FULL
from fish_research.features import Hands, deduced, synthetic_table
from fish_research.features import Table as Record
from fish_research.mini import A, B, C, D, E, Mini, Table, ask, asks, deals, start
from fish_research.synthetic import Player, play, read_record
from fish_research.walk import FEW, believe, random_askers
from fish_rules.cards import (
    CARDS,
    CARDS_PER_SET,
    HAND_SIZE,
    NUM_SETS,
    SEATS,
    Hand,
    set_of,
    team_of,
)
from fish_rules.events import AskEvent, CallEvent

RUN: Final = Path(__file__).parents[1] / "languages/problog/run.py"
PROBLOG: Final = ("uv", "run", "--no-project", "--with", "problog==2.3.0", "--with",
                  "pysdd==1.0.7", "python", str(RUN))  # fmt: skip
SHAPES: Final = {"A": A, "B": B, "C": C, "D": D, "E": E}
CLOSE: Final = 1e-12
LONG: Final = 99
"""A limit on asks that no history here reaches."""

type Seen = tuple[int, int, int, bool]
"""Who asked whom for which card, and whether it was there."""
type Place = tuple[int | None, ...]
type Chances = dict[tuple[int, int], Fraction]


@dataclass(frozen=True, slots=True)
class Case:
    game: str
    seen: tuple[Seen, ...]
    seat: int | None
    """Whose view it is, or everybody's."""
    hand: tuple[int, ...] = ()
    """The cards that seat was dealt."""


# ---------------------------------------------------------------- our method


def follow(m: Mini, deal: Place, seen: Sequence[Seen]) -> tuple[Table, Fraction] | None:
    """The table after what was seen, if it can have come from ``deal``, and the chance that players
    who pick evenly made those asks."""
    t, chance = start(m, deal, 0), Fraction(1)
    for asker, target, card, hit in seen:
        legal = asks(m, t)
        if t.turn != asker or (target, card) not in legal:
            return None
        t, answer = ask(m, t, target, card)
        if answer != hit:
            return None
        chance /= len(legal)
    return t, chance


def ours(case: Case, *, even: bool = False) -> Chances:
    """Where each card is, by weighing the deals. ``even``: by counting them only, as B2 does."""
    m = Mini(SHAPES[case.game], LONG)
    held: Counter[tuple[int, int]] = Counter()
    chances: dict[tuple[int, int], Fraction] = {}
    total = Fraction(0)
    for deal in deals(m.shape):
        if case.seat is not None and any(
            (holder == case.seat) != (card in case.hand) for card, holder in enumerate(deal)
        ):
            continue
        found = follow(m, deal, case.seen)
        if found is None:
            continue
        weight = Fraction(1) if even else found[1]
        total += weight
        for card, holder in enumerate(found[0].place):
            assert holder is not None
            at = (card, holder)
            chances[at] = chances.get(at, Fraction(0)) + weight
            held[at] += 1
    return {at: p / total for at, p in chances.items()}


# ---------------------------------------------------------------- the story


def told(case: Case) -> str:
    """The case in ``asker.pl``'s words."""
    g = SHAPES[case.game]
    size, seats = g.set_size, range(g.seats)

    def named(card: int) -> str:
        return f"card({card // size},{card % size})"

    cards = range(g.sets * size)
    cells = [str(case.seat) if card in case.hand else "hidden" for card in cards]
    sets = (f"set({k},[{','.join(cells[k * size : (k + 1) * size])}])" for k in range(g.sets))
    room = (f"{s}-{0 if s == case.seat else g.hand}" for s in seats)
    seen = (f"ask({a},{b},{named(card)},{'yes' if hit else 'no'})" for a, b, card, hit in case.seen)
    return "\n".join([
        *(f"team({s},{s // g.team})." for s in seats),
        *(f"wanted({named(card)})." for card in cards),
        "may(_, _).",
        f"dealt([{','.join(sets)}]).",
        f"room([{','.join(room)}]).",
        "first(0).",
        f"seen([{','.join(seen)}]).",
    ])  # fmt: skip


def listen(said: Mapping[str, str], size: int) -> Chances:
    """ProbLog's answer: ``at(card(1,0),2)`` is card 0 of set 1 at seat 2."""
    out: Chances = {}
    for what, p in said.items():
        k, i, seat = (int(x) for x in what.translate(str.maketrans("atcrd()", "       "))
                      .replace(" ", "").split(","))  # fmt: skip
        if Fraction(p):
            out[k * size + i, seat] = Fraction(p)
    return out


def ask_problog(programs: Sequence[str], workers: int) -> list[dict[str, str]]:
    def part(n: int) -> list[dict[str, str]]:
        with tempfile.TemporaryDirectory() as folder:
            cases, answers = Path(folder) / "cases.jsonl", Path(folder) / "answers.jsonl"
            mine = programs[n::workers]
            cases.write_text("".join(json.dumps(p) + "\n" for p in mine), encoding="utf-8")
            subprocess.run([*PROBLOG, str(cases), str(answers)], check=True,
                           stderr=subprocess.DEVNULL)  # fmt: skip
            return [json.loads(x)["at"] for x in answers.read_text(encoding="utf-8").splitlines()]

    out: list[dict[str, str]] = [{}] * len(programs)
    with ThreadPoolExecutor(workers) as pool:
        for n, found in enumerate(pool.map(part, range(workers))):
            out[n::workers] = found
    return out


# ---------------------------------------------------------------- the cases


def histories(game: str, most: int) -> Iterator[tuple[Seen, ...]]:
    """Every history of one to ``most`` asks that some deal allows, seat 0 first."""
    m = Mini(SHAPES[game], LONG)

    def longer(seen: tuple[Seen, ...], tables: list[Table]) -> Iterator[tuple[Seen, ...]]:
        if len(seen) == most:
            return
        after: dict[Seen, list[Table]] = {}
        for t in tables:
            for target, card in asks(m, t):
                assert t.turn is not None
                new, hit = ask(m, t, target, card)
                after.setdefault((t.turn, target, card, hit), []).append(new)
        for one in sorted(after):
            yield (*seen, one)
            yield from longer((*seen, one), after[one])

    return longer((), [start(m, deal, 0) for deal in deals(m.shape)])


def played(game: str, rng: Random, length: int, seat: int | None) -> Case:
    """A history of random play from a random deal, as ``seat`` or as everybody sees it."""
    m = Mini(SHAPES[game], LONG)
    g = m.shape
    while True:
        places = [s for s in range(g.seats) for _ in range(g.hand)]
        rng.shuffle(places)
        t, seen = start(m, tuple(places), 0), list[Seen]()
        while len(seen) < length and (legal := asks(m, t)):
            target, card = rng.choice(legal)
            assert t.turn is not None
            asker = t.turn
            t, hit = ask(m, t, target, card)
            seen.append((asker, target, card, hit))
        if len(seen) == length:
            hand = tuple(c for c, s in enumerate(places) if s == seat)
            return Case(game, tuple(seen), seat, hand)


MANY: Final = {"C": (8, 120), "D": (2, 20), "E": (2, 20)}
"""Histories as everybody sees them, and as one player does. Asks can only say something in C."""


def cases(share: float) -> list[Case]:
    out = [Case("C", ((0, 2, 0, False),), None)]
    out += [Case("B", seen, None) for seen in histories("B", 4)]
    for game, (public, views) in MANY.items():
        rng = Random(f"lg23/{game}")
        out += [played(game, rng, 1 + n % 6, None) for n in range(round(share * public))]
        out += [played(game, rng, 1 + n % 6, rng.randrange(SHAPES[game].seats))
                for n in range(round(share * views))]  # fmt: skip
    return out


# ---------------------------------------------------------------- the comparison


def compare(found: Sequence[Case], workers: int) -> bool:
    said = ask_problog([told(case) for case in found], workers)
    total: Counter[tuple[str, str]] = Counter()
    speaks: Counter[tuple[str, str]] = Counter()
    entries = different = 0
    for case, answer in zip(found, said, strict=True):
        a, b = ours(case), listen(answer, SHAPES[case.game].set_size)
        kind = (case.game, "everybody" if case.seat is None else "a player")
        total[kind] += 1
        speaks[kind] += a != ours(case, even=True)
        entries += len(a)
        if a != b:
            different += 1
            if different <= 3:
                print(f"DIFFERENT {case}")
    first = listen(said[0], 4)
    print(f"by hand: seat 0 holds each other card of the set it asked in with chance "
          f"{first[1, 0]}, so both are of that set with chance {3 * first[1, 0] - 1}")  # fmt: skip
    print("| Miniature | Seen by | Positions | Not as by counting |")
    for kind, n in total.items():
        print(f"| {kind[0]} | {kind[1]} | {n} | {speaks[kind]} |")
    print(f"{len(found)} positions, {entries:,} chances, {different} positions different")
    return not different


def where_asks_speak(lengths: Mapping[str, int]) -> None:
    """Of every history, those where random asks say more than counting deals does."""
    print("\n| Miniature | " + " | ".join(f"{n} asks" for n in range(1, 6)) + " |")
    for game, most in lengths.items():
        every: Counter[int] = Counter()
        some: Counter[int] = Counter()
        for seen in histories(game, most):
            case = Case(game, seen, None)
            every[len(seen)] += 1
            some[len(seen)] += ours(case) != ours(case, even=True)
        print(f"| {game} | " + " | ".join(f"{some[n]:,} of {every[n]:,}" if every[n] else "-"
                                          for n in range(1, 6)) + " |", flush=True)  # fmt: skip


# ---------------------------------------------------------------- whole games

GAMES: Final = {"careful, asking at random": 21_300_000_000, "B1": 21_400_000_000}
FITTING: Final = (2, 8)
"""Deals that fit, for ProbLog."""
FLOOR: Final = 0.001
"""Spread over the seats a card may be with when the reference is scored, as B3's is (D162)."""
STEPS: Final = 900
"""Deals times events, for ProbLog: about 0.15 seconds each."""


@dataclass(frozen=True, slots=True)
class Spot:
    who: str
    seed: int
    table: Record
    seen: int
    seat: int
    hand: Hand
    fitting: int


def record(who: str, seed: int) -> tuple[Record, tuple[Hands, ...]]:
    if who == "B1":
        return synthetic_table(read_record(play([Player("b1-v1", FULL)] * len(SEATS), seed)))
    return random_askers(seed)


def spots(who: str, games: int, low: int, high: int, steps: int | None) -> Iterator[Spot]:
    """One position from each of so many games: the first, looking every fifth event at every seat,
    with so many fitting deals, where random asks say something counting does not."""
    found = 0
    for seed in count(GAMES[who]):
        if found == games:
            return
        table, hands = record(who, seed)
        for seen, seat in product(range(40, len(table.shown), 5), SEATS):
            hand = hands[seen][seat]
            fitting = Deals(deduced(table, seen, seat, hand).constraints).total
            if not low <= fitting <= high or (steps and fitting * seen > steps):
                continue
            exact, _ = believe(table, seen, seat, hand, "ASKERS", 0)
            if abs(exact.perfect - exact.b2).max() > 0.01:
                found += 1
                yield Spot(who, seed, table, seen, seat, hand, fitting)
                break


def told_whole(spot: Spot) -> str:
    """A whole game in ``asker.pl``'s words, up to ``spot.seen`` events."""
    fits = Deals(deduced(spot.table, spot.seen, spot.seat, spot.hand).constraints)
    may: list[set[int]] = [set() for _ in CARDS]
    for n in range(fits.total):
        for seat, hand in enumerate(fits.nth(n)):
            for card in hand:
                may[card].add(seat)
    cells = [str(min(m)) if len(m) == 1 else "hidden" for m in may]

    def named(card: int) -> str:
        return f"card({set_of(card)},{card % CARDS_PER_SET})"

    seen: list[str] = []
    turn = spot.table.first
    for item in spot.table.shown[: spot.seen]:
        event = item.event
        if isinstance(event, AskEvent):
            answer = "yes" if event.success else "no"
            seen.append(f"ask({event.asker},{event.target},{named(event.card)},{answer})")
            turn = event.asker if event.success else event.target
        elif isinstance(event, CallEvent):
            seen.append(f"called({event.set_id})")
        if item.turn is not None and item.turn != turn:
            turn = item.turn
            seen.append(f"turn({turn})")
    sets = (f"set({k},[{','.join(cells[k * CARDS_PER_SET : (k + 1) * CARDS_PER_SET])}])"
            for k in range(NUM_SETS))  # fmt: skip
    room = (f"{s}-{HAND_SIZE - cells.count(str(s))}" for s in SEATS)
    hidden = [card for card in CARDS if len(may[card]) > 1]
    return "\n".join([
        *(f"team({s},{team_of(s)})." for s in SEATS),
        *(f"wanted({named(card)})." for card in hidden),
        *(f"may({named(card)},{s})." for card in hidden for s in sorted(may[card])),
        f"dealt([{','.join(sets)}]).",
        f"room([{','.join(room)}]).",
        f"first({spot.table.first}).",
        f"seen([{','.join(seen)}]).",
    ])  # fmt: skip


def real(games: int, workers: int) -> bool:
    found = [spot for who in GAMES for spot in spots(who, games, *FITTING, STEPS)]
    print("| Game | Seed | Events | Deals that fit | Hidden cards | Largest difference |")
    good = True
    for spot, answer in zip(found, ask_problog([told_whole(s) for s in found], workers),
                            strict=True):  # fmt: skip
        theirs = listen(answer, CARDS_PER_SET)
        exact, _ = believe(spot.table, spot.seen, spot.seat, spot.hand, "ASKERS", 0)
        off = max(
            abs(float(theirs.get((card, seat), Fraction(0))) - exact.perfect[n, seat])
            for n, card in enumerate(exact.cards) for seat in SEATS
        )  # fmt: skip
        good &= off < CLOSE
        print(f"| {spot.who} | {spot.seed} | {spot.seen} | {spot.fitting} | {len(exact.cards)} "
              f"| {off:.0e} |", flush=True)  # fmt: skip
    return good


def sampled(games: int, seed: int = 1) -> None:
    """How far the sampling is from the exact answer, and from itself: its two crowds. In bits, it
    is what the sampled chances score less than the exact ones, if the exact ones are right."""
    print("\n| Game | Deals that fit | Positions | Mean difference from exact, one crowd "
          "| Mean difference between the two | Largest from exact, both together "
          "| Bits per card lost |")  # fmt: skip
    for who, (low, high) in product(GAMES, (FITTING, (50, 500), (501, FEW))):
        errors: list[float] = []
        between: list[float] = []
        worst = 0.0
        lost = cards = 0.0
        for spot in spots(who, games, low, high, None):
            given = (spot.table, spot.seen, spot.seat, spot.hand, "ASKERS", seed)
            exact, _ = believe(*given)
            one, two = believe(*given, few=0)
            errors += [float(abs(x.perfect - exact.perfect).mean()) for x in (one, two)]
            between.append(float(abs(one.perfect - two.perfect).mean()))
            together = (one.perfect + two.perfect) / 2
            worst = max(worst, float(abs(together - exact.perfect).max()))
            can = exact.b2 > 0
            spread = (1 - FLOOR) * together + FLOOR * can / can.sum(axis=1, keepdims=True)
            true = exact.perfect
            lost += float(
                (
                    true * np.log2(np.divide(true, spread, out=np.ones_like(true), where=true > 0))
                ).sum()
            )
            cards += len(exact.cards)
        print(f"| {who} | {low} to {high:,} | {len(between)} | {fmean(errors):.4f} "
              f"| {fmean(between):.4f} | {worst:.3f} | {lost / cards:.5f} |",
              flush=True)  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("--share", type=float, default=1, help="of the histories of random play")
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--real", action="store_true", help="whole games of Fish")
    parser.add_argument("--games", type=int, default=10, help="of each kind, with --real")
    args = parser.parse_args()
    if args.real:
        if not real(args.games, args.workers):
            raise SystemExit("ProbLog and fish_research.walk do not agree")
        sampled(2 * args.games)
        return
    if not compare(cases(args.share), args.workers):
        raise SystemExit("ProbLog and our method do not agree")
    if args.share >= 1:
        where_asks_speak({"A": 4, "B": 5, "C": 2, "D": 2, "E": 2})


if __name__ == "__main__":
    main()
