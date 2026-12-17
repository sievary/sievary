import json

import numpy as np

weights = np.array([2., 1., 1.])
observed = float(np.cov([0., 1., 3.], fweights=weights, aweights=weights))

import math
from fractions import Fraction

expected = float(Fraction(22, 13))

print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12),
    "observed": str(observed), "expected": str(expected), "detail": f'Caller-supplied weights after the call: {weights.tolist()}',
}))
