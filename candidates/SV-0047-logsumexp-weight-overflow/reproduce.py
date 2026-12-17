from decimal import Decimal, localcontext
import json
import math
import warnings
from scipy.special import logsumexp

a = [1001.0, 1000.0]
b = [1e-250, 1e250]

# Weighted sum of exponentials at 90 significant digits from the exact binary64 inputs.
with localcontext() as context:
    context.prec = 90
    total = sum(Decimal(w) * Decimal(x).exp() for x, w in zip(a, b))
    expected = float(total.ln())

with warnings.catch_warnings():
    warnings.simplefilter("ignore", RuntimeWarning)
    observed = float(logsumexp(a, b=b))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": repr(observed), "expected": repr(expected),
    "detail": "log(1e-250*exp(1001) + 1e250*exp(1000)) evaluated with 90-digit decimal arithmetic on the exact binary64 inputs.",
}))
