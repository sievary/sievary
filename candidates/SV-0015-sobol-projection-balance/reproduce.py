import json
from scipy.stats import qmc

x = qmc.Sobol(d=3, scramble=False).random_base2(5)
cells = {(int(4 * row[0]), int(8 * row[2])) for row in x}
expected = 4 * 8
print("SIEVARY_RESULT", json.dumps({
    "bug_present": len(cells) != expected, "observed": str(len(cells)), "expected": str(expected),
    "detail": "Distinct occupied cells in the 4 × 8 partition of coordinates 0 and 2.",
}))
