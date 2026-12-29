"""The map of a game's stages, counted from games the engine plays (LG22; docs/rules.md).

    uv run python scripts/stages.py count --games 2000 --workers 2
    uv run python scripts/stages.py draw
    uv run python scripts/stages.py count --stored /tmp/crowd.jsonl

A game is always at one of seven stages (``fish_rules.state.Phase``). ``count`` notes the stage
before and after every action of LG11's games (``scripts/second_reader.py``: by chance in both ways
of playing, and steered to where chance seldom goes). It lays every arrow, with its cause, beside
``MAP``, which was written from the ruleset before anything was counted. It fails if there is an
arrow or a cause that the map does not have, or has only for the other way of playing, and if one
of the map's was never seen.

``draw`` does the same and then writes docs/stages.dot, and draws docs/stages.svg from it, which
needs Graphviz.

``--stored`` reads games as lines of ``{"seed": "…", "actions": […]}``, as website games. They go
where their players took them, so there an arrow that was never seen is no fault.
"""

import argparse
import multiprocessing as mp
import subprocess
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from textwrap import wrap
from typing import Final

from second_reader import Game, golden, random_games, stored

from fish_rules.engine import apply
from fish_rules.state import Phase, new_game

type Seen = Counter[tuple[str, str, str, str]]
"""How often: the way of playing, the stage before, the stage after, and the action between."""

DOT: Final = Path(__file__).parents[1] / "docs/stages.dot"
SVG: Final = DOT.with_suffix(".svg")
DEAL: Final = "deal"
"""Where every game comes from. It is not a stage."""


@dataclass(frozen=True, slots=True)
class Arrow:
    """One way from a stage to a stage: what happens, by which rules, and by which actions in the
    environment and on the website (none where it does not happen)."""

    before: str
    after: str
    what: str
    rules: tuple[str, ...]
    environment: frozenset[str]
    website: frozenset[str]


def _arrow(
    before: str, after: str, what: str, rules: str, environment: str, website: str | None = None
) -> Arrow:
    """Actions are names with spaces between; the website's are the environment's if not given."""
    site = environment if website is None else website
    return Arrow(
        before,
        after,
        what,
        tuple(rules.split()),
        frozenset(environment.split()),
        frozenset(site.split()),
    )


MAP: Final = (
    _arrow("deal", "turn", "first player drawn", "R.1.4", "new_game"),
    _arrow("turn", "turn", "ask", "R.3.3", "Ask"),
    _arrow("turn", "window", "window opens", "R.4.2 R.8.3", "OpenWindow"),
    _arrow("turn", "assign", "call on a turn", "R.4.2", "Call", ""),
    _arrow("turn", "runout", "ask takes a team's last card", "R.6.2", "Ask"),
    _arrow("turn", "over", "1,000th ask", "R.8.2", "Ask"),
    _arrow("window", "window", "a player answers", "R.4.3 R.8.9", "Declare Pass", "Declare"),
    _arrow("window", "turn", "closes, nobody declared", "R.4.2", "CloseWindow", ""),
    _arrow("window", "assign", "closes, first in priority calls", "R.4.3 R.8.1", "CloseWindow"),
    _arrow("assign", "choose", "caller's team scores", "R.5.2", "Assign"),
    _arrow("assign", "vote", "other team scores", "R.5.2", "Assign", "Assign AssignTimeout"),
    _arrow(
        "assign", "runout", "a team has no cards left", "R.6.2", "Assign", "Assign AssignTimeout"
    ),
    _arrow("assign", "over", "a fifth set", "R.7.2", "Assign", "Assign AssignTimeout"),
    _arrow("choose", "turn", "caller chooses", "R.5.2", "Choose", "Choose ChoiceTimeout"),
    _arrow("vote", "vote", "a vote, not the last", "R.5.2", "Vote"),
    _arrow("vote", "turn", "vote ends", "R.5.2", "Vote", "Vote ChoiceTimeout"),
    _arrow("runout", "assign", "selected caller names a set", "R.6.2", "Call"),
)
"""The arrows the ruleset asks for (LG22's plan, §2)."""


def walk(game: Game) -> Seen:
    """Every step of one game."""
    _, way, seed, actions = game
    state = new_game(seed)
    seen: Seen = Counter({(way, DEAL, state.phase.value, "new_game"): 1})
    for action in actions:
        before = state.phase
        state, _ = apply(state, action)
        seen[way, before.value, state.phase.value, type(action).__name__] += 1
    return seen


def numbered(n: int) -> Seen:
    """The steps of LG11's random games number ``n``."""
    return total(walk(game) for game in random_games(n, 1))


def total(parts: Iterable[Seen]) -> Seen:
    out: Seen = Counter()
    for part in parts:
        out.update(part)
    return out


def differences(seen: Seen, *, every: bool) -> Iterator[str]:
    """Where the games and the map disagree. ``every``: each of the map's arrows should be there."""
    asked = {
        (way, a.before, a.after, action)
        for a in MAP
        for way, actions in (("environment", a.environment), ("website", a.website))
        for action in actions
    }
    for way, before, after, action in sorted(set(seen) - asked):
        n = seen[way, before, after, action]
        yield f"not on the map: {before} to {after} by {action}, {way}, {n:,} times"
    if every:
        for way, before, after, action in sorted(asked - set(seen)):
            yield f"never seen: {before} to {after} by {action}, {way}"


