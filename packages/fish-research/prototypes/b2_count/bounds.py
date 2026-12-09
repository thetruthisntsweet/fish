# Largest number of hand-size states at one card: max over hand sizes h (sum <= 54)
# of the largest slice #{u : 0 <= u_i <= h_i, sum u = m}.
from functools import lru_cache

def slices(h):
    poly = [1]
    for x in h:
        new = [0] * (len(poly) + x)
        for i, c in enumerate(poly):
            for j in range(x + 1):
                new[i + j] += c
        poly = new
    return poly

def parts(n, k, maxp):
    if k == 0:
        if n == 0: yield ()
        return
    for p in range(min(n, maxp), -1, -1):
        for rest in parts(n - p, k - 1, p):
            yield (p,) + rest

def best(k, total_max, cap=None):
    top, arg = 0, None
    for n in range(total_max + 1):
        for h in parts(n, k, n if cap is None else cap):
            s = max(slices(h))
            if s > top: top, arg = s, h
    return top, arg

print("six seats, any sizes:", best(6, 54))
print("five seats, nine each:", max(slices((9,)*5)))
print("five seats, any sizes:", best(5, 54))
