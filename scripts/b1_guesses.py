"""How often B1 guesses an assignment (A1 Symmetry Plan §6; docs/symmetry.md).

When B1 assigns a set whose cards it does not all know to be on its team, it takes each
unknown card's holder from Layer 1's example deal, then the lowest-numbered teammate who may
hold it. Neither relabels, so this branch is where B1 is not equivariant even over random
seeds (packages/fish-agents/tests/test_symmetry_b1.py). This script measures how much of B1's
play it touches.

Run: ``uv run python scripts/b1_guesses.py --games 100 --workers 4 --json b1-guesses.json``.

For each memory setting (full, last-8, none) B1 (b1-v1) plays ``--games`` environment games
from seeds ``--first-seed`` onward in two matchups: ``b0``, three B1s against three B0s (B1 as
team 0 on even seeds and team 1 on odd), and ``self``, six B1s. For B1's seats it counts every
decision, every assignment, the assignments it had to guess, how many cards it guessed in them,
and how many guessed assignments were right anyway. The environment never hands B1 a call it
did not choose; on the website a bot that takes over a seat can be, so there the share can be
higher. Prints a Markdown table, and with ``--json`` writes the numbers to a file.
"""

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

from fish_agents.b0 import B0
from fish_agents.b1 import B1_VERSION, b1, known_on_team
from fish_agents.base import Agent, PolicyStreams
from fish_agents.memory import FULL, NONE, MemorySetting
from fish_env.env import AGENTS, FishEnv, seat_of
from fish_rules.action_index import decode
from fish_rules.cards import SEATS, set_cards, team_of
from fish_rules.events import Assign
from fish_rules.state import Phase

MEMORIES = {"full": FULL, "last-8": MemorySetting.last_k(8), "none": NONE}
MATCHUPS = ("b0", "self")


@dataclass
class Counts:
    """B1's decisions in some games, and the assignments among them it had to guess."""

    games: int = 0
    decisions: int = 0
    assignments: int = 0
    guessed: int = 0
    guessed_cards: int = 0
    guessed_right: int = 0

    def add(self, other: Counts) -> None:
        for field, value in asdict(other).items():
            setattr(self, field, getattr(self, field) + value)


def play(matchup: str, memory: str, game_seed: int) -> Counts:
    """One game; the counts for B1's seats."""
    bot = b1(MEMORIES[memory])
    b1_team = game_seed % 2 if matchup == "b0" else None
    agents: list[Agent] = [
        bot if b1_team is None or team_of(seat) == b1_team else B0() for seat in SEATS
    ]
    game = FishEnv()
    game.reset(seed=game_seed)
    streams = PolicyStreams(game_seed)
    counts = Counts(games=1)
    while game.agents:
        for seat in SEATS:
            if agents[seat] is bot:
                bot.observe(game.view(AGENTS[seat]))
        agent = game.agent_selection
        if game.terminations[agent] or game.truncations[agent]:
            game.step(None)
            continue
        seat = seat_of(agent)
        view = game.view(agent)
        state = game.game
        action = agents[seat].act(view, streams.for_decision(seat, state.events))
        if agents[seat] is bot:
            counts.decisions += 1
            if view.phase is Phase.ASSIGN and view.call is not None:
                counts.assignments += 1
                set_id = view.call.set_id
                unknown = len(set_cards(set_id)) - known_on_team(
                    seat, set_id, bot.memory(seat).deduction
                )
                if unknown:
                    truth = tuple(state.holder(card) for card in set_cards(set_id))
                    assigned = decode(seat, action, view.phase)
                    assert isinstance(assigned, Assign)
                    counts.guessed += 1
                    counts.guessed_cards += unknown
                    counts.guessed_right += assigned.holders == truth
        game.step(action)
    return counts


def _cell(args: tuple[str, str, int, int]) -> tuple[str, str, Counts]:
    matchup, memory, first, games = args
    total = Counts()
    for seed in range(first, first + games):
        total.add(play(matchup, memory, seed))
    return matchup, memory, total


def table(results: list[tuple[str, str, Counts]]) -> str:
    lines = [
        f"B1 ({B1_VERSION}): assignments it had to guess",
        "",
        "| Matchup | Memory | Games | B1 decisions | Assignments | Guessed | Share of decisions "
        "| Cards guessed | Guessed but right |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for matchup, memory, c in results:
        share = c.guessed / c.decisions if c.decisions else 0.0
        lines.append(
            f"| {matchup} | {memory} | {c.games} | {c.decisions} | {c.assignments} | {c.guessed}"
            f" | {share:.5f} | {c.guessed_cards} | {c.guessed_right} |"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Measure how often B1 guesses an assignment.")
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--first-seed", type=int, default=0)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--memories", default=",".join(MEMORIES))
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    memories = args.memories.split(",")
    if unknown := [m for m in memories if m not in MEMORIES]:
        parser.error(f"unknown memory setting {unknown[0]!r}; choose from {', '.join(MEMORIES)}")
    cells = [(m, k, args.first_seed, args.games) for m in MATCHUPS for k in memories]
    if args.workers == 1:
        results = [_cell(cell) for cell in cells]
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            results = list(pool.map(_cell, cells))
    print(table(results))
    if args.json is not None:
        data = [{"matchup": m, "memory": k, **asdict(c)} for m, k, c in results]
        args.json.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
