from fractions import Fraction
import json
import numpy as np
import xarray as xr

values, q = [1, 3], Fraction(1, 2)

def type7(sorted_values, q):  # Hyndman and Fan Type 7, exact; equal weights reduce to it
    h = (len(sorted_values) - 1) * q
    lo = int(h)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (h - lo) * (sorted_values[hi] - sorted_values[lo])

expected = float(type7(sorted(values), q))
data = xr.DataArray(values, dims="x")
weights = xr.DataArray(np.array([16, 16], dtype=np.uint8), dims="x")
observed = float(data.weighted(weights).quantile(float(q)).item())
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not (observed == expected), "observed": repr(observed), "expected": repr(expected),
    "detail": "Equal weights: the weighted Type 7 quantile is the unweighted Type 7 quantile, computed exactly.",
}))
