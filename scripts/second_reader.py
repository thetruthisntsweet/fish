"""The engine beside the rules as a second reader wrote them (LG11; docs/second-reader.md).

    ghc -O2 -outputdir /tmp/hs -ilanguages/haskell languages/haskell/Main.hs -o /tmp/reader
    uv run python scripts/second_reader.py --reader /tmp/reader golden
    uv run python scripts/second_reader.py --reader /tmp/reader random --games 1000 --workers 2
    uv run python scripts/second_reader.py --reader /tmp/reader stored --file /tmp/crowd.jsonl

The reader (languages/haskell) knows only docs/rules.md and docs/determinism.md. It is given a game
as its seed and its actions. After every action, both must agree on:

- the whole position: who holds each card, whose turn it is, the score, who scored each set, the
  stage and what goes with it, the numbers of windows, events and asks, and the result;
- everything that every seat may do, and which clock is running;
- that some actions, drawn at random from those the engine does not allow, are refused.

What a seat may do is asked of the code that decides it: ``legal_actions`` in the environment, and
``Table`` on the website, where a call starts with a press and nobody passes.

The engine records a window's opening and closing as actions; to the reader they are part of what
comes before, in the environment, and the opening is part of the press on the website. So the two
are compared where both have a position. ``KNOWN`` names every other difference that is only in how
the two write things down. Anything else is a fault, and is printed.

``stored`` reads games as lines of ``{"seed": "…", "actions": […]}``, as website games.
"""

import argparse
import json
import multiprocessing as mp
import subprocess
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Final, Literal, assert_never, cast

from fish_agents.memory import NONE
from fish_rules.cards import (
    NUM_CARDS,
    NUM_SETS,
    SEATS,
    TEAMS,
    Seat,
    opponent_team,
    set_cards,
    team_of,
    team_seats,
)
from fish_rules.codec import action_from_data
from fish_rules.engine import acting_seats, apply, legal_actions
from fish_rules.events import (
    Action,
    Ask,
    AskEvent,
    Assign,
    AssignTimeout,
    Call,
    CallEvent,
    ChoiceEvent,
    ChoiceTimeout,
    Choose,
    CloseWindow,
    Declare,
    OpenWindow,
    Pass,
    Vote,
)
from fish_rules.playout import random_game
from fish_rules.rng import SplitMix64
from fish_rules.state import MAX_ASKS, Phase, State, new_game
from fish_server.table import Controller, Table

type Way = Literal["environment", "website"]
type Style = Literal["press", "drain", "long", "brink"]
type Game = tuple[str, Way, int, tuple[Action, ...]]
"""What to call it, how it is played, its seed and its actions."""

GOLDEN: Final = Path(__file__).parents[1] / "packages/fish-rules/tests/golden"
TRIED: Final = 3
"""Actions tried after every action that the engine does not allow."""

NOBODY: Final = Controller("b0-v1", NONE)
"""A table needs a bot to give seats to. Here it never plays."""

LATE: Final = MAX_ASKS - 80
"""The asks after which ``brink`` starts to take cards."""
AGAIN: Final = 200
"""How often it tries the last stretch before it gives up."""

KNOWN: Final = {
    "turn, stage choose": "after a call the engine has no current player until the choice",
    "turn, stage vote": "after a call the engine has no current player until the choice",
}
"""Differences in how a position is written, with the reason. No play depends on them."""


# ---------------------------------------------------------------- the engine, in the reader's words


def write(action: Action) -> str | None:
    """``action`` as the reader reads it (languages/haskell/FORMAT.md); None for an opening."""
    match action:
        case Ask(seat, target, card):
            return f"ask {seat} {target} {card}"
        case Declare(seat, set_id):
            return f"declare {seat} {set_id}"
        case Pass(seat):
            return f"pass {seat}"
        case Call(seat, set_id):
            return f"call {seat} {set_id}"
        case Assign(seat, holders):
            return f"assign {seat} {' '.join(map(str, holders))}"
        case Choose(seat, chosen):
            return f"choose {seat} {chosen}"
        case Vote(seat, chosen):
            return f"vote {seat} {chosen}"
        case CloseWindow():
            return "close"
        case AssignTimeout() | ChoiceTimeout():
            return "timeout"
        case OpenWindow():
            return None
        case _:
            assert_never(action)


