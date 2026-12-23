"""B2's evaluation (T5.3; docs/b2.md): how B2 plays at each memory setting, every game checked.

- ``self``: six B2s, ``--self-games`` at each of ``--self-memories``, from seed 7,000,000: the
  first deals of DY1's B1 games (scripts/dy1.py), so the two agents' finishing shares compare.
- ``b0`` and ``b1``: B2 against three B0s, or three B1s with the same memory, ``--games`` seeds at
  each of ``--memories``, each seed played twice, with B2 as either team.

It reports how many games finished (R.8.2), and for the unfinished how many ended locked (every
open set split within one team, docs/dy1.md); the share of finished games B2 won with a 95% Wilson
interval; mean asks; and B2's calls, those it chose and those it had to make, with how many of
the forced ones were right. Every game is checked as the B0 soak checks (every R.9 invariant, a
record that replays), and every call B2 chose must have been right. Exits 1 and names the first
failing game otherwise. Results do not depend on ``--workers``; ``seconds`` do.

Run: ``uv run python scripts/eval_b2.py --json eval-b2.json``.
"""

import argparse
import json
import os
import sys
import time
from collections import defaultdict
from collections.abc import Mapping
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import cast

from eval_b1 import Checked, wilson
from soak_b0 import InvariantError, check_record

from fish_agents.b0 import B0
from fish_agents.b1 import b1
from fish_agents.b2 import B2_VERSION, b2
from fish_agents.base import Agent
from fish_agents.memory import FULL, NONE, MemorySetting
from fish_agents.play import play_game
from fish_research.dy1 import course
from fish_rules.cards import team_of
from fish_rules.codec import action_from_data
from fish_rules.engine import replay
from fish_rules.events import CallEvent
from fish_rules.version import RULESET_VERSION

SELF_SEED = 7_000_000


def setting(name: str) -> MemorySetting:
    """``full``, ``none`` or ``last-k``."""
    if name in ("full", "none"):
        return FULL if name == "full" else NONE
    kind, _, k = name.rpartition("-")
    if kind != "last" or not k.isdigit() or int(k) < 1:
        raise ValueError(f"a memory is full, none or last-k, not {name!r}")
    return MemorySetting.last_k(int(k))


class CheckedB2(Checked):
    """B2 with memory, noting each call it chooses because Layer 1 proves it."""

    def __init__(self, memory: MemorySetting) -> None:
        super().__init__(memory)
        self.agent = b2(memory)


@dataclass(frozen=True, slots=True)
class Game:
    """One game: B2 with ``memory`` as ``team`` against ``matchup``."""

    matchup: str
    memory: str
    team: int
    seed: int
    finished: bool = False
    locked: bool = False
    won: bool = False
    asks: int = 0
    chosen_calls: int = 0
    forced_calls: int = 0
    forced_right: int = 0
    seconds: float = 0.0
    failure: str | None = None


def play(game: Game) -> Game:
    """Play and check ``game``; the same game with its results, or its failure."""
    try:
        return _play(game)
    except Exception as error:  # report any failure, with its game
        return replace(game, failure=f"{type(error).__name__}: {error}")


def _play(game: Game) -> Game:
    memory = setting(game.memory)
    tested = CheckedB2(memory)
    opponent: Agent = {"self": lambda: tested, "b0": B0, "b1": lambda: b1(memory)}[game.matchup]()
    ours: list[Agent] = [tested] * 3
    theirs = [opponent] * 3
    started = time.perf_counter()
    record = play_game(theirs + ours if game.team else ours + theirs, game.seed)
    seconds = time.perf_counter() - started
    asks, _, finished = check_record(game.seed, record)
    data = cast("list[Mapping[str, object]]", record["actions"])
    actions = [action_from_data(action) for action in data]
    calls = [r for _, step in replay(game.seed, actions) for r in step if isinstance(r, CallEvent)]
    mine = [c for c in calls if game.matchup == "self" or team_of(c.caller) == game.team]
    chosen = [c for c in mine if (c.caller, c.set_id) in tested.proved]
    for call in chosen:
        if not call.correct:
            raise InvariantError(f"B2 at seat {call.caller} chose set {call.set_id}, wrongly")
    return replace(
        game,
        finished=finished,
        locked=not finished and course(game.seed, data).locked_at_end,
        won=record["winner"] == game.team,
        asks=asks,
        chosen_calls=len(chosen),
        forced_calls=len(mine) - len(chosen),
        forced_right=sum(c.correct for c in mine) - len(chosen),
        seconds=seconds,
    )


