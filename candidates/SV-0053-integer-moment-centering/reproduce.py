import json
import math
from fractions import Fraction
import pandas as pd

ints = [2**62 + v for v in [1, 1, 2, 6, 10]]
s = pd.Series(ints)

observed = float(s.var())

# Exact sample variance (ddof=1) of the stored Python integers.
mean = Fraction(sum(ints), len(ints))
expected = float(sum((v - mean) ** 2 for v in ints) / (len(ints) - 1))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": repr(observed), "expected": repr(expected),
    "detail": 'Shifting by 2**62 leaves the variance unchanged: [1, 1, 2, 6, 10] has mean 4, squared deviations summing to 62, and sample variance 62/4 = 15.5.',
}))