def stage(state: State) -> str:
    """The reader's ``stage`` line."""

    def one(value: object) -> str:
        return "-" if value is None else str(value)

    match state.phase:
        case Phase.TURN:
            return "turn"
        case Phase.WINDOW:
            window = state.window
            assert window is not None
            pairs = zip(window.declared, window.responded, strict=True)
            return " ".join(["window", *("pass" if r and d is None else one(d) for d, r in pairs)])
        case Phase.ASSIGN:
            call = state.call
            assert call is not None
            return f"assign {call.caller} {call.set_id} {call.source.value}"
        case Phase.CHOOSE | Phase.VOTE:
            choice = state.choice
            assert choice is not None
            among = ",".join(map(str, choice.candidates))
            if state.phase is Phase.CHOOSE:
                return f"choose {choice.chooser} {among} {choice.call_event}"
            return " ".join(
                [f"vote {choice.team} {among} {choice.call_event}", *map(one, choice.votes)]
            )
        case Phase.RUNOUT:
            return f"runout {state.current}"
        case Phase.OVER:
            return "over"


def position(way: Way, state: State) -> list[str]:
    """The seventeen lines the reader should print."""
    result = "-"
    if state.outcome is not None:
        winner = state.winner()
        result = f"finished {winner}" if state.outcome.value == "finished" else state.outcome.value
    return [
        f"way {way}",
        f"seed {state.seed}",
        *(" ".join(["hand", str(s), *map(str, state.hands[s])]) for s in SEATS),
        f"score {state.score(TEAMS[0])} {state.score(TEAMS[1])}",
        *(
            " ".join(["sets", str(t), *(str(k) for k, by in enumerate(state.scored_by) if by == t)])
            for t in TEAMS
        ),
        f"turn {'-' if state.current is None else state.current}",
        f"stage {stage(state)}",
        f"windows {state.windows_opened}",
        f"events {state.events}",
        f"asks {state.asks}",
        f"result {result}",
    ]


CLOCKS: Final[dict[Phase, str]] = {
    Phase.WINDOW: "close",
    Phase.ASSIGN: "timeout",
    Phase.CHOOSE: "timeout",
    Phase.VOTE: "timeout",
}
"""The website's timers that move the game (``fish_server.table``)."""


def allowed(table: Table | None, state: State) -> set[str]:
    """Everything that can happen now, in the reader's words. ``table`` for the website."""
    out: set[str] = set()
    for seat in SEATS:
        if table is None:
            out.update(cast(str, write(a)) for a in legal_actions(state, seat))
        else:
            out.update(cast(str, write(a)) for a in table.actions(seat))
            out.update(f"declare {seat} {k}" for k in table.pressable(seat))
    if table is not None and state.phase in CLOCKS:
        out.add(CLOCKS[state.phase])
    return out


