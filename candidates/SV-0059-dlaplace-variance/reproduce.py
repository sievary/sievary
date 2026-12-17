import json
import math
from decimal import Decimal, localcontext

from scipy.stats import dlaplace

shape = 355.0
observed = float(dlaplace.var(shape))
with localcontext() as ctx:
    ctx.prec = 100
    q = (-Decimal.from_float(shape)).exp()
    expected = float(2 * q / (1 - q)**2)

print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0),
    "observed": repr(observed), "expected": repr(expected),
    "detail": "The two-sided geometric PMF has mean zero and variance 2*q/(1-q)**2 for q=exp(-shape).",
}))
