import json
import math
from scipy.stats import expectile

values = [0.0, 2.0**-1020]
alpha = 0.25

observed = float(expectile(values, alpha=alpha))
expected = alpha * values[1]
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": str(observed), "expected": str(expected),
    "detail": 'Let h be the upper observation and t the expectile between zero and h. With equal weights, α(h-t)=(1-α)t, so t=αh. All inputs and the output are exact powers of two.',
}))
