import json

import numpy as np
from numpy.polynomial import Polynomial

bits = np.finfo(np.longdouble).nmant
base = np.longdouble(2)**57
roots = np.zeros(2, dtype=np.clongdouble)
roots.real = base, base + 4
with np.errstate(all="ignore"):
    observed = complex(Polynomial.fromroots(roots, domain=None)(base + 2))

# Monic polynomial with roots 2**57 and 2**57 + 4, evaluated at 2**57 + 2:
# (2**57 + 2 - 2**57) * (2**57 + 2 - 2**57 - 4), exact integer arithmetic.
expected = complex((2**57 + 2 - 2**57) * (2**57 + 2 - (2**57 + 4)))

print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": repr(observed), "expected": repr(expected),
    "detail": f"longdouble fraction bits: {bits} (the example needs at least 56)",
}))
