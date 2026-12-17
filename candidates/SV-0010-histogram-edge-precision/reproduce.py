import json
import numpy as np

values = np.array([1., 1. + 2e-16] * 10)
try:
    _, edges = np.histogram(values, bins=10)
except ValueError as error:
    if "Too many bins for data range" not in str(error):
        raise
    collapsed = 0
else:
    collapsed = sum(float(b) <= float(a) for a, b in zip(edges, edges[1:]))
expected = "no accepted zero-width bins"
observed = f"{collapsed} accepted zero-width bins" if collapsed else expected
print("SIEVARY_RESULT", json.dumps({
    "bug_present": collapsed > 0, "observed": observed, "expected": expected, "detail": "Checked adjacent edges.",
}))
