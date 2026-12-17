import json
from scipy.stats import expectile

values = [0., 2., 5., 9.]
weights = [0, 1, 2, 0]
observed = [float(expectile(values, alpha, weights=weights)) for alpha in (0., 1.)]
sample = [x for x, count in zip(values, weights) for _ in range(count)]
expected = [min(sample), max(sample)]
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected, "observed": str(observed), "expected": str(expected),
    "detail": f"Expanded sample: {sample}",
}))
