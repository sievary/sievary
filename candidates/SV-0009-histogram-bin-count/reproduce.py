from collections import Counter
import json
import numpy as np

values = [1, 2, 2, 3, 3, 4, 4]
bins = [1, 2, 3, 4]
observed = np.histogram(values, bins=bins)[0].tolist()
counts = Counter(values)
expected = [counts[k] for k in bins]
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected, "observed": str(observed),
    "expected": str(expected), "detail": "The proposed reference counts the four integer categories.",
}))
