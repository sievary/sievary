import json
import math
import pandas as pd

x = pd.Series([2**60, 2**60 + 1, 2**60 + 2], dtype="int64")
y = pd.Series([1, 2, 3])
observed = float(x.corr(y, method="spearman"))
expected = 1.0
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=0, abs_tol=1e-14),
    "observed": str(observed), "expected": str(expected), "detail": "Both rank vectors are [1, 2, 3].",
}))
