"""Try ``languages/lua/numbers.lua`` on a page whose numbers were typed by hand (LG19;
docs/numbers.md).

    uv run python scripts/fill_numbers.py trial
    uv run python scripts/fill_numbers.py plants

The numbers of docs/miniature.md come from five results files and were typed in. ``trial`` writes
its tables and some of its sentences again with a name for every number, has Pandoc fill them in,
and lays the result beside the page. The page itself is left alone: it is read on GitHub, where no
Pandoc runs. Every number in the page's tables is either compared or named as not saved anywhere.

``plants`` builds the example in ``languages/lua`` with one thing wrong at a time. Each has to stop
the build and be named, or, where a saved number changes, change the text.
"""

import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Final

REPO: Final = Path(__file__).parents[1]
FILTER: Final = REPO / "languages/lua/numbers.lua"
PAGE: Final = REPO / "docs/miniature.md"
DASH: Final = "\u2013"

type Cell = tuple[str, ...]
"""Which number: the table, the row and the column."""


def build(text: Path, names: Path, to: str = "gfm") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["pandoc", str(text), "--lua-filter", str(FILTER), "-M", f"numbers={names}", "-t", to,
         "--wrap=none"],
        capture_output=True, text=True, check=False,
    )  # fmt: skip


# ---------------------------------------------------------------- the page as it is


def limits(text: str) -> list[int]:
    """The limits that "4-7" stands for: 4, 5, 6 and 7. The page has a longer dash."""
    first, _, last = text.partition(DASH)
    return list(range(int(first), int(last or first) + 1))


def rows(page: str, head: str) -> list[list[str]]:
    """The rows of the table that starts with ``head``, without bold marks."""
    lines = page[page.index(head) :].splitlines()[2:]
    out: list[list[str]] = []
    for line in lines:
        if not line.startswith("|"):
            break
        out.append([cell.strip().replace("**", "") for cell in line.strip("|").split("|")])
    return out


def typed(page: str) -> dict[Cell, str]:
    """Every number in the page's four tables of results, one for each limit it speaks of."""
    found: dict[Cell, str] = {}
    columns = ("histories", "states", "turns", "windows")
    for game, asks, *numbers in rows(page, "| Miniature | Asks made |"):
        found |= {("sizes", game, asks, c): n for c, n in zip(columns, numbers, strict=True)}
    for game, who, values in rows(page, "| Miniature | Who may call |"):
        for part in values.split("·"):
            which, _, value = part.partition(":")
            for limit in limits(which.strip()):
                found["value", game, who, str(limit)] = value.strip()
    for game, which, ban, muting in rows(page, "| Miniature | Limits asked about |"):
        for limit in limits(which):
            number = ban.removesuffix(" to the second team")
            found["ban", game, str(limit)] = number
            found["muting", game, str(limit)] = muting
    for which, *scores in rows(page, "| Miniature | First team |"):
        for team, score in zip(("first", "second", "blind"), scores, strict=True):
            found["score", which, team] = score
    return found


# ---------------------------------------------------------------- the same with names

EXACT: Final = "exact_teams.json"
VALUES: Final = {  # the page's name for a game: how exact_teams.json names it at a limit
    ("A", "no difference"): "A {}",
    ("B", "turn player"): "B {}",
    ("B", "anyone"): "B {}, anyone",
    ("D", "no difference"): "D {}",
    ("E", "turn player"): "E {}",
    ("E, next call decides", "turn player"): "E, next call decides {}",
    ("E, next call decides", "anyone"): "E, next call decides {}, anyone",
}
COSTS: Final = {  # the page's name for a row of costs: the row of misses.json
    "A": ("A", "false"),
    "B, turn player calls": ("B", "false"),
    "B, anyone calls": ("B", "true"),
    "D": ("D", "false"),
    "E, turn player calls": ("E", "false"),
    "E, next call decides, turn player": ("E, next call decides", "false"),
    "E, next call decides, anyone": ("E, next call decides", "true"),
}


def where(cell: Cell, value: str) -> str | None:
    """The line of the list for one number, or None if no file has it as a number. For a cost that
    is not 0 the page says whose it is, the second team's, and for a 0 both teams' are 0."""
    match cell:
        case ("sizes", game, asks, column):
            # the file's first entry is before any ask
            return f"mini-sizes.json | | {game}.{int(asks) + 1}.{column} | whole"
        case ("value", game, who, limit):
            return f"{EXACT} | game={VALUES[game, who].format(limit)} | low | fraction"
        case ("ban" | "muting" as what, game, limit):
            name, anyone = COSTS[game]
            if (name, limit) in (("D", "7"), ("E, next call decides", "4")):
                return None  # saved as the values of two games, and the cost is what they differ by
            field = "cost_banned" if what == "ban" else "cost_muted"
            row = f"game={name} and limit={limit} and anyone={anyone}"
            return f"misses.json | {row} | {field}.{{team}} | fraction 100"
        case ("score", which, _) if not which.startswith("D"):
            return None  # the least and the most of many games
        case ("score", which, "blind"):
            asks = re.search(r"\d+", which)
            assert asks
            row = f"game=D and limit={asks[0]} and anyone=false"
            return f"misses.json | {row} | leakage_blind.{{team}}.score | whole"
        case ("score", which, team):
            asks = re.search(r"\d+", which)
            assert asks
            row = f"game=D and limit={asks[0]} and anyone=false"
            how = "whole" if value == "0" else "2 decimals"
            entry = 1 if team == "first" else 2
            return f"misses.json | {row} | leakage.{entry}.score | {how}"
        case _:
            raise ValueError(cell)


