import json

import numpy as np

observed = float(np.cov([1., 3.], aweights=[1e-200, 1e-200]))

from statistics import variance

expected = float(variance([1., 3.]))

print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": str(observed), "expected": str(expected), "detail": f'Equal unit-weight control: {float(np.cov([1., 3.], aweights=[1., 1.]))}',
}))
