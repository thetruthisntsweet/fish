"""The same count as count.py, vectorised with NumPy in float64.

State: a dense array over the used count of each seat that can still receive cards, one array
per AtLeastOne mask value of the current set. Values are counts as floats (relative error about
1e-15), so marginals are exact up to rounding, with no sampling error.
"""

import numpy as np

from count import _plan


def _shift(a, axis):
    out = np.zeros_like(a)
    src = [slice(None)] * a.ndim
    dst = [slice(None)] * a.ndim
    src[axis] = slice(0, -1)
    dst[axis] = slice(1, None)
    out[tuple(dst)] = a[tuple(src)]
    return out


def _unshift(a, axis):
    out = np.zeros_like(a)
    src = [slice(None)] * a.ndim
    dst = [slice(None)] * a.ndim
    src[axis] = slice(1, None)
    dst[axis] = slice(0, -1)
    out[tuple(dst)] = a[tuple(src)]
    return out


def marginals_np(c):
    sizes, fixed, steps = _plan(c)
    seats = [s for s in range(6) if sizes[s] > 0]
    axis = {s: i for i, s in enumerate(seats)}
    shape = tuple(sizes[s] + 1 for s in seats)
    start = np.zeros(shape)
    start[(0,) * len(seats)] = 1.0
    target = tuple(sizes[s] for s in seats)

    def advance(layer, card, bit):
        out: dict[int, np.ndarray] = {}
        for mask, a in layer.items():
            for s in seats:
                if c.allowed[card] >> s & 1:
                    m = mask | bit.get((card, s), 0)
                    sh = _shift(a, axis[s])
                    out[m] = out[m] + sh if m in out else sh
        return out

    forward = []
    layer = {0: start}
    for cards, bit, full, pre in steps:
        layers = [layer]
        for card in cards:
            layer = advance(layer, card, bit)
            layers.append(layer)
        forward.append(layers)
        closed = None
        for mask, a in layer.items():
            if (mask | pre) & full == full:
                closed = a if closed is None else closed + a
        layer = {0: closed if closed is not None else np.zeros(shape)}
    total = float(layer[0][target])
    result = {card: {seat: 1.0} for card, seat in fixed.items()}
    if total == 0:
        return 0.0, result
    after = np.zeros(shape)
    after[target] = 1.0
    for (cards, bit, full, pre), layers in zip(reversed(steps), reversed(forward)):
        back = {mask: (after if (mask | pre) & full == full else np.zeros(shape)) for mask in layers[-1]}
        for j in range(len(cards) - 1, -1, -1):
            card = cards[j]
            prev = layers[j]
            new_back: dict[int, np.ndarray] = {}
            per = {}
            for mask, f in prev.items():
                acc = np.zeros(shape)
                for s in seats:
                    if c.allowed[card] >> s & 1:
                        m = mask | bit.get((card, s), 0)
                        if m in back:
                            b = _unshift(back[m], axis[s])
                            acc += b
                            per[s] = per.get(s, 0.0) + float((f * b).sum())
                new_back[mask] = acc
            result[card] = {s: v / total for s, v in per.items() if v > 0}
            back = new_back
        after = back[0]
    return total, result
