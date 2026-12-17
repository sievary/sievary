import json

import numpy as np

exponents = [-700, -700, 700, 700]
bins = [[0., 2.**exponent] for exponent in exponents]
with np.errstate(over='ignore', under='ignore'):
    observed = np.histogramdd(np.zeros((1, 4)), bins=bins, density=True)[0].item()

expected = float(2**-sum(exponents))

print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": str(observed), "expected": str(expected), "detail": 'The explicitly supplied axis edges describe one bin.',
}))