SENTENCES: Final = {
    "D to six asks: {{d6}} histories, where the table above has {{d3}} after only three.": {
        "d6": "miniature.json | game=D and limit=6 | histories | whole",
        "d3": "mini-sizes.json | | D.4.histories | whole",
    },
    "In E with three asks the second team must make at least {{fewest}} a game": {
        "fewest": "misses.json | game=E and limit=3 | fewest_certain_misses.2 | 1 decimal",
    },
    "up to {{most}} a game for the second team in D with four asks": {
        "most": "misses.json | game=D and limit=4 | most_certain_misses.2 | 1 decimal",
    },
    "In D it loses {{blind4}}: half of the first team's {{value4}} at four asks.": {
        "blind4": "misses.json | game=D and limit=4 | cost_blind.1 | fraction 500",
        "value4": f"{EXACT} | game=D 4 | low | fraction",
    },
    "the first {{blind5}}, the second {{second5}}.": {
        "blind5": "misses.json | game=D and limit=5 | cost_blind.1 | fraction 500",
        "second5": "misses.json | game=D and limit=5 | cost_blind.2 | fraction 500",
    },
    "moving first in E is worth {{turn3}} when only the turn player may call, and {{any3}} when "
    "anyone may. With four it is worth {{turn4}} and {{any4}}.": {
        "turn3": f"{EXACT} | game=E, next call decides 3 | low | fraction",
        "any3": f"{EXACT} | game=E, next call decides 3, anyone | low | fraction",
        "turn4": f"{EXACT} | game=E, next call decides 4 | low | fraction",
        "any4": f"{EXACT} | game=E, next call decides 4, anyone | low | fraction",
    },
}


def plain(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("**", "").replace("\\", "").replace("\u2019", "'"))


def trial() -> None:
    page = PAGE.read_text("utf-8")
    on_page = typed(page)
    names = [f"folder: {REPO / 'docs'}"]
    lines = ["| Number | Value |", "|---|---|"]
    not_saved: list[Cell] = []
    compared: dict[str, Cell] = {}
    for n, (cell, value) in enumerate(on_page.items()):
        line = where(cell, value)
        if line is None:
            not_saved.append(cell)
            continue
        # a cost belongs to a team, and a 0 on the page speaks for both
        for team in ("2",) if value != "0" else ("1", "2") if "{team}" in line else ("",):
            name = f"n{n}_{team}"
            names.append(f"{name}: {line.replace('{team}', team)}")
            lines.append(f"| {name} | {{{{{name}}}}} |")
            compared[name] = cell
    for sentence, numbers in SENTENCES.items():
        names += [f"{name}: {line}" for name, line in numbers.items()]
        lines += ["", sentence]
    with tempfile.TemporaryDirectory() as made:
        text, listed = Path(made) / "text.md", Path(made) / "names.txt"
        text.write_text("\n".join(lines) + "\n", "utf-8")
        listed.write_text("\n".join(names) + "\n", "utf-8")
        done = build(text, listed)
        if done.returncode:
            raise SystemExit(done.stderr)
        for to in ("docx", "html", "latex"):
            other = subprocess.run(
                ["pandoc", str(text), "--lua-filter", str(FILTER), "-M", f"numbers={listed}",
                 "-o", str(text.with_suffix(f".{to}"))],
                capture_output=True, check=False,
            )  # fmt: skip
            if other.returncode:
                raise SystemExit(f"{to} was not built")
    filled = dict(re.findall(r"^\| (n\d+_\d?) +\| (\S+) +\|$", plain_lines(done.stdout), re.M))
    wrong = [f"{compared[name]}: the page has {on_page[compared[name]]}, the file {filled[name]}"
             for name in compared if filled[name] != on_page[compared[name]]]  # fmt: skip
    built, whole = plain(done.stdout), plain(page)
    for sentence in SENTENCES:
        shape = re.escape(plain(sentence))
        shape = re.sub(r"\\{\\{\w+\\}\\}", r"(\\S+?)", shape)
        ours, theirs = re.search(shape, built), re.search(shape, whole)
        assert ours
        if not theirs or ours.groups() != theirs.groups():
            wrong.append(f"{sentence}: the page has {theirs and theirs.groups()}, "
                         f"the files {ours.groups()}")  # fmt: skip
    numbers = sum(map(len, SENTENCES.values()))
    print(f"{len(set(compared.values()))} numbers of the page's tables and {numbers} in its text "
          f"were filled in from {len(names) - 1} places")  # fmt: skip
    print(f"{len(not_saved)} are not saved as numbers: {', '.join(' '.join(c) for c in not_saved)}")
    print("\n".join(["THE PAGE AND THE FILES DIFFER:", *wrong] if wrong else ["no difference"]))
    if wrong:
        raise SystemExit(1)


