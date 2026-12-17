import json
import numpy as np

rng = np.random.Generator(np.random.MT19937(1234567890))
samples = rng.wald(mean=1e9, scale=2.25, size=1000)
observed = int((samples < 0).sum())
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != 0, "observed": str(observed), "expected": "0",
    "detail": "Count of negative samples in a fixed sequence.",
}))
