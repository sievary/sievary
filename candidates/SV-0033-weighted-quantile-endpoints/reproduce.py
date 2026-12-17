import json
from fractions import Fraction

import numpy as np

values = np.arange(4096)
weights = np.ones(4096)
q = np.float16(1)
observed = np.quantile(values, q, weights=weights, method="inverted_cdf").item()

# Smallest value whose weighted cumulative share reaches q (coverage condition),
# computed with exact rational arithmetic.
target = Fraction(float(q)) * int(weights.sum())
total = 0
for value, weight in zip(values.tolist(), weights.astype(int).tolist()):
    total += weight
    if total >= target:
        expected = value
        break

print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": repr(observed), "expected": repr(expected),
    "detail": "4096 unit weights, float16 probability 1. The cumulative share at 4094 is "
              "4095/4096, below the required 1.",
}))
