import json
import math
import numpy as np
from scipy.stats import chatterjeexi

x = 2**60 + np.array([256, 128, 64, 0], dtype=np.int64)
y = np.array([4, 3, 2, 1], dtype=np.int64)

observed = float(chatterjeexi(x, y).statistic)
ordered = [value for _, value in sorted(zip(x.tolist(), y.tolist()))]
rank = {value: i for i, value in enumerate(sorted(ordered), start=1)}
gaps = sum(abs(rank[a] - rank[b]) for a, b in zip(ordered, ordered[1:]))
expected = 1 - 3 * gaps / (len(x)**2 - 1)
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": str(observed), "expected": str(expected),
    "detail": 'In ascending timestamp order the measurement ranks are [1, 2, 3, 4]. Their successive absolute differences sum to 3. For four untied observations xi is 1 - 3*3/(4**2 - 1) = 2/5.',
}))
