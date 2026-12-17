import json
import math
import pandas as pd

left = pd.DataFrame({"a": [1, 2, 3, None], "b": [1, 2, 3, 4]})
right = pd.DataFrame({"a": [10, 20, None, 40], "b": [10, 20, 30, None]})
counts = [sum(pd.notna(x) and pd.notna(y) for x, y in zip(left[k], right[k])) for k in left]
result = left.corrwith(right, min_periods=3)
observed = float(result["a"])
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isnan(observed), "observed": str(observed), "expected": "nan",
    "detail": f"Complete rows per column: {counts}; three-row control: {result['b']}",
}))
