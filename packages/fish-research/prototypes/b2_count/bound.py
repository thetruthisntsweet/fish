from functools import lru_cache
from itertools import combinations_with_replacement as cwr

def slice_max(h):
    # max over m of #{u: 0<=u_i<=h_i, sum u = m}
    poly = [1]
    for hi in h:
        new = [0]*(len(poly)+hi)
        for i,c in enumerate(poly):
            if c:
                for k in range(hi+1): new[i+k]+=c
        poly = new
    return max(poly)

def best(seats, total_max):
    top = (0, None)
    for h in cwr(range(total_max+1), seats):
        if sum(h) <= total_max:
            v = slice_max(h)
            if v > top[0]: top = (v, h)
    return top

print("public, any sizes (6 seats, sum<=54):", best(6, 54))
print("seat view, full memory (5 seats of 9):", slice_max((9,)*5))
print("seat view, any sizes (5 seats, sum<=54):", best(5, 54))
