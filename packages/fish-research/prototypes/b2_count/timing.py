"""Time Layer 1 and the exact count at every decision point of random games.

Decision point = after each event (and at the deal), for each seat's view and the public view,
with full memory (the RQ1 definition) and last-8 (the website bot's memory).
"""

import statistics
import sys
import time

from fish_rules.cards import SEATS
from fish_rules.deduce.games import _recent  # noqa: PLC2701 (scratch use)
from fish_rules.deduce.solve import deduce
from fish_rules.engine import apply
from fish_rules.events import AskEvent, CallEvent, ChoiceEvent
from fish_rules.playout import random_game
from fish_rules.state import new_game
from fish_rules.view import latest_event, project

from count import count, marginals

games = int(sys.argv[1]) if len(sys.argv) > 1 else 10
source = sys.argv[2] if len(sys.argv) > 2 else "playout"
from fish_rules.codec import action_from_data
def game_actions(seed, g):
    if source == "b0":
        from fish_agents.b0 import B0
        from fish_agents.play import play_game
        rec = play_game([B0()] * 6, seed)
        return tuple(action_from_data(a) for a in rec["actions"])
    return random_game(seed, 9000 + g)
rows: dict[tuple[str, str], dict[str, list[float]]] = {}


def record(view, memory, name, seconds):
    rows.setdefault((view, memory), {}).setdefault(name, []).append(seconds * 1000)


for g in range(games):
    seed = 5000 + g
    actions = game_actions(seed, g)
    state, last, events = new_game(seed), None, []

    def measure():
        for seat in (None, *SEATS):
            for memory, remembered in (("full", None), ("last-8", 8)):
                view = project(state, 0 if seat is None else seat, last)
                ev = _recent(events, remembered)
                t0 = time.perf_counter()
                d = deduce(view, ev, use_hand=seat is not None)
                t1 = time.perf_counter()
                count(d.constraints)
                t2 = time.perf_counter()
                marginals(d.constraints)
                t3 = time.perf_counter()
                kind = "public" if seat is None else "seat"
                record(kind, memory, "layer1", t1 - t0)
                record(kind, memory, "count", t2 - t1)
                record(kind, memory, "marginals", t3 - t2)

    measure()
    for action in actions:
        state, records = apply(state, action)
        last = latest_event(records, last)
        produced = [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
        if produced:
            events += produced
            measure()


def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))]


print(f"{games} {source} games; times in ms per decision point")
print(f"{'view':7} {'memory':7} {'what':10} {'n':>6} {'median':>8} {'mean':>8} {'p90':>8} {'p99':>8} {'max':>8}")
for (view, memory), d in rows.items():
    base = statistics.median(d["layer1"])
    for name, xs in d.items():
        print(
            f"{view:7} {memory:7} {name:10} {len(xs):6d} {statistics.median(xs):8.2f} "
            f"{statistics.fmean(xs):8.2f} {q(xs, .9):8.2f} {q(xs, .99):8.2f} {max(xs):8.2f}   median {statistics.median(xs)/base:6.1f}x Layer 1"
        )
