import json

import numpy as np

component = np.finfo(np.float64).max
with np.errstate(over='ignore', under='ignore'):
    direction = np.sign(complex(component, component))
observed = [float(direction.real), float(direction.imag)]

import math

expected = [math.sqrt(0.5)] * 2

print("SIEVARY_RESULT", json.dumps({
    "bug_present": any(not math.isclose(got, want, rel_tol=1e-12) for got, want in zip(observed, expected)),
    "observed": str(observed), "expected": str(expected), "detail": 'The two finite components have equal magnitude.',
}))
