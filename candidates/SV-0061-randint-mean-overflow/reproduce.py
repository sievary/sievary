from fractions import Fraction
import json
from scipy.stats import randint

def exact_mean(low, high):  # mean of the integers low, ..., high - 1, equally likely
    return Fraction(low + high - 1, 2)

# Check the closed form against direct enumeration for small supports.
for low in range(-8, 8):
    for high in range(low + 1, low + 9):
        assert Fraction(sum(range(low, high)), high - low) == exact_mean(low, high)

low, high = 2**62, 2**62 + 10
expected = float(exact_mean(low, high))  # correctly rounded
observed = float(randint.mean(low, high))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected, "observed": repr(observed), "expected": repr(expected),
    "detail": "Closed form (low + high - 1)/2, checked against exact enumeration for small supports.",
}))
