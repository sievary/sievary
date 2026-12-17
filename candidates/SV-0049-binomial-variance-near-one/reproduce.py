from fractions import Fraction
from math import comb
import json
import math
import numpy as np
from scipy.stats import binom

n, p = 5, np.nextafter(1.0, 0.0)  # p = 1 - 2**-53

# Variance by enumerating the support with the exact rational value of p,
# checked against the closed form n*p*(1 - p).
P = Fraction(float(p))
mass = [comb(n, k) * P**k * (1 - P) ** (n - k) for k in range(n + 1)]
mean = sum(k * w for k, w in enumerate(mass))
variance = sum((k - mean) ** 2 * w for k, w in enumerate(mass))
assert sum(mass) == 1 and variance == n * P * (1 - P)
expected = float(variance)
observed = float(binom.var(n, p))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": repr(observed), "expected": repr(expected),
    "detail": "Exact enumeration over k = 0..5 with p = 1 - 2**-53; equals n*p*(1 - p) = 5*(1 - 2**-53)*2**-53.",
}))
