from decimal import Decimal, getcontext
import json
from scipy import stats

x, a, c = 0.001, 0.01, 10.0

def survival(x, a, c):
    """1 - (1 - exp(-x**c))**a, the complement of the documented cdf, in 80-digit decimal arithmetic."""
    getcontext().prec = 80
    t = Decimal(x) ** Decimal(c)
    return float(1 - (1 - (-t).exp()) ** Decimal(a))

expected = survival(x, a, c)
observed = float(stats.exponweib.sf(x, a, c))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": abs(observed - expected) > 1e-13 * abs(expected),
    "observed": repr(observed), "expected": repr(expected),
    "detail": "Complement of the documented cdf (1 - exp(-x**c))**a in 80-digit decimal arithmetic.",
}))
