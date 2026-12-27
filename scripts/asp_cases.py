"""Positions from bot games for the page of rules in ``languages/asp`` (LG2).

    uv run python scripts/asp_cases.py write /tmp/asp --positions 10000
    uv run --with clingo==5.8.3 python languages/asp/run.py \\
        /tmp/asp/positions.jsonl /tmp/asp/clingo.jsonl
    uv run python scripts/asp_cases.py compare /tmp/asp

``positions.jsonl`` holds what the solver is given, as facts in ``where.lp``'s words: the events
remembered as they happened, the sets out of play, the hand sizes and the hand of whoever is
looking. All of it comes straight from the game's public record and the state. Nothing that Layer 1
works out is in it, not even which facts matter. ``layer1.jsonl`` holds Layer 1's answer for each
position, and Layer 2's count of the deals where it is at most ``MOST``. The solver is told only
whether a position is one to count.

``--truth`` gives the solver every seat's hand instead. The page must then find one deal, the true
one: this tests the page and the facts by themselves, with neither layer.

``compare`` holds the two answers side by side: for every card the same seats, and where the deals
were counted, the same number. It prints every difference, and exits 1 if there is one.

``keep`` writes a few of the positions with Clingo's answers for ``test_rules_page.py``.

Games of random players, B0s, B1s and B2s; bot games only, never a person's.
"""

import argparse
import json
import sys
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from random import Random
from typing import Any, Final

from check_layer1 import FIRST_SEEDS, actions_of

from fish_agents.layer2 import count_deals
from fish_rules.cards import CARDS, CARDS_PER_SET, SEATS, Seat, set_of
from fish_rules.deduce.solve import deduce
from fish_rules.engine import apply
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.state import State, new_game
from fish_rules.view import latest_event, project

MOST: Final = 100_000
"""Deals are counted where at most this many fit."""
A_GAME: Final = 25
"""Positions taken from each game."""
MEMORIES: Final[dict[str, int | None]] = {"full": None, "last-8": 8, "none": 0}

GAMES_KEPT: Final = 9
KEPT: Final = Path("packages/fish-research/tests/vectors/rules_page.json")

type Moment = tuple[State, tuple[Event, ...]]


