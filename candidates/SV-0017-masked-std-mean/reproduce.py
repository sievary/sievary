import json

import numpy as np

values = np.ma.array([100000000, 100000008, 0], dtype=np.float32,
                     mask=[False, False, True])
mean = values.mean(dtype=np.float64, keepdims=True)
observed = float(np.std(values, mean=mean))

expected = ((4**2 + 4**2) / 2)**0.5

print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": str(observed), "expected": str(expected), "detail": f'Supplied mean: {float(mean.item())}',
}))