NAMES: Final = {
    DEAL: "deal",
    "turn": "TURN",
    "window": "WINDOW",
    "assign": "ASSIGNMENT",
    "choose": "CHOICE",
    "vote": "VOTE",
    "runout": "RUN-OUT",
    "over": "OVER",
}


PLACES: Final = {
    ("turn", "turn"): "tailport=ne, headport=e",
    ("turn", "assign"): "tailport=s",
    ("turn", "runout"): "tailport=w",
    ("turn", "over"): "tailport=w",
    ("window", "turn"): "headport=sw",
    ("assign", "over"): "weight=5",
    ("choose", "turn"): "headport=se",
    ("vote", "turn"): "headport=se",
}
"""Where arrows leave and arrive, so that none crosses another's words."""


def dot(seen: Seen) -> str:
    """The picture, in DOT: an arrow for every way from stage to stage that the games took, with
    what happens and the rules from ``MAP``. Dashed: it happens only in the environment."""
    taken = {(before, after) for _, before, after, _ in seen}
    lines = [
        "// Written by scripts/stages.py from games the engine played. Do not edit.",
        "digraph stages {",
        "  graph [nodesep=0.3, ranksep=0.45, bgcolor=white];",
        '  node [shape=box, style=rounded, fontname="Helvetica-Bold", fontsize=16];',
        '  edge [fontname="Helvetica", fontsize=14, arrowsize=0.8];',
        '  deal [shape=plaintext, fontname="Helvetica"];',
        "  over [peripheries=2];",
        "  {rank=sink; over;}",
        "  {rank=same; vote; choose; runout;}",
    ]
    lines += [f'  {stage} [label="{name}"];' for stage, name in NAMES.items()]
    for a in MAP:
        if (a.before, a.after) in taken:
            words = [*wrap(a.what, 13), ", ".join(a.rules)]
            text = "\\n".join(f" {line} " for line in words)
            look = [f'label="{text}"']
            if place := PLACES.get((a.before, a.after)):
                look.append(place)
            if not a.website:
                look.append("style=dashed")
            lines.append(f"  {a.before} -> {a.after} [{', '.join(look)}];")
    return "\n".join([*lines, "}", ""])


def table() -> str:
    """The map in words, for docs/rules.md and for whoever cannot see the picture."""
    rows = ["| From | To | What happens | Rules | Where |", "| --- | --- | --- | --- | --- |"]
    for a in MAP:
        where = "both" if a.website else "environment"
        names = (NAMES[a.before].lower(), NAMES[a.after].lower())
        rows.append(f"| {names[0]} | {names[1]} | {a.what} | {', '.join(a.rules)} | {where} |")
    return "\n".join(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="The map of a game's stages.")
    parser.add_argument("what", choices=("count", "draw"))
    parser.add_argument("--games", type=int, default=200, help="numbers of random games to play")
    parser.add_argument("--stored", type=Path, help="count these games and not the random ones")
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    with mp.get_context("spawn").Pool(args.workers) as pool:
        if args.stored is not None:
            seen = total(pool.imap_unordered(walk, stored(args.stored)))
        else:
            seen = total(map(walk, golden()))
            seen += total(pool.imap_unordered(numbered, range(args.games)))
    if args.what == "draw":
        if faults := list(differences(seen, every=True)):
            raise SystemExit("\n".join(["not drawn, since the games and the map differ:", *faults]))
        DOT.write_text(dot(seen), encoding="utf-8")
        with SVG.open("wb") as out:
            subprocess.run(["dot", "-Tsvg", str(DOT)], stdout=out, check=True)
        print(table())
        print(f"wrote {DOT} and {SVG}; the table above belongs in docs/rules.md")
        return 0
    print(f"{'from':8}{'to':8}{'environment':>13}{'website':>13}  what, and by which actions")
    for a in MAP:
        counts = [
            sum(n for (w, b, c, _), n in seen.items() if (w, b, c) == (way, a.before, a.after))
            for way in ("environment", "website")
        ]
        by = Counter[str]()
        for (_, b, c, action), n in seen.items():
            if (b, c) == (a.before, a.after):
                by[action] += n
        causes = ", ".join(f"{action} {n:,}" for action, n in by.most_common())
        print(f"{a.before:8}{a.after:8}{counts[0]:13,}{counts[1]:13,}  {a.what}: {causes}")
    stages = {p.value for p in Phase}
    drawn = {(a.before, a.after) for a in MAP if a.before != DEAL}
    print(
        f"{len(MAP)} arrows; {len(stages) ** 2 - len(drawn)} of {len(stages) ** 2} ways not taken"
    )
    faults = list(differences(seen, every=args.stored is None))
    print("\n".join(f"DIFFERENT: {fault}" for fault in faults) if faults else "PASS")
    return 1 if faults else 0


if __name__ == "__main__":
    raise SystemExit(main())
