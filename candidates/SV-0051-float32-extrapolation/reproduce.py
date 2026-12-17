import json
from fractions import Fraction
import numpy as np
import pandas as pd

h = 2.0**126
x = pd.Index([-3 * h, 2 * h, 3 * h], dtype="float32")
y = pd.Series([np.nan, 1.0, 2.0], index=x)

observed = float(y.interpolate(method="index", fill_value="extrapolate", limit_direction="both").iat[0])

# Exact line through the two observations, evaluated at the first coordinate.
(x0, y0), (x1, y1) = [(Fraction(float(x[i])), Fraction(float(y.iat[i]))) for i in (1, 2)]
expected = float(y0 + (y1 - y0) * (Fraction(float(x[0])) - x0) / (x1 - x0))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": repr(observed), "expected": repr(expected),
    "detail": 'Let h = 2**126. The observations (2h, 1) and (3h, 2) lie on y = 1 + (x - 2h)/h, which gives -4 at x = -3h.',
}))
