"""Correctness checks for count.py: closed forms at the deal, brute force on small synthetic
positions, and agreement with Layer 1's support on real game positions."""

import itertools
import math
import random
import sys

from fish_rules.cards import CARDS, SEATS, set_of
from fish_rules.deduce.games import knowledge
from fish_rules.deduce.history import AtLeastOne, Constraints
from fish_rules.playout import random_game
from fish_rules.state import new_game

from count import count, marginals

# 1. The deal.
d_pub = next(knowledge(new_game(1), (), None))
d_seat = next(knowledge(new_game(1), (), 0))
assert count(d_pub.constraints) == math.factorial(54) // math.factorial(9) ** 6
assert count(d_seat.constraints) == math.factorial(45) // math.factorial(9) ** 5
print("deal closed forms: ok", math.log2(count(d_pub.constraints)))


# 2. Brute force on small synthetic positions.
def brute(c: Constraints):
    cards = [k for k in CARDS if c.allowed[k]]
    total = 0
    marg = {k: {} for k in cards}
    options = [[s for s in SEATS if c.allowed[k] >> s & 1] for k in cards]
    for assign in itertools.product(*options):
        held = [0] * 6
        for s in assign:
            held[s] += 1
        if tuple(held) != tuple(c.sizes):
            continue
        where = dict(zip(cards, assign))
        if not all(any(where.get(k) == need.seat for k in need.cards) for need in c.at_least_one):
            continue
        total += 1
        for k, s in where.items():
            marg[k][s] = marg[k].get(s, 0) + 1
    return total, {k: v for k, v in marg.items() if v or True}


rng = random.Random(7)
nonzero = 0
for trial in range(400):
    n = rng.randint(4, 10)
    seats = rng.sample(range(6), rng.randint(2, 4))
    cards = sorted(rng.sample(range(18), n))  # sets 0..2
    allowed = [0] * 54
    for k in cards:
        m = 0
        while not m:
            m = sum(1 << s for s in seats if rng.random() < 0.7)
        allowed[k] = m
    # sizes from a random true assignment, so most instances are feasible
    true = {k: rng.choice([s for s in seats if allowed[k] >> s & 1]) for k in cards}
    sizes = [0] * 6
    for s in true.values():
        sizes[s] += 1
    needs = []
    used = set()
    for _ in range(rng.randint(0, 4)):
        seat = rng.choice(seats)
        st = set_of(rng.choice(cards))
        if (seat, st) in used:
            continue
        pool = [k for k in cards if set_of(k) == st]
        sub = tuple(sorted(rng.sample(pool, rng.randint(1, len(pool)))))
        used.add((seat, st))
        needs.append(AtLeastOne(seat, sub))
    c = Constraints(None, 0, tuple(sizes), tuple(allowed), tuple(needs), (None,) * 54, (True,) * 54)
    bt, bm = brute(c)
    t, m = marginals(c)
    assert count(c) == bt == t, (trial, bt, t)
    if bt:
        nonzero += 1
        for k in cards:
            assert {s: v for s, v in m.get(k, {}).items() if v} == bm[k], (trial, k)
print(f"brute force: 400 positions ok ({nonzero} feasible)")

# 3. Real positions: support equals Layer 1's anchor masks; marginals sum to the count.
games = int(sys.argv[1]) if len(sys.argv) > 1 else 5
checked = 0
for g in range(games):
    actions = random_game(1000 + g, 2000 + g)
    for seat in (None, *SEATS):
        for d in knowledge(new_game(1000 + g), actions, seat):
            c = d.constraints
            total, m = marginals(c)
            assert total > 0
            for k in CARDS:
                if not c.allowed[k]:
                    continue
                support = sum(1 << s for s, v in m[k].items() if v)
                assert support == d.anchor[k], (g, seat, k, support, d.anchor[k])
                assert sum(m[k].values()) == total
            checked += 1
print(f"real positions: {checked} ok (support == Layer 1 at the anchor)")
