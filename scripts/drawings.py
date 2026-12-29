"""Two drawings in TikZ, written from the project's own positions (LG20).

    uv run python scripts/drawings.py ring
    uv run python scripts/drawings.py message
    uv run python scripts/drawings.py plants

``ring`` plays the twelve-ask game of docs/common.md §4 in the real engine, asks
``fish_research.common`` for the deals the table cannot tell apart and for the ring, and draws both
deals round it. It refuses to draw if the ring is not what the theorem says.

``message`` plays GT2's miniature D with four asks (docs/miniature.md §6) from every one of its 720
deals in ``fish_research.mini``, for two teams. One has a rule agreed beforehand that shows the
asker's own card, and the other does not look at its hand. It draws the chances it finds, and
refuses to if they do not come to the values the solver proved.

``plants`` changes one thing at a time in what is to be drawn. Each has to be refused.

The TikZ goes to ``languages/tikz`` and the picture to ``docs/figures``, as an SVG for the pages and
a PDF for the paper. It needs LaTeX with TikZ, and Poppler's ``pdftocairo``.
"""

import argparse
import json
import math
import shutil
import subprocess
import tempfile
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path
from typing import Any, Final

from fish_research.common import groups, in_doubt, ring
from fish_research.mini import D, Mini, Place, Stage, ask, call, deals, hand, start, winner
from fish_rules.cards import Card, Hand, Seat, card_name, set_of, team_of
from fish_rules.codec import action_from_data
from fish_rules.deduce.solve import deduce
from fish_rules.engine import apply
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.state import new_game
from fish_rules.view import project

REPO: Final = Path(__file__).parents[1]
TIKZ: Final = REPO / "languages/tikz"
FIGURES: Final = REPO / "docs/figures"
GAMES: Final = REPO / "packages/fish-research/tests/vectors/common.json"
SUITS: Final = {"S": "\\spadesuit", "C": "\\clubsuit", "H": "\\heartsuit", "D": "\\diamondsuit"}


def shown(card: Card) -> str:
    name = card_name(card)
    return f"{name[:-1]}$\\,{SUITS[name[-1]]}$"


def shorter(card: Card) -> str:
    """A name for the card that TikZ takes for a place."""
    return f"card{card}"


# ---------------------------------------------------------------- the ring


@dataclass(frozen=True, slots=True)
class Ring:
    """Seats in order round the ring, the card between each and the next, and the two deals: who
    holds each of the cards, first in the deal that was played."""

    order: tuple[Seat, ...]
    between: tuple[Card, ...]
    deals: tuple[dict[Card, Seat], dict[Card, Seat]]

    def check(self) -> None:
        """What the picture says has to be so."""
        if sorted(self.order) != list(range(6)):
            raise ValueError(f"not a ring round all six seats: {self.order}")
        if len(set(self.between)) != len(self.order):
            raise ValueError(f"not one card for each pair of neighbours: {self.between}")
        for at, card in enumerate(self.between):
            pair = {self.order[at], self.order[(at + 1) % 6]}
            if {deal[card] for deal in self.deals} != pair:
                raise ValueError(f"{card_name(card)} is not with each of {sorted(pair)} once")
        for deal in self.deals:
            if sorted(deal.values()) != list(range(6)):
                raise ValueError("a deal does not give every seat one card")


def played_ring() -> Ring:
    game = json.loads(GAMES.read_text("utf-8"))["games"]["ring"]
    hands: list[Hand] = [tuple(hand) for hand in game["hands"]]
    state = replace(new_game(1), hands=tuple(hands))
    events: list[Event] = []
    for data in game["actions"]:
        state, records = apply(state, action_from_data(data))
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
    found = deduce(project(state, 0, events[-1]), events, use_hand=False)
    open_cards = tuple(c for c in in_doubt(found.anchor) if state.scored_by[set_of(c)] is None)
    order = ring(found.anchor)
    split = groups(found.constraints, found.anchor, 10_000)
    if order is None or split is None or [len(part) for part in split.parts] != [1, 1]:
        raise ValueError("the saved game no longer ends in a ring with two deals")
    pairs = {frozenset(found.possible(card)): card for card in open_cards}
    between = tuple(pairs[frozenset((order[n], order[(n + 1) % 6]))] for n in range(6))
    true = {card: _holder(state.hands, card) for card in between}
    other = {
        card: next(seat for seat in found.possible(card) if seat != true[card]) for card in between
    }
    listed = {tuple(dict(zip(split.cards, part[0], strict=True))[c] for c in between)
              for part in split.parts}  # fmt: skip
    if listed != {tuple(deal[card] for card in between) for deal in (true, other)}:
        raise ValueError("the two deals are not the ones that fish_research.common lists")
    return Ring(order, between, (true, other))


