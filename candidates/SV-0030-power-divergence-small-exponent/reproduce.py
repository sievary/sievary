import json
import math
from scipy.stats import power_divergence

counts = [23, 17]
frequencies = [20, 20]
exponent = 2.0**-60

observed = float(power_divergence(counts, f_exp=frequencies, lambda_=exponent).statistic)
from decimal import Decimal, localcontext

with localcontext() as ctx:
    ctx.prec = 100
    lam = Decimal.from_float(exponent)
    terms = []
    for count, frequency in zip(counts, frequencies):
        log_ratio = (Decimal(count) / frequency).ln()
        terms.append(2 * count * ((lam * log_ratio).exp() - 1) / (lam * (lam + 1)))
    expected = float(sum(terms))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": str(observed), "expected": str(expected),
    "detail": 'For exponent λ, each count O contributes 2*O*((O/E)**λ - 1)/(λ*(1 + λ)). Evaluating both contributions with 100 decimal digits preserves their difference from zero.',
}))
