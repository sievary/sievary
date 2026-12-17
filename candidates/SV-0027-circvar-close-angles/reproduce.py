import json
import math
from scipy.stats import circvar

angles = [0.0, 2e-9]

observed = float(circvar(angles))
expected = 2 * math.sin((angles[1] - angles[0]) / 4)**2
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": str(observed), "expected": str(expected),
    "detail": 'With angles 0 and 2δ, the mean unit vector has length cos(δ). Its circular variance equals 1 - cos(δ) = 2*sin(δ/2)**2.',
}))