def _holder(hands: Sequence[Hand], card: Card) -> Seat:
    return next(seat for seat, hand in enumerate(hands) if card in hand)  # pyright: ignore[reportReturnType]


def ring_tikz(drawn: Ring) -> str:
    drawn.check()
    radius, apart = 2.9, 8.0
    lines = ["\\begin{tikzpicture}"]
    titles = ("The deal that was played", "The other deal that fits")
    for panel, (deal, title) in enumerate(zip(drawn.deals, titles, strict=True)):
        name = "ab"[panel]
        lines.append(f"  % {title}")
        for at, seat in enumerate(drawn.order):
            angle = math.radians(90 - 60 * at)
            x, y = panel * apart + radius * math.cos(angle), radius * math.sin(angle)
            team = "one team" if team_of(seat) == 0 else "other team"
            lines.append(f"  \\node[{team}] ({name}{seat}) at ({x:.3f}, {y:.3f}) {{{seat}}};")
        for at, card in enumerate(drawn.between):
            here, there = drawn.order[at], drawn.order[(at + 1) % 6]
            near = 0.37 if deal[card] == here else 0.63
            holds, might = (here, there) if deal[card] == here else (there, here)
            spot = f"{name}{shorter(card)}"
            lines += [
                f"  \\node[card] ({spot}) at ($({name}{here})!{near}!({name}{there})$) "
                f"{{{shown(card)}}};",
                f"  \\draw[holds] ({name}{holds}) -- ({spot});",
                f"  \\draw[might hold] ({name}{might}) -- ({spot});",
            ]
        lines.append(f"  \\node[title] at ({panel * apart:.3f}, {-radius - 1.05:.3f}) {{{title}}};")
    # the way the cards went from the first deal to the second, seen from the middle of the ring
    first, second = (deal[drawn.between[0]] for deal in drawn.deals)
    clockwise = (first, second) == drawn.order[:2]
    from_, to = (150, -110) if clockwise else (30, 290)
    lines += [
        f"  \\draw[went] ({apart:.3f}, 0) ++({from_}:0.95) arc[start angle={from_}, "
        f"end angle={to}, radius=0.95];",
        f"  \\node[note] at ({apart:.3f}, 0) {{each card\\\\one step}};",
    ]
    return "\n".join([*lines, "\\end{tikzpicture}"]) + "\n"


# ---------------------------------------------------------------- the message


def next_three(own: int) -> list[int]:
    """The rule agreed beforehand: ask for the three cards after your own, going round."""
    return [(own + n) % 6 for n in (1, 2, 3)]


def not_looking(own: int) -> list[int]:
    """The first three cards that the rules allow, whatever the hand: a card of one's own cannot be
    asked for, and is passed over."""
    return [card for card in range(6) if card != own][:3]


@dataclass(frozen=True, slots=True)
class Message:
    """What comes of one way to ask. Every number is worked out from all 720 deals."""

    hits: tuple[Fraction, ...]
    """The chance of each hit, if the ones before it hit."""
    knows: dict[bool, Fraction]
    """How often whoever calls knows every card: the asker (True), and a teammate (False)."""
    right: dict[bool, Fraction]
    """How often the best call they can make is right."""
    worth: Fraction
    """The chance of winning less the chance of losing."""


