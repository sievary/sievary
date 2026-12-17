from fractions import Fraction
from math import comb, prod
import json
import math
import numpy as np
from scipy.stats import betabinom

n, a, b = 10, np.int8(100), np.int8(100)

# Exact pmf on k = 0..n: C(n, k) (a)_k (b)_(n-k) / (a+b)_n with rising factorials.
def rising(x, count):
    return prod(x + i for i in range(count))

A, B = Fraction(int(a)), Fraction(int(b))
mass = [comb(n, k) * rising(A, k) * rising(B, n - k) / rising(A + B, n) for k in range(n + 1)]
mean = sum(k * w for k, w in enumerate(mass))
var = sum((k - mean) ** 2 * w for k, w in enumerate(mass))
assert sum(mass) == 1 and mean == 5 and var == Fraction(175, 67)
expected = (float(mean), float(var))

with np.errstate(all="ignore"):
    observed = tuple(float(x) for x in betabinom.stats(n, a, b))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not all(math.isclose(o, e, rel_tol=1e-12, abs_tol=0.0) for o, e in zip(observed, expected)),
    "observed": repr(observed), "expected": repr(expected),
    "detail": "Mean and variance from the exact rational pmf over k = 0..10: 5 and 175/67.",
}))
