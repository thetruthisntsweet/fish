"""Whether best play in the miniatures needs certain misses, and what it leaks (GT2;
docs/miniature.md §5 and §6).

For each miniature: the value; what it costs either team to be forbidden certain misses, to have
them muted, and to choose its asks blind; how many certain misses a game best play can hold to and
be sure of; and RQ2's leakage score for the solution found, for ordinary and for blind teams.

    uv run python scripts/misses.py --workers 2 --json docs/misses.json

The same on every machine to about 1e-6, except the leakage, which depends on which of the best
lotteries the linear program finds.
"""

import argparse
import json
import multiprocessing as mp
from dataclasses import asdict
from pathlib import Path
from typing import Any, Final

from fish_research.mini import A, B, D, E, Mini
from fish_research.minitree import Misses
from fish_research.misses import leakage, loss, often, one_side, play, worth

GAMES: Final = (
    *(("A", Mini(A, limit)) for limit in range(1, 7)),
    *(("B", Mini(B, limit)) for limit in range(1, 8)),
    *(("B", Mini(B, limit, anyone=True)) for limit in range(1, 5)),
    *(("D", Mini(D, limit, before=(4, 4))) for limit in range(4, 6)),
    *(("E", Mini(E, limit)) for limit in range(1, 4)),
    *(("E, next call decides", Mini(E, limit, before=(1, 1))) for limit in range(1, 4)),
    *(("E, next call decides", Mini(E, limit, True, before=(1, 1))) for limit in range(1, 4)),
    ("E, next call decides", Mini(E, 4, before=(1, 1))),
)
BRIEF: Final = {len(GAMES) - 1}
"""Games so slow to solve that only the value, the ban and the muting are asked about."""

type Job = tuple[int, str, int]
"""A game, a question and a side."""


def answer(job: Job) -> tuple[Job, Any]:
    n, question, side = job
    m = GAMES[n][1]
    free = Misses.FREE
    match question:
        case "value":
            return job, worth(m)
        case "banned" | "muted":
            return job, worth(m, one_side(side, Misses(question), free))
        case "blind":
            return job, worth(m, blind=one_side(side, True, False))
        case "often":
            return job, often(m, side, worth(m))
        case _:
            both = question == "leakage, blind"
            solver, reaches = play(m, blind=(both, both))
            return job, [asdict(leakage(solver, reaches, s)) for s in (0, 1)]


def questions(n: int) -> list[Job]:
    """Everything asked about one game."""
    jobs: list[Job] = [(n, "value", 0)]
    jobs += [(n, q, side) for q in ("banned", "muted") for side in (0, 1)]
    if n not in BRIEF:
        jobs += [(n, "leakage", 0), (n, "leakage, blind", 0)]
        jobs += [(n, q, side) for q in ("blind", "often") for side in (0, 1)]
    return jobs


def tidy(x: float) -> float:
    return round(x, 6) + 0.0


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask about certain misses in the miniatures.")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be at least 1")
    jobs = [job for n in range(len(GAMES)) for job in questions(n)]
    found: dict[Job, Any] = {}
    with mp.get_context("spawn").Pool(args.workers) as pool:
        for done, (job, result) in enumerate(pool.imap(answer, jobs), 1):
            found[job] = result
            print(
                f"{done}/{len(jobs)}", GAMES[job[0]][0], GAMES[job[0]][1].limit, job[1], flush=True
            )

    rows: list[dict[str, object]] = []
    for n, (name, m) in enumerate(GAMES):
        value = found[n, "value", 0]
        row: dict[str, object] = {"game": name, "limit": m.limit, "anyone": m.anyone}
        row["value"] = tidy(value)
        for q in ("banned", "muted", "blind"):
            if (n, q, 0) in found:
                row[f"cost_{q}"] = [tidy(loss(value, found[n, q, side], side)) for side in (0, 1)]
        if n not in BRIEF:
            for k, word in enumerate(("fewest", "most")):
                counts = [round(found[n, "often", side][k], 3) + 0.0 for side in (0, 1)]
                row[f"{word}_certain_misses"] = counts
            for q in ("leakage", "leakage, blind"):
                row[q.replace(", ", "_")] = [
                    {k: round(x, 4) + 0.0 for k, x in one.items()} for one in found[n, q, 0]
                ]
        rows.append(row)
    print("| Game | Limit | Anyone | Value | Banned | Muted | Blind | Fewest | Most |")
    print("|---" * 9 + "|")
    for row in rows:
        kinds = ("cost_banned", "cost_muted", "cost_blind")
        shown = ["game", "limit", "anyone", "value", *kinds]
        shown += ["fewest_certain_misses", "most_certain_misses"]
        print("| " + " | ".join(str(row.get(key, "")) for key in shown) + " |")
    if args.json:
        args.json.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
