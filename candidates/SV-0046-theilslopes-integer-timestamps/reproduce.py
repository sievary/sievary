from fractions import Fraction
from itertools import combinations
from statistics import median
import json
import numpy as np
from scipy.stats import theilslopes

ticks = np.arange(4, dtype=np.int64)
x = 2**53 + ticks
y = 7 * ticks

# Exact slopes between every pair of points, from Python integers.
xs, ys = [int(v) for v in x], [int(v) for v in y]
slopes = [Fraction(ys[j] - ys[i], xs[j] - xs[i]) for i, j in combinations(range(4), 2)]
expected = float(median(slopes))
observed = float(theilslopes(y, x).slope)
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected, "observed": repr(observed), "expected": repr(expected),
    "detail": "All six pairwise slopes are exactly 7 in rational arithmetic, so their median is 7.",
}))
