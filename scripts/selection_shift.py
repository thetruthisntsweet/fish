"""How far results could move because of who and what drops out (MMA9; docs/selection.md).

Three parts, each on simulated or bot games, never on people's:

1. games left out: the shift for each share dropped, from the exact formula;
2. people who play more: SS1's simulated corpora, every card or action counting the same
   against every person counting the same;
3. H1b: careful players who ask at random, the gain of a perfect model of them by stage of the
   game, and which games reach the late stage at all.

    uv run python scripts/selection_shift.py --json docs/selection.json

The same on every machine and for any ``--workers``. About ten minutes on ten cores.
"""

import argparse
import json
import os
from collections.abc import Sequence
from concurrent.futures import Executor, ProcessPoolExecutor
from dataclasses import astuple
from functools import partial
from pathlib import Path
from typing import Final

import numpy as np

from fish_agents.memory import FULL
from fish_research.features import synthetic_table
from fish_research.l1score import STAGES
from fish_research.randomplay import gain
from fish_research.selection import (
    EARLY,
    LATE,
    Estimate,
    Position,
    both_weightings,
    by_stage,
    contrast,
    dropping_cv,
    reaches_late,
    scored,
    shift,
    stage_of,
    worst_correlation,
)
from fish_research.ss1.corpus import generate
from fish_research.ss1.settings import Settings
from fish_research.ss1.truth import population_truths
from fish_research.synthetic import Player, play, read_record
from fish_research.walk import believe, random_askers
from fish_rules.cards import SEATS

GAME_SD: Final = 0.061
"""A game's RQ1 gain per card: the pilot's standard error 0.0148 times sqrt(17) (docs/mde.md
§3)."""
MDE: Final = 0.0140
ROOT: Final = 20261224
SEED: Final = 20261224
SHARES: Final = (0.03, 0.05, 0.1, 0.18, 0.3)
RANDOM_FIRST: Final = 17_100_000_000
BOT_FIRST: Final = {"B1": 15_100_000_000, "B2": 16_100_000_000}


# ---------------------------------------------------------------- 1. games left out


def left_out() -> list[dict[str, float]]:
    return [
        {
            "share left out": d,
            **{f"correlation {r}": round(shift(r, GAME_SD, dropping_cv(d)), 4)
               for r in (0.1, 0.3)},
            "worst": round(shift(worst_correlation(d), GAME_SD, dropping_cv(d)), 4),
        }
        for d in SHARES
    ]  # fmt: skip


# ---------------------------------------------------------------- 2. people who play more


def corpora(settings: Settings, ks: Sequence[int]) -> list[tuple[float, float, float, float]]:
    truths = {"cohort": (settings.mu, settings.leak), "thousand": (settings.mu, settings.leak)}
    out: list[tuple[float, float, float, float]] = []
    for k in ks:
        corpus = generate(settings, ROOT, k, truths)  # type: ignore[arg-type]
        found = both_weightings(corpus.test_set("cohort"), corpus.uses_fallback)
        out.append((*found.by_event, *found.by_person))
    return out


def participation(pool: Executor, number: int, workers: int) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for shape in (0.5, 1.0, 1.5):
        for kappa in (0.0, 0.3, 0.6):
            settings = Settings(participation=shape, informative=kappa, rho=0.1, thousand_games=6)
            parts = [range(n, number, workers * 4) for n in range(workers * 4)]
            rows = np.array(
                [r for some in pool.map(partial(corpora, settings), parts) for r in some]
            )
            rows -= np.array([settings.mu, settings.leak] * 2)
            truth = population_truths(settings, ROOT)["cohort"]
            out.append({
                "participation": shape, "informative": kappa, "corpora": number,
                "exact shift, by event": [round(truth[0] - settings.mu, 4),
                                          round(truth[1] - settings.leak, 4)],
                "shift": {name: [round(float(x), 4) for x in rows.mean(axis=0)[at]]
                          for name, at in (("by event", slice(0, 2)), ("by person", slice(2, 4)))},
                "spread": {name: [round(float(x), 4) for x in rows.std(axis=0, ddof=1)[at]]
                           for name, at in (("by event", slice(0, 2)),
                                            ("by person", slice(2, 4)))},
            })  # fmt: skip
            print(json.dumps(out[-1]), flush=True)
    return out


# ---------------------------------------------------------------- 3. stages


