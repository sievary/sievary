# Usage: PYTHON -I sweep_moments.py (- | PATCHED_discrete_distns.py) SEED
# '-' checks the installed SciPy; a file path swaps in that file's randint._stats first. Lead, 2026-12-05.
# Patch randint._stats from a source file, then compare mean and var with exact arithmetic over random dtype pairs.
import random, sys, warnings
from fractions import Fraction
import numpy as np, scipy.stats as st, scipy.stats._discrete_distns as dd
if sys.argv[1] != "-":
    src = open(sys.argv[1]).read(); a = src.index("    def _stats(self, low, high):"); b = src.index("    def _rvs(", a)
    ns = {"np": np}; exec("class _T:\n" + src[a:b], ns); dd.randint_gen._stats = ns["_T"]._stats
warnings.simplefilter("ignore"); random.seed(int(sys.argv[2]))
types = [np.int8, np.int16, np.int32, np.int64, np.uint8, np.uint16, np.uint32, np.uint64, int]
def lim(t):
    if t is int: return (-2**63, 2**64 - 1)
    i = np.iinfo(t); return (int(i.min), int(i.max))
def draw(t):
    lo, hi = lim(t); r = random.random()
    if r < 0.3: return random.choice([lo, hi, lo + 1, hi - 1, 0, 1, -1 if lo < 0 else 0])
    if r < 0.6: return random.randint(max(lo, -2**40), min(hi, 2**40))
    return random.randint(lo, hi)
wrong = {"mean": 0, "var": 0}; total = 0; rows = []
for _ in range(6000):
    ta, tb = random.choice(types), random.choice(types); x, y = draw(ta), draw(tb)
    if x >= y: continue
    total += 1
    m, v = (float(z) for z in st.randint.stats(ta(x), tb(y), moments="mv"))
    tm, tv = float(Fraction(x + y - 1, 2)), float(Fraction((y - x)**2 - 1, 12))
    for k, got, truth in (("mean", m, tm), ("var", v, tv)):
        if not abs(got - truth) <= 1e-12 * abs(truth) + (1e-12 if truth == 0 else 0):
            wrong[k] += 1; rows.append(f"{k} {ta.__name__}({x}) {tb.__name__}({y}) got {got} truth {truth}")
print(f"{total} pairs; wrong mean {wrong['mean']}, wrong var {wrong['var']}"); print("\n".join(rows[:6]))
