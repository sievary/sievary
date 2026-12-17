from fractions import Fraction
import json
import numpy as np

edges = np.array([-100, 100], dtype=np.int8)
observed = float(np.histogram(edges, bins=edges, density=True)[0][0])
expected = float(Fraction(1, int(edges[1]) - int(edges[0])))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected, "observed": str(observed), "expected": str(expected),
    "detail": "One bin contains both samples. The density must integrate to one.",
}))
