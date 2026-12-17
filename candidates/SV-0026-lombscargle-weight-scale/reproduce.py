import json
import math
import numpy as np
from scipy.signal import lombscargle

t = np.arange(4, dtype=float)
y = np.array([1., 0., -1., 0.])
omega = np.array([np.pi / 2])
weights = np.full(4, float(2**1023))

observed = float(lombscargle(t, y, omega, weights=weights, floating_mean=True, normalize=True).item())
expected = 1.0
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": str(observed), "expected": str(expected),
    "detail": 'Equal positive weights cancel in the ratio of residual sums of squares. The cosine matches all four samples at this frequency. The constant fit leaves positive residual, so the normalized power is one.',
}))
