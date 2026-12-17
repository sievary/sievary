import json
import warnings
from fractions import Fraction

import numpy as np

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    observed = np.ma.cov(1j * np.arange(3)).item()

# Observations 0, i, 2i. Their mean is i, so the deviations are -i, 0, i.
# The sample variance is the sum of squared magnitudes over N - 1.
deviations = [(Fraction(0), Fraction(-1)), (Fraction(0), Fraction(0)), (Fraction(0), Fraction(1))]
expected = float(sum(re**2 + im**2 for re, im in deviations) / (len(deviations) - 1))

print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": repr(observed), "expected": repr(expected),
    "detail": "Warnings raised: " + (", ".join(sorted({w.category.__name__ for w in caught})) or "none"),
}))
