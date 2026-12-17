import json
import math
from scipy.spatial import geometric_slerp

start = end = [2.0, 0.0]

try:
    observed = repr(geometric_slerp(start, end, [0.0, 0.5, 1.0]).tolist())
    raised = False
except ValueError as exc:
    observed = f"ValueError({str(exc)!r})"
    raised = True
# Both endpoints have radius sqrt(2**2 + 0**2) = 2, so neither is on the unit circle.
assert math.hypot(*start) == math.hypot(*end) == 2.0
expected = "ValueError('start and end are not on a unit n-sphere')"
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not raised,
    "observed": observed, "expected": expected,
    "detail": 'Both endpoints are (2, 0), at radius 2 from the origin, so neither is on the unit circle and the documented ValueError applies.',
}))
