import json
import math
from decimal import Decimal, localcontext
from scipy.stats import dlaplace

a = 180.0

observed = float(dlaplace.stats(a, moments="k"))
# With q = exp(-a), the variance is 2q/(1-q)**2 and the fourth central moment is
# 2q(1+10q+q**2)/(1-q)**4, so the excess kurtosis is (1/q + 10 + q)/2 - 3 = 2 + cosh(a).
with localcontext() as ctx:
    ctx.prec = 60
    e = Decimal(a).exp()
    expected = float(2 + (e + 1 / e) / 2)
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": repr(observed), "expected": repr(expected),
    "detail": 'With q = exp(-a), the PMF tanh(a/2)*exp(-a|k|) has variance 2q/(1-q)**2 and fourth central moment 2q(1+10q+q**2)/(1-q)**4. Their ratio minus 3 is 2 + cosh(a), evaluated at a = 180 with 60-digit decimal arithmetic.',
}))
