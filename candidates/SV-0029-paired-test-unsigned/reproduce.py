import json
import math
import numpy as np
from scipy.stats import ttest_rel

a = np.array([3, 5, 8], dtype=np.uint8)
b = np.array([4, 7, 11], dtype=np.uint8)

observed = float(ttest_rel(a, b).statistic)
expected = -2 * math.sqrt(3)
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": str(observed), "expected": str(expected),
    "detail": 'Subtract as integers to obtain -1, -2 and -3. The mean difference is -2, the sample standard deviation is 1, and the standard error is 1/√3. The paired t-statistic is -2√3.',
}))
