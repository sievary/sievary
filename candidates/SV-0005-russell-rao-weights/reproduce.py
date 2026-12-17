import json
import numpy as np
from scipy.spatial.distance import russellrao

x = np.ones(4096, dtype=bool)
y = x.copy()
y[-1] = False
observed = float(russellrao(x, y, w=np.ones(len(x), dtype=np.float16)))
expected = sum(not (a and b) for a, b in zip(x.tolist(), y.tolist())) / len(x)
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected, "observed": str(observed), "expected": str(expected),
    "detail": "Uniform weights; only the final pair of features differs.",
}))
