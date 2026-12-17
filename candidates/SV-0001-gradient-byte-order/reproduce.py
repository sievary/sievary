import json
import numpy as np

x = np.array([0, 1, 2, 3], dtype=np.dtype("int64").newbyteorder("S"))
y = [0.0, 1.0, 2.0, 3.0]
observed = np.gradient(y, x).tolist()
expected = [1.0] * len(y)
native = np.gradient(y, x.astype("int64")).tolist()
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected, "observed": str(observed),
    "expected": str(expected), "detail": f"Native-coordinate control: {native}",
}))