def message(way: Callable[[int], list[int]]) -> Message:
    game = Mini(D, 4, before=(4, 4))
    # each deal with its asks and the table as it is now. Different deals can come to one table
    alive = [(way(hand(place, 0)[0]), start(game, place, 0)) for place in deals(D)]
    every, hits = len(alive), list[Fraction]()
    for n in range(3):
        after = [(asked, *ask(game, table, 3 + n, asked[n])) for asked, table in alive]
        # a miss: the other team has three asks left at most, and needs three hits and one to spare
        still = [(asked, table) for asked, table, hit in after if hit]
        hits.append(Fraction(len(still), len(alive)))
        alive = still
    if {table.stage for _, table in alive} != {Stage.RUNOUT}:
        raise ValueError("three hits did not end the asking")
    knows, right = dict[bool, Fraction](), dict[bool, Fraction]()
    worth = Fraction(0)
    for caller in range(3):
        looks: dict[object, Counter[Place]] = defaultdict(Counter)
        for asked, table in alive:
            looks[tuple(asked), hand(table.place, caller)][table.place] += 1
        won = 0
        for asked, table in alive:
            best = looks[tuple(asked), hand(table.place, caller)].most_common(1)[0][0]
            named = [seat for seat in best if seat is not None]
            won += winner(game, call(game, table, caller, 0, named)) == 0
        sure = sum(sum(c.values()) for c in looks.values() if len(c) == 1)
        knows[caller == 0] = Fraction(sure, len(alive))
        right[caller == 0] = Fraction(won, len(alive))
        worth += Fraction(2 * won - len(alive), every) / 3
    return Message(tuple(hits), knows, right, worth)


def saved(name: str) -> Fraction:
    rows = json.loads((REPO / "docs/exact_teams.json").read_text("utf-8"))
    return Fraction(next(row["low"] for row in rows if row["game"] == name))


def chance(value: Fraction) -> str:
    return f"$\\tfrac{{{value.numerator}}}{{{value.denominator}}}$"


def message_tikz(told: Message, silent: Message, values: tuple[Fraction, Fraction]) -> str:
    third = Fraction(1, 3)
    for drawn, value in ((told, values[0]), (silent, values[1])):
        by_branches = math.prod(drawn.hits, start=Fraction(1)) * (1 - third) * drawn.knows[False]
        if not drawn.worth == by_branches == value:
            raise ValueError(f"the branches come to {by_branches}, the play to {drawn.worth}, "
                             f"and the solver has {value}")  # fmt: skip
        if drawn.knows[True] or drawn.right[True] != Fraction(1, 2):
            raise ValueError("the asker should have to guess between two hands")
    if told.hits != silent.hits or told.knows[False] != 1:
        raise ValueError("with the rule a teammate should always know")
    half = silent.knows[False]
    all_three = math.prod(told.hits, start=Fraction(1))
    chain = " $\\times$ ".join(map(chance, told.hits))
    left, right = -4.2, 4.2
    lines = ["\\begin{tikzpicture}"]
    teams = (
        ("told", left, "A team with a rule", "ask for the three cards after your own"),
        ("silent", right, "A team that asks blind", "ask down a list, skipping your own card"),
    )
    for name, x, title, rule in teams:
        lines += [
            f"  \\node[box, thick] ({name}) at ({x}, 0) {{\\textbf{{{title}}}\\\\{rule}}};",
            f"  \\node[box] ({name}all) at ({x}, -2.7) {{it holds the whole set}};",
            f"  \\draw[branch] ({name}) -- node[odds] "
            f"{{three hits: {chain} = {chance(all_three)}}} ({name}all);",
            f"  \\node[box] ({name}asker) at ({x - 1.9}, -5.2) {{the asker\\\\has to call}};",
            f"  \\node[box] ({name}mate) at ({x + 1.9}, -5.2) {{a teammate\\\\has to call}};",
            f"  \\draw[branch] ({name}all) -- node[odds] {{{chance(third)}}} ({name}asker);",
            f"  \\draw[branch] ({name}all) -- node[odds] {{{chance(1 - third)}}} ({name}mate);",
            f"  \\node[end] ({name}zero) at ({x - 1.9}, -7.9) {{a guess:\\\\worth 0}};",
            f"  \\draw[branch] ({name}asker) -- ({name}zero);",
        ]
    lines += [
        f"  \\node[end] (knows) at ({left + 1.9}, -7.9) {{knows every\\\\card: worth 1}};",
        "  \\draw[branch] (toldmate) -- (knows);",
        f"  \\node[end] (skip) at ({right + 0.85}, -7.9) {{saw a skip:\\\\worth 1}};",
        f"  \\node[end] (not) at ({right + 3.0}, -7.9) {{a guess:\\\\worth 0}};",
        f"  \\draw[branch] (silentmate) -- node[odds] {{{chance(half)}}} (skip);",
        f"  \\draw[branch] (silentmate) -- node[odds] {{{chance(1 - half)}}} (not);",
        f"  \\node[title] at ({left}, -9.5) {{{chance(all_three)} $\\times$ {chance(1 - third)} "
        f"= {chance(told.worth)}}};",
        f"  \\node[title] at ({right}, -9.5) {{{chance(all_three)} $\\times$ {chance(1 - third)} "
        f"$\\times$ {chance(half)} = {chance(silent.worth)}}};",
        "\\end{tikzpicture}",
    ]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- making the pictures


