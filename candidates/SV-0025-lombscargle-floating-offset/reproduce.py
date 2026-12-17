import json
import math
import numpy as np
from scipy.signal import lombscargle

t = np.arange(4, dtype=float)
y = np.array([1., 0., -1., 0.])
omega = np.array([np.pi / 2])
y = y + 2**30

observed = float(lombscargle(t, y, omega, floating_mean=True, normalize=True).item())
expected = 1.0
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": str(observed), "expected": str(expected),
    "detail": 'At phases 0, π/2, π and 3π/2 the cosine has values 1, 0, -1 and 0. A unit-amplitude cosine plus the fitted intercept has zero residual; the constant fit has positive residual. The explained fraction is one.',
}))
