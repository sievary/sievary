from fractions import Fraction
import json
import math
import xarray as xr

values, ddof = [Fraction(1), Fraction(2)], 3
n = len(values)
mean = sum(values) / n
ss = sum((v - mean) ** 2 for v in values)
expected = float(ss / (n - ddof)) if n - ddof > 0 else math.nan  # undefined when N - ddof <= 0
s = xr.DataArray([float(v) for v in values], dims="time")
observed = float(xr.cov(s, s, dim="time", ddof=ddof).item())
print("SIEVARY_RESULT", json.dumps({
    "bug_present": math.isnan(expected) != math.isnan(observed), "observed": repr(observed), "expected": repr(expected),
    "detail": "Exact centred sum of squares over N - ddof; NaN when N - ddof is not positive.",
}))
