from fractions import Fraction
import json
from scipy import stats

low, high = 0, 2**32
n = high - low
expected = float(Fraction(n * n - 1, 12))  # variance of the discrete uniform on n points, exactly, then rounded
observed = float(stats.randint.var(low, high))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": repr(observed), "expected": repr(expected),
    "detail": "(n**2 - 1)/12 for n = high - low in exact integer arithmetic, rounded once to binary64.",
}))
