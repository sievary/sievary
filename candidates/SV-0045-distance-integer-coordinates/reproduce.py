import json
import math
from scipy.stats import wasserstein_distance

epoch = 1_700_000_000_000_000_000    # a nanosecond timestamp; fits in int64
u, v = [epoch], [epoch + 1]

observed = float(wasserstein_distance(u, v))
# Each distribution is a single unit point mass, so all the mass moves
# from epoch to epoch + 1: the distance is |(epoch + 1) - epoch| = 1.
expected = float(abs(v[0] - u[0]))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": repr(observed), "expected": repr(expected),
    "detail": 'Both distributions are unit point masses, at the integers 1700000000000000000 and 1700000000000000001. The only transport plan moves all the mass by their exact integer difference, 1.',
}))