def random_positions(every: int, number: int) -> tuple[bool, list[Position]]:
    """Whether the game reached the late stage, and one seat at every ``every``-th event before
    its last, and at every late event, since few cards are scored there: the perfect model's
    own expected gain, which is less noisy than the realized one and has the same mean."""
    table, hands = random_askers(RANDOM_FIRST + number)
    in_play = [sum(map(len, h)) for h in hands]
    out: list[Position] = []
    for seen in range(1, len(table.shown)):
        if stage_of(in_play[seen]) != LATE and (seen - 1 - number) % every:
            continue
        seat = (number + seen) % len(SEATS)
        hand = hands[seen][seat]
        counted = len(scored(table, seen, seat, hand))
        if not counted:
            continue
        parts = believe(table, seen, seat, hand, "ASKERS", 1_000 * number + seen)
        cards, b2 = parts[0].cards, parts[0].b2
        mean = type(parts[0])(cards, b2, (parts[0].perfect + parts[1].perfect) / 2, 0)
        expected = 2 * gain(mean) - (gain(parts[0]) + gain(parts[1])) / 2
        where = {card: s for s, held in enumerate(hands[seen]) for card in held}
        lost = -float(np.log2(b2[np.arange(len(cards)), [where[c] for c in cards]]).sum())
        out.append(Position(number, stage_of(in_play[seen]), counted, expected, lost))
    return any(stage_of(n) == LATE for n in in_play[1:-1]), out


def scored_by_stage(job: tuple[str, int]) -> tuple[bool, tuple[int, ...]]:
    """Whether the game reached the late stage, and by stage how many cards one seat at every
    event before the last is scored on."""
    who, number = job
    if who == "random askers":
        table, hands = random_askers(RANDOM_FIRST + number)
    else:
        bot = Player(f"{who.lower()}-v1", FULL)
        table, hands = synthetic_table(read_record(play([bot] * 6, BOT_FIRST[who] + number)))
    counts = [0] * len(STAGES)
    reached = False
    for seen in range(1, len(table.shown)):
        stage = stage_of(sum(map(len, hands[seen])))
        reached |= stage == LATE
        seat = (number + seen) % len(SEATS)
        counts[stage] += len(scored(table, seen, seat, hands[seen][seat]))
    return reached, tuple(counts)


def _show(e: Estimate) -> list[float]:
    return [round(x, 4) for x in astuple(e)]


def stages(pool: Executor, games: int, every: int, bot_games: int) -> dict[str, object]:
    reached: list[bool] = []
    rows: list[Position] = []
    for n, (late, some) in enumerate(
        pool.map(partial(random_positions, every), range(games)), 1
    ):  # fmt: skip
        reached.append(late)
        rows += some
        if n % 20 == 0:
            print(f"random askers: {n} of {games} games, {len(rows)} positions", flush=True)
    everyone = list(range(games))
    long = [n for n in everyone if reached[n]]
    short = [n for n in everyone if not reached[n]]
    sampled = sorted(reaches_late(rows))
    result: dict[str, object] = {
        "games": games, "every": every, "positions": len(rows),
        "games that reach the late stage": len(long),
        "games with a late position scored": len(sampled),
        "gain and B2's loss by stage": {
            name: [_show(e) for e in by_stage(rows, everyone, s, SEED)]
            for s, name in enumerate(("early", "middle", "late"))
        },
        "early gain, games that reach late": _show(by_stage(rows, long, EARLY, SEED)[0]),
        "early gain, games that do not": _show(by_stage(rows, short, EARLY, SEED)[0]),
        "late less early, all games": _show(contrast(rows, everyone, SEED)),
        "late less early, only games that reach late": _show(contrast(rows, long, SEED)),
    }  # fmt: skip
    for who in ("random askers", *BOT_FIRST):
        found = list(pool.map(scored_by_stage, [(who, n) for n in range(bot_games)], chunksize=4))
        cards = np.array([c for _, c in found])
        result[f"{who}, all events"] = {
            "games": bot_games,
            "reach the late stage": round(sum(late for late, _ in found) / bot_games, 3),
            "have a scored card there": round(float((cards[:, LATE] > 0).mean()), 3),
            "scored cards by stage": [round(float(x), 4) for x in cards.sum(axis=0) / cards.sum()],
        }
    return result


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="How far selection could move the results.")
    parser.add_argument("--corpora", type=int, default=2_000)
    parser.add_argument("--games", type=int, default=240)
    parser.add_argument("--every", type=int, default=25)
    parser.add_argument("--bot-games", type=int, default=200)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    result: dict[str, object] = {"a game's sd, bits per card": GAME_SD, "MDE": MDE,
                                 "games left out": left_out()}  # fmt: skip
    with ProcessPoolExecutor(args.workers) as pool:
        result["people who play more"] = participation(pool, args.corpora, args.workers)
        result["H1b"] = stages(pool, args.games, args.every, args.bot_games)
    print(json.dumps(result, indent=1))
    if args.json:
        args.json.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
