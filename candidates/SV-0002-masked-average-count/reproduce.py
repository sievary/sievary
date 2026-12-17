import json
import numpy as np

tile = np.full((256, 256), 0.5, dtype=np.float16)
mean, count = np.ma.average(tile, returned=True)
expected = 256 * 256
print("SIEVARY_RESULT", json.dumps({
    "bug_present": float(count) != expected, "observed": str(float(count)), "expected": str(expected),
    "detail": f"Mean={float(mean)}, count dtype={count.dtype}",
}))
