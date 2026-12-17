import json
import math
from decimal import Decimal, localcontext
from scipy.stats import boltzmann

rate, n = 1e-12, 4

observed = float(boltzmann.mean(rate, n))
# Sum k*w_k / sum w_k over the support k = 0..n-1, with w_k = exp(-rate*k)
# taken at the exact binary64 value of rate.
with localcontext() as ctx:
    ctx.prec = 100
    lam = Decimal(rate)
    weights = [(-k * lam).exp() for k in range(n)]
    expected = float(sum(k * w for k, w in enumerate(weights)) / sum(weights))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": repr(observed), "expected": repr(expected),
    "detail": 'The support is k = 0, 1, 2, 3 with PMF proportional to exp(-rate*k). The mean is sum(k*exp(-rate*k)) / sum(exp(-rate*k)), summed directly in 100-digit decimal arithmetic at rate = 1e-12; it must lie between 0 and 3.',
}))
