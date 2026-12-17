import json
import math
import numpy as np
from statsmodels.stats.multitest import multipletests

pvals, alpha = [0.002, float("nan"), 0.001], 0.05
reject = multipletests(np.array(pvals), alpha=alpha, method="holm")[0]
observed = [bool(r) for r in reject]

# Holm step-down over all m tests: reject in ascending order while p <= alpha / (m - rank).
# A missing p-value cannot meet any threshold, so it and everything after it stay unrejected.
m = len(pvals)
order = sorted(range(m), key=lambda i: (math.isnan(pvals[i]), pvals[i]))
expected = [False] * m
for rank, i in enumerate(order):
    if math.isnan(pvals[i]) or not pvals[i] <= alpha / (m - rank):
        break
    expected[i] = True
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": repr(observed), "expected": repr(expected),
    "detail": 'Holm with m = 3: 0.001 <= 0.05/3 and 0.002 <= 0.05/2 are rejected; the missing p-value meets no threshold, so its hypothesis is not rejected.',
}))