def summary(results: list[Game]) -> list[dict[str, object]]:
    groups: dict[tuple[str, str], list[Game]] = defaultdict(list)
    for game in results:
        groups[game.matchup, game.memory].append(game)
    rows: list[dict[str, object]] = []
    for (matchup, memory), games in groups.items():
        finished = [g for g in games if g.finished]
        wins = sum(g.won for g in finished)
        against = matchup != "self"
        rows.append(
            {
                "matchup": matchup,
                "memory": memory,
                "games": len(games),
                "finished": len(finished),
                "finished_interval": wilson(len(finished), len(games)),
                "unfinished_locked": sum(g.locked for g in games),
                "won": wins if against else None,
                "win_interval": wilson(wins, len(finished)) if against else None,
                "mean_asks": sum(g.asks for g in games) / len(games),
                "chosen_calls": sum(g.chosen_calls for g in games),
                "forced_calls": sum(g.forced_calls for g in games),
                "forced_right": sum(g.forced_right for g in games),
                "mean_seconds": sum(g.seconds for g in games) / len(games),
            }
        )
    return rows


def table(rows: list[dict[str, object]]) -> list[str]:
    lines = [
        "| Against | B2 memory | Finished | 95% interval | Unfinished: locked | B2 won "
        "| 95% interval | Mean asks | Chosen calls | Forced calls (right) | Seconds a game |",
        "|---" * 11 + "|",
    ]
    for r in rows:
        low, high = cast("tuple[float, float]", r["finished_interval"])
        won = r["win_interval"]
        share = "-" if won is None else "{:.2f} to {:.2f}".format(*cast("tuple[float, float]", won))
        lines.append(
            f"| {r['matchup']} | {r['memory']} | {r['finished']} of {r['games']} "
            f"| {low:.2f} to {high:.2f} | {r['unfinished_locked']} "
            f"| {'-' if r['won'] is None else r['won']} | {share} | {r['mean_asks']:.0f} "
            f"| {r['chosen_calls']} | {r['forced_calls']} ({r['forced_right']}) "
            f"| {r['mean_seconds']:.1f} |"
        )
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate B2 and check every game.")
    parser.add_argument("--self-games", type=int, default=200)
    parser.add_argument(
        "--self-memories", default="full,last-24,last-16,last-12,last-8,last-4,last-2,last-1,none"
    )
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--memories", default="full,last-8,last-2,none")
    parser.add_argument("--first-seed", type=int, default=0, help="for the b0 and b1 matchups")
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    seeds = range(args.first_seed, args.first_seed + args.games)
    planned = [
        Game("self", memory, 0, seed)
        for memory in args.self_memories.split(",")
        for seed in range(SELF_SEED, SELF_SEED + args.self_games)
    ] + [
        Game(matchup, memory, team, seed)
        for matchup in ("b0", "b1")
        for memory in args.memories.split(",")
        for seed in seeds
        for team in (0, 1)
    ]
    for memory in {game.memory for game in planned}:
        setting(memory)  # a bad name fails here, not in every game
    results: list[Game] = []
    started = time.perf_counter()
    with ProcessPoolExecutor(args.workers) as pool:
        for game in pool.map(play, planned, chunksize=2):
            results.append(game)
            if len(results) % max(1, len(planned) // 40) == 0:
                seconds = time.perf_counter() - started
                now = f"{len(results)} of {len(planned)} games, {seconds:.0f} s"
                print(f"{now} ({game.matchup}, {game.memory})", file=sys.stderr, flush=True)
    failures = [g for g in results if g.failure is not None]
    rows = summary([g for g in results if g.failure is None])
    print("\n".join(table(rows)))
    print(f"\n{len(results)} games; failures: {len(failures)}")
    for game in failures[:1]:
        print(f"first failure: {game}")
    if args.json:
        out = {
            "agent": B2_VERSION,
            "ruleset": RULESET_VERSION,
            "self_seed": SELF_SEED,
            "first_seed": args.first_seed,
            "rows": rows,
            "failures": [asdict(g) for g in failures],
        }
        args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