PLANTS: Final[dict[str, tuple[str, str, str, str]]] = {
    # what is wrong: the file it is in, what is there, what is put instead, what has to be said
    "a results file missing": (
        "example-numbers.txt", "misses.json ", "missed.json ", "there is no file missed.json"),
    "a field renamed in the file": (
        "misses.json", '"cost_banned"', '"cost_ban"', "ban_e3: misses.json has no cost_banned.2"),
    "a name that is not in the list": (
        "example.md", "{{ban_e3}}", "{{ban_e4}}", "{{ban_e4}} is in the text and not in the list"),
    "a name with a wrong mark in it": (
        "example.md", "{{ban_e3}}", "{{ban-e3}}", "double braces that are not a name"),
    "a line that fits two rows": (
        "example-numbers.txt", " and limit=3 and anyone=false", "", "3 rows of misses.json fit"),
    "a line that fits no row": (
        "example-numbers.txt", "limit=3 and", "limit=9 and", "0 rows of misses.json fit"),
    "more decimals than the file has": (
        "example-numbers.txt", "| fraction 100", "| 8 decimals", "8 decimals are asked for"),
    "too few digits to tell a fraction by": (
        "example-numbers.txt", "| fraction 100", "| fraction 5000", "too few digits"),
    "a whole number asked for where there is none": (
        "example-numbers.txt", "| fraction 100", "| whole", "it is not a whole number"),
    "a results file cut short": (
        "mini-sizes.json", "]", "", "mini-sizes.json is not JSON"),
    "a name in the list that the text never uses": (
        "example.md", "{{a_2}}", "168", "never used: a_2"),
    "a number typed over a name": (
        "example.md", "{{a_2}}", "168", "typed by hand: 4"),
}  # fmt: skip


def example(folder: Path) -> tuple[Path, Path]:
    """A copy of the example and the results it reads, in one folder."""
    for name in ("example.md", "example-numbers.txt"):
        shutil.copy(FILTER.parent / name, folder)
    for name in ("misses.json", "exact_teams.json", "mini-sizes.json"):
        shutil.copy(REPO / "docs" / name, folder)
    names = folder / "example-numbers.txt"
    names.write_text(names.read_text("utf-8").replace("folder: ../../docs", "folder: ."), "utf-8")
    return folder / "example.md", names


def plants() -> None:
    missed: list[str] = []
    print("| Mistake | What happens |\n|---|---|")

    def say(mistake: str, noticed: bool, what: str) -> None:
        print(f"| {mistake} | {what if noticed else 'NOT NOTICED: ' + what} |")
        if not noticed:
            missed.append(mistake)

    with tempfile.TemporaryDirectory() as made:
        text, names = example(Path(made))
        right = build(text, names)
        if right.returncode:
            raise SystemExit(right.stderr)
        for mistake, (name, was, now, says) in PLANTS.items():
            example(Path(made))
            file = Path(made) / name
            before = file.read_text("utf-8")
            if was not in before:
                raise SystemExit(f"{name} has changed: {was!r} is not there")
            file.write_text(before.replace(was, now), "utf-8")
            done = build(text, names)
            only_said = says.startswith(("never used", "typed by hand"))
            noticed = says in done.stderr and (done.returncode == 0) == only_said
            say(mistake, noticed, ("it says: " if only_said else "it stops: ") + says)
        example(Path(made))
        saved = Path(made) / "misses.json"
        saved.write_text(saved.read_text("utf-8").replace("0.016667", "0.014286"), "utf-8")
        followed = build(text, names).stdout == right.stdout.replace("1/60", "1/70")
        say("a number changed in the results file", followed, "the text says 1/70, not 1/60")
    if missed:
        raise SystemExit(f"not noticed: {missed}")


def plain_lines(text: str) -> str:
    return text.replace("\\", "").replace("\u00a0", " ")


def main() -> None:
    parser = argparse.ArgumentParser(description="Numbers filled in by Pandoc (LG19).")
    parser.add_argument("step", choices=("trial", "plants"))
    args = parser.parse_args()
    {"trial": trial, "plants": plants}[args.step]()


if __name__ == "__main__":
    main()
