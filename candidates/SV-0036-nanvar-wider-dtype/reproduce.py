import json
import warnings
from fractions import Fraction

import numpy as np

a = np.array([-300, 300, np.nan], dtype=np.float16)
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    observed = float(np.nanvar(a, dtype=np.float64))

# Exact population variance of the non-NaN stored values.
kept = [Fraction(float(v)) for v in a.tolist() if v == v]
mean = sum(kept) / len(kept)
expected = float(sum((v - mean) ** 2 for v in kept) / len(kept))

print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": repr(observed), "expected": repr(expected),
    "detail": "Warnings raised: " + ("; ".join(sorted({str(w.message) for w in caught})) or "none"),
}))
