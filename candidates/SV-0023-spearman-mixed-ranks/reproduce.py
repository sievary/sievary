import json
import math
import numpy as np
from scipy.stats import spearmanrho

x = 1_700_000_000_000_000_000 + np.array([0, 64, 128, 256], dtype=np.int64)
y = np.array([1., 2., 3., 4.])

observed = float(spearmanrho(x, y).statistic)
expected = 1.0
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": str(observed), "expected": str(expected),
    "detail": 'Both samples have ranks [1, 2, 3, 4]. Their Pearson correlation is 1, so the Spearman coefficient is 1.',
}))
