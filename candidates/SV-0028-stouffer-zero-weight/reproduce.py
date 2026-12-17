import json
import math
from scipy.stats import combine_pvalues

pvalues = [0.0, 0.05]
weights = [0, 1]

observed = float(combine_pvalues(pvalues, method="stouffer", weights=weights).pvalue)
expected = pvalues[1]
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": str(observed), "expected": str(expected),
    "detail": 'For positive interior p-values in the zero-weight position, its term is always zero. Taking the endpoint limit leaves just the second test with unit weight. Applying the normal CDF to its inverse returns its original p-value.',
}))