def anything(rng: SplitMix64) -> str:
    """Any line at all that names real seats, sets and cards."""
    seat, other = rng.below(6), rng.below(6)
    k = rng.below(NUM_SETS)
    mates = [3 * (seat // 3) + rng.below(3) for _ in range(6)]
    if rng.below(4) == 0:
        mates[rng.below(6)] = other
    return rng.choice(
        [
            f"ask {seat} {other} {rng.below(NUM_CARDS)}",
            f"ask {seat} {other} {rng.below(NUM_CARDS)}",
            f"declare {seat} {k}",
            f"pass {seat}",
            f"call {seat} {k}",
            f"assign {seat} {' '.join(map(str, mates))}",
            f"choose {seat} {other}",
            f"vote {seat} {other}",
            "close",
            "timeout",
        ]
    )


# ---------------------------------------------------------------- one game


@dataclass(slots=True)
class Tally:
    """What was compared, and every difference by kind with the first place it was seen."""

    games: Counter[str] = field(default_factory=Counter[str])
    seen: Counter[str] = field(default_factory=Counter[str])
    differ: Counter[str] = field(default_factory=Counter[str])
    first: dict[str, str] = field(default_factory=dict[str, str])

    def add(self, other: Tally) -> None:
        self.games += other.games
        self.seen += other.seen
        self.differ += other.differ
        self.first = other.first | self.first

    def note(self, kind: str, where: str) -> None:
        self.differ[kind] += 1
        self.first.setdefault(kind, where)


@dataclass(slots=True)
class Moment:
    """What the engine says after one action: the line sent, the position, and what is allowed."""

    sent: str
    position: list[str]
    allowed: set[str]
    refused: list[str]


def moments(way: Way, seed: int, actions: Sequence[Action], rng: SplitMix64) -> Iterator[Moment]:
    """The engine's side of a game, at every point where the reader has a position too."""
    state = new_game(seed)
    table = None if way == "environment" else Table(seed, people=SEATS, replacement=NOBODY)
    sent = f"{way} {seed}"
    for i in range(len(actions) + 1):
        if i:
            state, _ = apply(state, actions[i - 1])
            line = write(actions[i - 1])
            if line is not None and not (way == "environment" and line == "close"):
                sent = line
        after = actions[i] if i < len(actions) else None
        if way == "environment" and isinstance(after, OpenWindow | CloseWindow):
            continue  # to the reader this is still the same moment
        if way == "website" and i and isinstance(actions[i - 1], OpenWindow):
            continue  # the press is not over until it is a declaration
        if table is not None:
            table.state = state
        may = allowed(table, state)
        tries = [t for t in (anything(rng) for _ in range(TRIED)) if t not in may]
        yield Moment(sent, position(way, state), may, tries)


def answers(text: str) -> Iterator[list[str]]:
    """The reader's replies, each up to its line ``end``."""
    reply: list[str] = []
    for line in text.splitlines():
        if line == "end":
            yield reply
            reply = []
        else:
            reply.append(line)


def compare(reader: str, game: Game) -> Tally:
    """Play one game in both, and report where they differ."""
    name, way, seed, actions = game
    tally = Tally()
    mine = list(moments(way, seed, actions, SplitMix64(seed ^ len(actions))))
    lines = [line for m in mine for line in (m.sent, "moves", *m.refused)]
    ran = subprocess.run(
        [reader], input="\n".join(lines) + "\n", capture_output=True, text=True, check=False
    )
    replies = answers(ran.stdout)
    tally.games[way] += 1
    tally.seen["actions"] += len(actions)
    for n, m in enumerate(mine):
        where = f"{name}, {way} {seed}, after {n} ({m.sent})"
        told = next(replies, [])
        if len(told) != len(m.position):
            tally.note(f"refused, {m.sent.split()[0]}", f"{where}: {told[:1]} {ran.stderr[:200]}")
            break  # it has no position to go on from
        now = m.position[12].split()[1]
        tally.seen[f"stage {now}"] += 1
        for ours, theirs in zip(m.position, told, strict=True):
            if ours != theirs:
                tally.note(f"{ours.split()[0]}, stage {now}", f"{where}: {ours} | {theirs}")
        may = set(next(replies, []))
        tally.seen["allowed"] += len(m.allowed)
        for line in may ^ m.allowed:
            who = "the reader" if line in may else "the engine"
            tally.note(f"only {who} allows {line.split()[0]}, stage {now}", f"{where}: {line}")
        tally.seen["refused"] += len(m.refused)
        accepted = False
        for line in m.refused:
            if not " ".join(next(replies, [])).startswith("refused "):
                tally.note(f"the reader accepts {line.split()[0]}, stage {now}", f"{where}: {line}")
                accepted = True
        if accepted:
            break
    ends = mine[-1].position
    tally.seen[f"ending {ends[16].split()[1]}"] += 1
    if any(m.position[12].startswith("stage runout") for m in mine):
        tally.seen["games with run-out"] += 1
    if ends[16] == "result unfinished" and any(
        not any(ends[2 + s].split()[2:] for s in team_seats(t)) for t in TEAMS
    ):
        tally.seen["games whose last ask also emptied a team"] += 1
    return tally


# ---------------------------------------------------------------- games


def golden() -> Iterator[Game]:
    for path in sorted(GOLDEN.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        yield (
            path.stem,
            "environment",
            int(data["seed"]),
            tuple(map(action_from_data, data["actions"])),
        )


def stored(path: Path) -> Iterator[Game]:
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        data = json.loads(line)
        yield (
            f"stored {n}",
            "website",
            int(data["seed"]),
            tuple(map(action_from_data, data["actions"])),
        )


def emptied(state: State) -> bool:
    """Whether the last ask both reached the limit and took a team's last card."""
    return state.asks == MAX_ASKS and not all(state.team_has_cards(t) for t in TEAMS)


def _hits(state: State, asks: Sequence[Ask], hit: bool) -> list[Ask]:
    return [a for a in asks if (state.holder(a.card) == a.target) == hit]


def steered(way: Way, seed: int, style: Style) -> tuple[Action, ...]:
    """A game led to where chance seldom goes, by someone who sees every hand.

    ``press``: website only, by chance, with presses by anyone on any turn. (The games of
    ``random_website_game`` will not do: they also call on a turn without pressing, which the engine
    allows and the site does not.)
    ``drain``: team 0 takes every card it can, so that asking ends and run-out begins. ``long``:
    nobody calls while they can ask, up to the last ask.
    ``brink``: asks that fail, up to ``LATE``. Then team 0 calls and loses the sets team 1 holds
    whole, which no ask could take, and takes what it can, tried again until the last ask also
    empties team 1.
    """
    rng = SplitMix64(seed)
    state = new_game(seed)
    actions: list[Action] = []
    due = way == "environment"

    def act(action: Action) -> None:
        nonlocal state, due
        state, records = apply(state, action)
        actions.append(action)
        if any(isinstance(r, AskEvent | CallEvent | ChoiceEvent) for r in records):
            due = way == "environment"

    def ask(asks: Sequence[Ask]) -> Ask:
        mine = team_of(asks[0].seat) == TEAMS[0]
        if style == "press" and rng.below(2):
            return rng.choice(_hits(state, asks, hit=True) or asks)
        if style in ("press", "long", "drain") and not (mine and style == "drain"):
            return rng.choice(asks)
        if not mine or (style == "brink" and state.asks <= LATE):
            late_hit = state.asks > LATE and rng.below(8) == 0
            return rng.choice(_hits(state, asks, hit=late_hit) or asks)
        left = sum(len(state.hands[s]) for s in team_seats(opponent_team(TEAMS[0])))
        take = style == "drain" or left > spare or MAX_ASKS - state.asks <= left
        return rng.choice(_hits(state, asks, take) or asks)

    def press(seats: Sequence[Seat]) -> Declare:
        whole = [
            Declare(s, k)
            for s in seats
            for k in state.sets_in_play()
            if all(state.holder(c) in team_seats(team_of(s)) for c in set_cards(k))
        ]
        if whole and rng.below(2):
            return rng.choice(whole)
        return Declare(rng.choice(seats), rng.choice(state.sets_in_play()))

    late: tuple[State, int, bool] | None = None
    spare, tries = 1, 0
    while True:
        if style == "brink" and late is None and state.asks == LATE and state.phase is Phase.TURN:
            late = state, len(actions), due
        if state.phase is Phase.OVER:
            if late is None or emptied(state) or tries == AGAIN:
                break
            state, due, tries, spare = late[0], late[2], tries + 1, 1 + rng.below(8)
            del actions[late[1] :]
        seats = acting_seats(state)
        match state.phase:
            case Phase.TURN if due:
                due = False
                act(OpenWindow())
            case Phase.TURN if style == "press" and rng.below(4) == 0:
                act(OpenWindow())
                act(press(SEATS))
            case Phase.TURN:
                options = legal_actions(state, seats[0])
                asks = [a for a in options if isinstance(a, Ask)]
                lost = [
                    k
                    for k in state.sets_in_play()
                    if all(state.holder(c) in team_seats(TEAMS[1]) for c in set_cards(k))
                ]
                if (
                    style == "brink"
                    and lost
                    and state.asks > LATE
                    and team_of(seats[0]) == TEAMS[0]
                ):
                    if way == "environment":
                        act(Call(seats[0], lost[0]))
                    else:
                        act(OpenWindow())
                        act(Declare(seats[0], lost[0]))
                elif asks:
                    act(ask(asks))
                elif way == "environment":
                    act(rng.choice([a for a in options if isinstance(a, Call)]))
                else:
                    act(OpenWindow())
                    act(Declare(seats[0], rng.choice(state.sets_in_play())))
            case Phase.WINDOW if style == "press" and seats and rng.below(3) == 0:
                act(press(seats))
            case Phase.WINDOW:
                if way == "environment":
                    for seat in rng.shuffled(seats):
                        act(Pass(seat))
                act(CloseWindow())
            case Phase.ASSIGN if way == "website" and rng.below(6) == 0:
                act(AssignTimeout())
            case Phase.ASSIGN:
                call = state.call
                assert call is not None
                mates = team_seats(team_of(call.caller))
                true = (state.holder(card) for card in set_cards(call.set_id))
                act(
                    Assign(
                        call.caller,
                        tuple(
                            h if h in mates and rng.below(8) else rng.choice(mates) for h in true
                        ),
                    )
                )
            case Phase.CHOOSE | Phase.VOTE if way == "website" and rng.below(4) == 0:
                act(ChoiceTimeout())
            case _:
                seat = rng.choice(seats)
                act(rng.choice(legal_actions(state, seat)))
    return tuple(actions)


def random_games(first: int, games: int) -> Iterator[Game]:
    """``games`` of each way: by chance, and one in ten led to each of three rare places."""
    for n in range(first, first + games):
        seed = SplitMix64(n).next_u64()
        yield f"chance {n}", "environment", seed, random_game(seed, n)
        yield f"chance {n}", "website", seed, steered("website", seed, "press")
        if n % 10 == 0:
            for way in cast(tuple[Way, Way], ("environment", "website")):
                for style in cast(tuple[Style, ...], ("drain", "long", "brink")):
                    yield f"{style} {n}", way, seed, steered(way, seed, style)


def one(reader: str, n: int) -> Tally:
    """The random games numbered ``n``."""
    tally = Tally()
    for game in random_games(n, 1):
        tally.add(compare(reader, game))
    return tally


def total(tallies: Iterable[Tally]) -> Tally:
    out = Tally()
    for tally in tallies:
        out.add(tally)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="The engine beside the second reader's rules.")
    parser.add_argument("what", choices=("golden", "random", "stored"))
    parser.add_argument("--reader", required=True, help="the program built from languages/haskell")
    parser.add_argument("--games", type=int, default=100, help="for random: of each way of playing")
    parser.add_argument("--first", type=int, default=0, help="for random: the first game's number")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--file", type=Path, help="for stored: the games")
    args = parser.parse_args()
    with mp.get_context("spawn").Pool(args.workers) as pool:
        if args.what == "random":
            numbers = range(args.first, args.first + args.games)
            found = total(pool.imap_unordered(partial(one, args.reader), numbers))
        else:
            games = golden() if args.what == "golden" else stored(args.file)
            found = total(pool.imap_unordered(partial(compare, args.reader), games))
    print(f"games {dict(found.games)}")
    print("; ".join(f"{what}: {n:,}" for what, n in sorted(found.seen.items())))
    for kind, n in found.differ.most_common():
        if kind in KNOWN:
            print(f"written differently, {n:,} times: {kind}: {KNOWN[kind]}")
    faults = [(kind, n) for kind, n in found.differ.most_common() if kind not in KNOWN]
    for kind, n in faults:
        print(f"DIFFERENT, {n:,} times: {kind}\n    first: {found.first[kind]}")
    print(f"{len(faults)} kinds of difference" if faults else "PASS")
    return 1 if faults else 0


if __name__ == "__main__":
    raise SystemExit(main())
