from fractions import Fraction
import json
import math
from scipy.stats import wilcoxon
negative = [2, 9, 34, 39, 56, 60, 68, 98]
x = [-k if k in negative else k for k in range(1, 101)]
observed = float(wilcoxon(x, method="exact").pvalue)
cutoff = sum(negative)
ways = [1] + [0] * cutoff
for rank in range(1, 101):
    for k in range(cutoff, rank - 1, -1):
        ways[k] += ways[k - rank]
expected = float(Fraction(2 * sum(ways), 2 ** 100))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0),
    "observed": str(observed), "expected": str(expected), "detail": "Exact sign-assignment counts in both tails.",
}))
