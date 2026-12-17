from fractions import Fraction
import json
import math
import dask.array as da
import numpy as np

rows = [[0, 3], [0, -3]]

def pearson(a, b):  # exact rational covariance and variances; the root is exact here
    ma, mb = Fraction(sum(a), len(a)), Fraction(sum(b), len(b))
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    va, vb = sum((x - ma) ** 2 for x in a), sum((y - mb) ** 2 for y in b)
    root = math.isqrt(va.numerator * vb.numerator)
    assert root * root == va.numerator * vb.numerator and va.denominator == vb.denominator
    return cov / Fraction(root, va.denominator)

expected = max(-1.0, min(1.0, float(pearson(*rows))))  # the documented clip to [-1, 1]
x = da.from_array(np.array(rows, dtype=np.float64))
observed = float(da.corrcoef(x).compute()[0, 1])
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected, "observed": repr(observed), "expected": repr(expected),
    "detail": "Exact rational Pearson coefficient of [0, 3] and [0, -3], clipped to [-1, 1] as documented.",
}))
