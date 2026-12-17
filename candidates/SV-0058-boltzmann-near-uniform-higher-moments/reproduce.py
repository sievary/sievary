import json
import math
from decimal import Decimal, localcontext

from scipy.stats import boltzmann

rate = 1e-12
observed = tuple(map(float, boltzmann.stats(rate, 4, moments="vsk")))
with localcontext() as ctx:
    ctx.prec = 100
    weights = [(-k * Decimal.from_float(rate)).exp() for k in range(4)]
    total = sum(weights)
    mean = sum(k * w for k, w in enumerate(weights)) / total
    v, s, k4 = [sum(w * (k - mean)**r for k, w in enumerate(weights)) / total
                for r in (2, 3, 4)]
    expected = tuple(map(float, (v, s / (v * v.sqrt()), k4 / v**2 - 3)))

print("SIEVARY_RESULT", json.dumps({
    "bug_present": any(not math.isclose(x, y, rel_tol=1e-12, abs_tol=0)
                       for x, y in zip(observed, expected)),
    "observed": repr(observed), "expected": repr(expected),
    "detail": "Normalized and centered the four documented PMF weights at 100 decimal digits.",
}))
