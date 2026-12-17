from fractions import Fraction
import json
import numpy as np
import xarray as xr

x, y = [0, 1], [20000, 20000]
# Trapezoidal rule with Python integers and an exact rational.
expected = float(sum(Fraction((x[i + 1] - x[i]) * (y[i] + y[i + 1]), 2) for i in range(len(x) - 1)))
da = xr.DataArray(np.array(y, dtype=np.int16), dims="x", coords={"x": x})
observed = float(da.integrate("x").item())
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected, "observed": repr(observed), "expected": repr(expected),
    "detail": "Trapezoidal rule (x1 - x0) * (y0 + y1) / 2 evaluated exactly.",
}))