def moments(who: str, seed: int) -> list[Moment]:
    """The state after every event of one game, and the events so far; first the deal."""
    state, last = new_game(seed), None
    events: list[Event] = []
    out: list[Moment] = [(state, ())]
    for action in actions_of(who, seed):
        state, records = apply(state, action)
        last = latest_event(records, last)
        new = [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
        if new:
            events += new
            out.append((state, tuple(events)))
    return out


def facts(state: State, events: Sequence[Event], seats: Sequence[Seat]) -> str:
    """What someone sees who remembers ``events`` and is shown the hands of ``seats``."""
    out = [f"last({len(events)})."]
    for t, event in enumerate(events):
        match event:
            case AskEvent():
                answer = "yes" if event.success else "no"
                out.append(f"ask({t},{event.asker},{event.target},{event.card},{answer}).")
            case CallEvent():
                out.append(f"call({t},{event.set_id}).")
                first = event.set_id * CARDS_PER_SET
                out += [f"shown({t},{first + n},{p})." for n, p in enumerate(event.holders)]
            case ChoiceEvent():
                pass  # who takes the turn says nothing of where the cards are
    out += [f"scored({s})." for s, by in enumerate(state.scored_by) if by is not None]
    out += [f"size({p},{len(hand)})." for p, hand in enumerate(state.hands)]
    out += [f"hand({p},{card})." for p in seats for card in state.hands[p]]
    return " ".join(out)


def position(rng: Random, moment: Moment, *, truth: bool) -> tuple[dict[str, Any], dict[str, Any]]:
    """What the solver is given at a moment for a random view and memory, and Layer 1's answer."""
    state, events = moment
    seat = rng.choice([*SEATS, None])
    memory = rng.choice(list(MEMORIES))
    kept = MEMORIES[memory]
    remembered = events if kept is None else events[max(0, len(events) - kept) :]
    looking = SEATS if truth else () if seat is None else (seat,)
    asked = {"facts": facts(state, remembered, looking)}
    if truth:
        holders = {str(c): [state.holder(c)] for c in CARDS if state.scored_by[set_of(c)] is None}
        return asked | {"count": True}, {"seats": holders, "deals": 1}
    view = project(state, 0 if seat is None else seat, events[-1] if events else None)
    found = deduce(view, remembered, use_hand=seat is not None)
    fitting = count_deals(found.constraints)
    counted = fitting <= MOST
    seats = {str(c): list(found.possible(c)) for c in CARDS if found.possible(c)}
    kind = {"view": "public" if seat is None else "a seat's", "seat": seat, "memory": memory}
    return asked | {"count": counted}, kind | {
        "seats": seats, "deals": fitting if counted else None}  # fmt: skip


def write(folder: Path, positions: int, *, truth: bool) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    done = game = 0
    with (
        (folder / "positions.jsonl").open("w", encoding="utf-8") as asked,
        (folder / "layer1.jsonl").open("w", encoding="utf-8") as answers,
    ):
        while done < positions:
            who = list(FIRST_SEEDS)[game % len(FIRST_SEEDS)]
            seed = 2 * 10**10 + game
            rng = Random(f"lg2/{seed}")
            played = moments(who, seed)
            for _ in range(min(A_GAME, positions - done)):
                at = rng.randrange(len(played))
                given, answer = position(rng, played[at], truth=truth)
                name = {"id": done, "game": f"{who} {seed}", "event": at}
                asked.write(json.dumps({"id": done} | given) + "\n")
                answers.write(json.dumps(name | answer) + "\n")
                done += 1
            game += 1
    print(f"{done:,} positions from {game} games in {folder}")


def compare(folder: Path) -> bool:
    """Every position's two answers, and what there was to get wrong."""
    totals: dict[str, Counter[str]] = defaultdict(Counter)
    different = 0
    with (
        (folder / "layer1.jsonl").open(encoding="utf-8") as ours,
        (folder / "clingo.jsonl").open(encoding="utf-8") as theirs,
    ):
        for mine, other in zip(ours, theirs, strict=True):
            a, b = json.loads(mine), json.loads(other)
            if a["id"] != b["id"]:
                raise ValueError(f"position {a['id']} was compared with {b['id']}")
            row = totals[f"{a.get('view', 'every hand')} | {a.get('memory', 'full')}"]
            row["positions"] += 1
            row["cards"] += len(a["seats"])
            row["open"] += sum(len(seats) > 1 for seats in a["seats"].values())
            row["counted"] += a["deals"] is not None
            row["deals"] += a["deals"] or 0
            if a["seats"] == b["seats"] and a["deals"] == b["deals"]:
                continue
            different += 1
            row["different"] += 1
            print(f"DIFFERS: position {a['id']} ({a['game']}, after {a['event']} events)")
            for card in sorted(set(a["seats"]) | set(b["seats"] or {}), key=int):
                one, two = a["seats"].get(card), (b["seats"] or {}).get(card)
                if one != two:
                    print(f"  card {card}: ours {one}, Clingo {two}")
            if a["deals"] != b["deals"]:
                print(f"  deals: ours {a['deals']}, Clingo {b['deals']}")
    print("| View | Memory | Positions | Cards in play | Open cards | Counted | Deals counted "
          "| Different |\n|---|---|---|---|---|---|---|---|")  # fmt: skip
    columns = ("positions", "cards", "open", "counted", "deals", "different")
    for name in sorted(totals):
        print(f"| {name} | " + " | ".join(f"{totals[name][c]:,}" for c in columns) + " |")
    whole = sum(totals.values(), Counter[str]())
    print("| all | | " + " | ".join(f"{whole[c]:,}" for c in columns) + " |")
    return different == 0


def keep(folder: Path, out: Path) -> None:
    """A few positions with Clingo's answers, for the tests: from each of nine games, one of each
    view and memory it has, with its deals counted if there is one. B2's games are left out, since
    they take long to play again."""
    chosen: dict[str, dict[tuple[str, str], dict[str, Any]]] = {}
    with (
        (folder / "layer1.jsonl").open(encoding="utf-8") as ours,
        (folder / "clingo.jsonl").open(encoding="utf-8") as theirs,
    ):
        for mine, other in zip(ours, theirs, strict=True):
            a, b = json.loads(mine), json.loads(other)
            who, seed = a["game"].split()
            if who == "B2" or (a["game"] not in chosen and len(chosen) == GAMES_KEPT):
                continue
            of_game = chosen.setdefault(a["game"], {})
            kind = (a["view"], a["memory"])
            if kind in of_game and (of_game[kind]["deals"] is not None or b["deals"] is None):
                continue
            of_game[kind] = {
                "who": who, "seed": int(seed), "event": a["event"], "seat": a["seat"],
                "memory": MEMORIES[a["memory"]], "seats": b["seats"], "deals": b["deals"],
            }  # fmt: skip
    kept = [row for of_game in chosen.values() for row in of_game.values()]
    lines = ",\n".join(json.dumps(row, separators=(",", ":")) for row in kept)
    out.write_text(f"[\n{lines}\n]\n", encoding="utf-8")
    print(f"{len(kept)} positions kept in {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Positions for the page of rules (LG2).")
    parser.add_argument("step", choices=("write", "compare", "keep"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--positions", type=int, default=10_000)
    parser.add_argument("--out", type=Path, default=KEPT, help="where keep writes")
    parser.add_argument("--truth", action="store_true", help="show the solver every hand")
    args = parser.parse_args()
    if args.step == "write":
        write(args.folder, args.positions, truth=args.truth)
    elif args.step == "keep":
        keep(args.folder, args.out)
    elif not compare(args.folder):
        sys.exit(1)


if __name__ == "__main__":
    main()
