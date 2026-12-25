"""How many choices a player of Fish has, in games bots play (CC2; docs/size.md).

The first ``--games`` games of three parts of the synthetic set (docs/synthetic.md §2), made again
from their seeds: six B0s, six B1s and six B2s, the last two with full memory. Bot games only,
never a person's. At every decision it counts the legal actions:

- **a turn**: the asks open to the player, and beside them the calls, each a set in play and one of
  the 729 ways to assign it (R.4.1), as if naming and assigning were one choice;
- **a window**: the environment asks every seat after every event whether to declare a set in play
  or pass (R.8.9);
- **an assignment** of a call declared in a window: 729;
- **a choice or vote** after a call.

``log10 of the choices`` is the sum over a game of the logs of those counts: how many games there
would be if every decision of this one had been open the same way. It describes games as played and
is not a count of the tree, whose bounds are in ``fish_research.size``.

    uv run python scripts/branching.py --workers 10 --json docs/branching.json

The same on every machine and for any ``--workers``.
"""

import argparse
import json
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from math import log10
from pathlib import Path
from typing import Final

import numpy as np

from fish_agents.memory import FULL
from fish_research.mix import PARTS as MIX
from fish_research.size import FISH, most_asks
from fish_research.synthetic import Player, play, read_record
from fish_rules.engine import apply, legal_asks
from fish_rules.events import Ask, Assign, Call, Choose, Declare, Pass, Vote
from fish_rules.state import Outcome, Phase, new_game

PARTS: Final = {
    "B0": ("placebo-train", Player("b0-v1")),
    "B1": ("b1-self", Player("b1-v1", FULL)),
    "B2": ("b2-self", Player("b2-v1", FULL)),
}
ASSIGNMENTS: Final = FISH.team**FISH.set_size
RESAMPLES: Final = 10_000
SEED: Final = 20261226


@dataclass(slots=True)
class Game:
    asks: int = 0
    finished: bool = False
    decisions: Counter[str] = field(default_factory=Counter[str])
    logs: dict[str, float] = field(default_factory=dict[str, float])
    """The sum of log10 of the choices, by kind of decision."""
    open_asks: list[int] = field(default_factory=list[int])
    """Legal asks at each turn, and, beside each, the sets in play."""
    sets: list[int] = field(default_factory=list[int])

    def decide(self, kind: str, choices: int) -> None:
        self.decisions[kind] += 1
        self.logs[kind] = self.logs.get(kind, 0.0) + log10(choices)


def measure(who: str, number: int) -> Game:
    name, player = PARTS[who]
    first = next(part.first_seed for part in MIX if part.name == name)
    record = read_record(play([player] * FISH.seats, first + number))
    state = new_game(first + number)
    out = Game(finished=record.final.outcome is Outcome.FINISHED)
    named_on_a_turn = False
    for action in record.actions:
        in_play = len(state.sets_in_play())
        match action:
            case Ask() | Call():
                sizes = tuple(len(hand) for hand in state.hands)
                run_out = state.phase is Phase.RUNOUT
                asks = (
                    0 if run_out else len(legal_asks(action.seat, state.hands[action.seat], sizes))
                )
                if not run_out:
                    out.open_asks.append(asks)
                    out.sets.append(in_play)
                    out.asks += isinstance(action, Ask)
                out.decide("run-out" if run_out else "turn", asks + in_play * ASSIGNMENTS)
                named_on_a_turn = isinstance(action, Call)
            case Declare() | Pass():
                out.decide("window", 1 + in_play)
                named_on_a_turn = False
            case Assign():
                if not named_on_a_turn:
                    out.decide("assignment", ASSIGNMENTS)
            case Choose() | Vote():
                assert state.choice is not None
                out.decide("choice", len(state.choice.candidates))
            case _:
                pass
        state, _ = apply(state, action)
    return out


def mean(values: Sequence[float], resample: np.ndarray) -> dict[str, float]:
    """The mean over games, with a 95% bootstrap interval."""
    v = np.asarray(values, dtype=float)
    low, high = np.percentile(v[resample].mean(axis=1), [2.5, 97.5])
    return {"mean": float(v.mean()), "low": float(low), "high": float(high)}


def summary(who: str, games: Sequence[Game]) -> dict[str, object]:
    resample = np.random.default_rng(SEED).integers(0, len(games), (RESAMPLES, len(games)))
    asks = np.array([n for g in games for n in g.open_asks])
    sets = np.array([n for g in games for n in g.sets])
    kinds = ("turn", "run-out", "window", "assignment", "choice")
    return {
        "games": len(games),
        "finished": sum(g.finished for g in games),
        "asks_a_game": mean([g.asks for g in games], resample),
        "legal_asks_at_a_turn": {
            "turns": len(asks),
            "mean": float(asks.mean()),
            "percentiles_5_50_95": [float(x) for x in np.percentile(asks, [5, 50, 95])],
            "most": int(asks.max()),
            "none": int((asks == 0).sum()),
            "by_sets_in_play": {
                str(k): {"turns": int((sets == k).sum()), "mean": float(asks[sets == k].mean()),
                         "most": int(asks[sets == k].max()), "bound": most_asks(FISH, k)}
                for k in range(FISH.sets, 0, -1) if (sets == k).any()
            },
        },
        "sets_in_play_at_a_turn": float(sets.mean()),
        "decisions_a_game": {k: mean([g.decisions[k] for g in games], resample) for k in kinds},
        "log10_choices_a_game": {
            **{k: mean([g.logs.get(k, 0.0) for g in games], resample) for k in kinds},
            "all": mean([sum(g.logs.values()) for g in games], resample),
        },
        "log10_asks_only_a_game": mean(
            [sum(log10(n) for n in g.open_asks if n) for g in games], resample
        ),
    }  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description="Count the choices in bot games.")
    parser.add_argument("--games", type=int, default=200, help="games of each kind")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    if min(args.games, args.workers) < 1:
        parser.error("--games and --workers must be at least 1")
    out: dict[str, object] = {}
    with ProcessPoolExecutor(args.workers) as pool:
        for who in PARTS:
            n = args.games
            out[who] = summary(who, list(pool.map(measure, [who] * n, range(n), chunksize=2)))
            print(who, json.dumps(out[who], indent=1), flush=True)
    if args.json:
        args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
