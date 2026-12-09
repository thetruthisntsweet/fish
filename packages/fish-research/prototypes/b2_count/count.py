"""Prototype: exact count of consistent deals and exact card marginals (B2 as a count).

Input is Layer 1's own Constraints (fish_rules.deduce.history), so this counts the same deals
Layer 1 reasons about. Cards are taken set by set; within a set, a bit mask records which
AtLeastOne seats of that set have received one of their cards, and at the end of the set only
states with every bit set survive (then the mask resets).

State key: used counts per seat in 6 bits each (36 bits), mask in the bits above.
Counts are exact Python integers.
"""

from fish_rules.cards import CARDS, SEATS, set_of
from fish_rules.deduce.history import Constraints

_BITS = 6
_MASK_SHIFT = _BITS * 6


def _plan(c: Constraints):
    """Cards to place, grouped by set, with the AtLeastOne bit each (card, seat) sets."""
    sizes = list(c.sizes)
    fixed: dict[int, int] = {}
    free_by_set: dict[int, list[int]] = {}
    for card in CARDS:
        m = c.allowed[card]
        if not m:
            continue
        if m & (m - 1) == 0:  # one possible seat: known, place it outright
            seat = m.bit_length() - 1
            fixed[card] = seat
            sizes[seat] -= 1
        else:
            free_by_set.setdefault(set_of(card), []).append(card)
    needs_by_set: dict[int, list] = {}
    for need in c.at_least_one:
        needs_by_set.setdefault(set_of(need.cards[0]), []).append(need)
    steps = []  # per set: (cards, bit[(card, seat)], full_mask)
    for s in sorted(set(free_by_set) | set(needs_by_set)):
        cards = free_by_set.get(s, [])
        bit: dict[tuple[int, int], int] = {}
        full = 0
        satisfied_by_fixed = 0
        for i, need in enumerate(needs_by_set.get(s, [])):
            b = 1 << i
            full |= b
            if any(fixed.get(card) == need.seat for card in need.cards):
                satisfied_by_fixed |= b
            for card in need.cards:
                bit[(card, need.seat)] = b
        steps.append((cards, bit, full, satisfied_by_fixed))
    return sizes, fixed, steps


def _transitions(card, allowed, bit, sizes):
    out = []
    for seat in SEATS:
        if allowed >> seat & 1 and sizes[seat] > 0:
            out.append((seat, 1 << (_BITS * seat), bit.get((card, seat), 0) << _MASK_SHIFT))
    return out


def _advance(states, card, allowed, bit, sizes):
    nxt: dict[int, int] = {}
    trans = _transitions(card, allowed, bit, sizes)
    for key, n in states.items():
        for seat, inc, b in trans:
            if (key >> (_BITS * seat)) & 63 < sizes[seat]:
                k = (key + inc) | b
                nxt[k] = nxt.get(k, 0) + n
    return nxt


def _close(states, full, pre):
    """End of a set: keep states whose mask (with bits the fixed cards already set) is full."""
    out: dict[int, int] = {}
    low = (1 << _MASK_SHIFT) - 1
    for key, n in states.items():
        if ((key >> _MASK_SHIFT) | pre) & full == full:
            k = key & low
            out[k] = out.get(k, 0) + n
    return out


def count(c: Constraints) -> int:
    """The number of deals at the anchor that fit c."""
    sizes, _, steps = _plan(c)
    if any(x < 0 for x in sizes):
        return 0
    states = {0: 1}
    for cards, bit, full, pre in steps:
        for card in cards:
            states = _advance(states, card, c.allowed[card], bit, sizes)
        states = _close(states, full, pre)
    target = sum(sz << (_BITS * s) for s, sz in enumerate(sizes))
    return states.get(target, 0)


def marginals(c: Constraints):
    """(count, {card: {seat: number of fitting deals with card at seat}}) for the anchor."""
    sizes, fixed, steps = _plan(c)
    target = sum(sz << (_BITS * s) for s, sz in enumerate(sizes))
    # Forward, keeping the state dict before every card and before every close.
    forward = []  # list of per-set lists of dicts: [before card 0, before card 1, ..., before close]
    states = {0: 1}
    for cards, bit, full, pre in steps:
        layers = [states]
        for card in cards:
            states = _advance(states, card, c.allowed[card], bit, sizes)
            layers.append(states)
        forward.append(layers)
        states = _close(states, full, pre)
    total = states.get(target, 0)
    result: dict[int, dict[int, int]] = {card: {seat: total} for card, seat in fixed.items()}
    if total == 0:
        return 0, result
    # Backward: back[key] = completions from this state to the target.
    low = (1 << _MASK_SHIFT) - 1
    after_close = {target: 1}  # completions after the last set, keyed by mask-free state
    for (cards, bit, full, pre), layers in zip(reversed(steps), reversed(forward)):
        # Before close: a state with full mask maps to after_close of its low bits.
        def back_close(key, after_close=after_close, full=full, pre=pre):
            if ((key >> _MASK_SHIFT) | pre) & full != full:
                return 0
            return after_close.get(key & low, 0)

        back = {key: back_close(key) for key in layers[-1]}
        for j in range(len(cards) - 1, -1, -1):
            card = cards[j]
            trans = _transitions(card, c.allowed[card], bit, sizes)
            prev = layers[j]
            new_back: dict[int, int] = {}
            per_seat = {seat: 0 for seat, _, _ in trans}
            for key, n in prev.items():
                acc = 0
                for seat, inc, b in trans:
                    if (key >> (_BITS * seat)) & 63 < sizes[seat]:
                        v = back.get((key + inc) | b, 0)
                        if v:
                            acc += v
                            per_seat[seat] += n * v
                new_back[key] = acc
            result[card] = {s: v for s, v in per_seat.items() if v}
            back = new_back
        after_close = back
    return total, result
