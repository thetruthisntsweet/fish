"""What the choice gain measures: known ways of asking at real decisions, some that ignore the
hand and some that use it (MMA2; docs/leakage.md §8; ``fish_research.choice``).

Fits the two models on the first ``--train`` games and compares them on the next ``--test``.
Prints bits per ask with 95% intervals over games; then the same with plain logits, in which a
set cannot be chosen first; then with public features hidden from both models. The numbers are
the same for any ``--workers``.

Run: ``uv run python scripts/choice_gain.py --json choice-gain.json``.
"""

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from fish_research.choice import ASKERS, HABITS, HAND_BLIND, HIDDEN, choice_gain, game_choices, pack

FIRST_SEED = 2_400_000
RESAMPLES = 10_000


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Measure the choice gain of known askers.")
    parser.add_argument("--train", type=int, default=90, help="games to fit on")
    parser.add_argument("--test", type=int, default=70, help="games to compare on")
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    seeds = range(FIRST_SEED, FIRST_SEED + args.train + args.test)
    with ProcessPoolExecutor(args.workers) as pool:
        games = list(pool.map(game_choices, seeds))
    print(f"{len(games)} games played", file=sys.stderr, flush=True)
    train, test = pack(games[: args.train]), pack(games[args.train :])
    asks = np.bincount(test.game, minlength=args.test)
    picks = np.random.default_rng(20261223).integers(0, args.test, size=(RESAMPLES, args.test))
    rows: list[dict[str, object]] = []
    print(f"{len(train.game):,} asks to fit on, {len(test.game):,} to compare on\n")
    print("| Asker | Uses the hand | Hidden from both | Bits per ask | 95% interval |")
    print("|---|---|---|---|---|")
    jobs = [("nothing", asker, False) for asker in ASKERS]
    jobs += [("nothing, cards all compete", asker, True) for asker in ASKERS]
    jobs += [(hidden, asker, False) for hidden in HIDDEN if HIDDEN[hidden] for asker in HABITS]
    for hidden, asker, flat in jobs:
        names = HIDDEN.get(hidden, ())
        gain = choice_gain(train, test, asker, names, flat=flat)
        bits = np.bincount(test.game, gain, minlength=args.test)
        drawn = bits[picks].sum(axis=1) / asks[picks].sum(axis=1)
        low, high = (float(x) for x in np.quantile(drawn, [0.025, 0.975]))
        uses = asker not in HAND_BLIND
        rows.append({"asker": asker, "uses_hand": uses, "hidden": hidden,
                         "bits": float(gain.mean()), "interval": [low, high]})  # fmt: skip
        print(f"| {asker} | {'yes' if uses else 'no'} | {hidden} | {gain.mean():+.4f} "
                  f"| {low:+.4f} to {high:+.4f} |", flush=True)  # fmt: skip
    if args.json:
        out = {"train_asks": len(train.game), "test_asks": len(test.game), "rows": rows}
        args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
