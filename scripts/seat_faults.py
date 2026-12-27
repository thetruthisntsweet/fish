"""Traces of D175's two faults in the games recorded so far. Counts only: no pseudonyms, no
moves, no outcomes.

    uv run python scripts/seat_faults.py ~/FishBackups/corpus-2026-12-21.jsonl.gz

1. **A late move played as the bot's.** Every bot action follows a ``bot_delay`` row written in
   the same instant. A move by a seat a bot holds with no such row was its person's, handled
   too late. These can be counted exactly.
2. **A newer connection shown nothing.** This leaves no row of its own. What can be counted is
   the most it can have cost: seats lost because a turn ran out while the person's page was
   still answering pings. People who were only slow, or had walked away, are in that count too.
"""

import argparse
import gzip
import json
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, Final

ANSWERING_US: Final = 12_000_000
"""Pings go out every 5 seconds (R.8.7), so a page that is there answered in the last 12."""


def faults(record: Mapping[str, Any]) -> Counter[str]:
    """What one game shows."""
    log, causes, actions = record["log"], record["causes"], record["actions"]
    received = [times[0] for times in record["times"]]
    found = Counter(games=1)
    waits = {(r["seat"], r["after"], r["at_us"])
             for r in log if r["type"] == "bot_delay" and not r["dropped"]}  # fmt: skip
    for row in log:
        if row["type"] != "handover":
            continue
        seat, start = row["seat"], row["after"]
        found["handovers"] += 1
        found[f"handovers: {row['reason']}"] += 1
        for n in range(start, len(causes)):
            if causes[n].get("seat") != seat:
                continue
            # A press that opens a window is two actions, with one wait before the first.
            second = actions[n]["type"] == "Declare" and n > 0 and (
                actions[n - 1]["type"] == "OpenWindow" and causes[n - 1] == causes[n])  # fmt: skip
            if (seat, n - second, received[n]) not in waits:
                found["late moves"] += 1
        answered = [r["at_us"] for r in log if r["type"] == "rtt" and r["seat"] == seat]
        there = any(0 <= row["at_us"] - at <= ANSWERING_US for at in answered)
        if row["reason"] == "turn_timeout" and there:
            found["turns that ran out on an answering page"] += 1
    return found


def total(records: Iterable[Mapping[str, Any]]) -> Counter[str]:
    out: Counter[str] = Counter()
    for record in records:
        out += faults(record)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Count the traces of D175's faults.")
    parser.add_argument("export", type=Path)
    args = parser.parse_args()
    with gzip.open(args.export, "rt", encoding="utf-8") as file:
        found = total(json.loads(line) for line in file if line.strip())
    print(f"games: {found['games']}")
    ran_out, dropped = found["handovers: turn_timeout"], found["handovers: disconnect"]
    print(f"seats handed to a bot: {found['handovers']}")
    print(f"  a turn ran out: {ran_out}; disconnected: {dropped}")
    print(f"1. late moves played as the bot's: {found['late moves']}")
    answering = found["turns that ran out on an answering page"]
    print(f"2. turns that ran out while the page was answering pings: {answering}")
    print("   (at most this many were stuck; the rest were slow or had walked away)")


if __name__ == "__main__":
    main()