def make(name: str, tikz: str) -> None:
    """Writes the TikZ, and from it the PDF and the SVG."""
    head = f"% Written by scripts/drawings.py {name}. Do not edit.\n"
    (TIKZ / f"{name}.tikz").write_text(head + tikz, "utf-8")
    page = ("\\pdfinfoomitdate=1\\pdftrailerid{}\\pdfsuppressptexinfo=-1\n"
            "\\documentclass[border=4pt]{standalone}\n\\usepackage{fish}\n\\begin{document}\n"
            f"\\input{{{name}.tikz}}\n\\end{{document}}\n")  # fmt: skip
    FIGURES.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as made:
        folder = Path(made)
        for file in ("fish.sty", f"{name}.tikz"):
            shutil.copy(TIKZ / file, folder)
        (folder / f"{name}.tex").write_text(page, "utf-8")
        done = subprocess.run(["pdflatex", "-interaction=nonstopmode", f"{name}.tex"],
                              cwd=folder, capture_output=True, text=True, check=False)  # fmt: skip
        if done.returncode:
            raise SystemExit(done.stdout[-3000:])
        shutil.copy(folder / f"{name}.pdf", FIGURES)
        subprocess.run(["pdftocairo", "-svg", f"{name}.pdf", str(FIGURES / f"{name}.svg")],
                       cwd=folder, check=True)  # fmt: skip
    # a page may be dark, and the drawing is black on white
    picture = FIGURES / f"{name}.svg"
    text = picture.read_text("utf-8")
    end = text.index(">", text.index("<svg")) + 1
    white = '\n<rect width="100%" height="100%" fill="white"/>'
    picture.write_text(text[:end] + white + text[end:], "utf-8")
    print(f"docs/figures/{name}.svg and .pdf")


def plants() -> None:
    drawn = played_ring()
    one, two, *rest = drawn.between
    first, second = drawn.deals
    told, silent = message(next_three), message(not_looking)
    values = (saved("D 4"), saved("D 4, blind 0"))
    fifth, quarter = Fraction(1, 5), Fraction(1, 4)

    def ringed(**change: Any) -> Callable[[], str]:
        return lambda: ring_tikz(replace(drawn, **change))

    def tree(a: Message, b: Message) -> Callable[[], str]:
        return lambda: message_tikz(a, b, values)

    mistakes = {
        "a card between the wrong seats": ringed(between=(two, one, *rest)),
        "a ring that leaves out a seat": ringed(order=(*drawn.order[:5], drawn.order[0])),
        "a card that does not move": ringed(deals=(first, second | {one: first[one]})),
        "a branch with a wrong chance": tree(replace(told, hits=(fifth, quarter, quarter)), silent),
        "a branch missing": tree(told, replace(silent, knows=told.knows)),
        "the two teams the wrong way round": tree(silent, told),
    }
    drawn_anyway: list[str] = []
    print("| Mistake | |\n|---|---|")
    for mistake, draw in mistakes.items():
        try:
            draw()
        except ValueError as refused:
            print(f"| {mistake} | refused: {refused} |")
        else:
            print(f"| {mistake} | DRAWN |")
            drawn_anyway.append(mistake)
    if drawn_anyway:
        raise SystemExit(f"drawn with a mistake: {drawn_anyway}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Drawings from the project's data (LG20).")
    parser.add_argument("what", choices=("ring", "message", "plants"))
    args = parser.parse_args()
    if args.what == "plants":
        plants()
    elif args.what == "ring":
        make("ring", ring_tikz(played_ring()))
    else:
        values = (saved("D 4"), saved("D 4, blind 0"))
        make("message", message_tikz(message(next_three), message(not_looking), values))


if __name__ == "__main__":
    main()
