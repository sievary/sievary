from fractions import Fraction
import json
import math
import warnings
from scipy.spatial.distance import seuclidean

u, v, V = [math.ldexp(1.0, -512)], [0.0], [math.ldexp(1.0, -1024)]

# Documented formula sqrt(sum((u_i - v_i)**2 / V_i)) in exact rational arithmetic.
squared = sum((Fraction(x) - Fraction(y)) ** 2 / Fraction(var) for x, y, var in zip(u, v, V))
assert squared == 1
expected = math.sqrt(squared)

with warnings.catch_warnings():
    warnings.simplefilter("ignore", RuntimeWarning)
    observed = float(seuclidean(u, v, V))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected, "observed": repr(observed), "expected": repr(expected),
    "detail": "(2**-512)**2 / 2**-1024 is exactly 1 in rational arithmetic, so the distance is 1.",
}))
