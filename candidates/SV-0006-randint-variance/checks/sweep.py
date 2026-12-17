# Compare scipy.stats.randint.var with exact arithmetic on random endpoints over every integer dtype pair.
# Usage: PYTHON -I sweep.py SEED  (prints "wrong N of M"; per-case results go to stderr). Lead, 2026-12-05.
import random, sys, warnings, numpy as np, scipy.stats as st
from fractions import Fraction
warnings.simplefilter("ignore")
random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
types = [np.int8, np.int16, np.int32, np.int64, np.uint8, np.uint16, np.uint32, np.uint64, int]
def lim(t):
    if t is int: return (-2**63, 2**64 - 1)
    i = np.iinfo(t); return (int(i.min), int(i.max))
def draw(t):
    lo, hi = lim(t); r = random.random()
    if r < 0.3: return random.choice([lo, hi, lo + 1, hi - 1, 0, 1, -1 if lo < 0 else 0])
    if r < 0.6: return random.randint(max(lo, -2**40), min(hi, 2**40))
    return random.randint(lo, hi)
wrong, total, rows = 0, 0, []
for _ in range(6000):
    ta, tb = random.choice(types), random.choice(types)
    a, b = draw(ta), draw(tb)
    if a >= b: continue
    lo, hi = ta(a), tb(b)
    try: v = float(st.randint.var(lo, hi))
    except Exception as e: v = float("nan")
    n = b - a; tv = float(Fraction(n * n - 1, 12))
    total += 1
    ok = abs(v - tv) <= 1e-12 * tv
    if not ok:
        wrong += 1; rows.append(f"{ta.__name__}({a}) {tb.__name__}({b}) got {v} truth {tv}")
    print("CASE", total, ok, file=sys.stderr)
print(f"wrong {wrong} of {total}"); print("\n".join(rows[:8]))
