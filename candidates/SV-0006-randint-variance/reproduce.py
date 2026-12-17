from fractions import Fraction
import json
from scipy.stats import randint

def exact_var(n):  # variance of n consecutive, equally likely integers
    return Fraction(n * n - 1, 12)

# Check the closed form against direct enumeration for small supports.
for n in range(1, 65):
    mean = Fraction(n - 1, 2)
    assert sum((k - mean) ** 2 for k in range(n)) / n == exact_var(n)

n = 2**32
expected = float(exact_var(n))
observed = float(randint.var(0, n))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected, "observed": repr(observed), "expected": repr(expected),
    "detail": "Closed form (n**2 - 1)/12, checked against exact enumeration for n up to 64.",
}))
