import json
import math
from decimal import Decimal, localcontext
import numpy as np
from scipy.stats import circvar

low = 2.0**52
high = low + 8                       # one full angle is 8 units
x = low + np.array([2.0, 4.0])       # exactly 2**52 + 2 and 2**52 + 4

observed = float(circvar(x, high=high, low=low))
# The phases are 2/8 and 4/8 of a turn, a quarter turn apart, so the mean
# resultant length is cos(pi/4) = sqrt(1/2) and the circular variance is 1 - sqrt(1/2).
with localcontext() as ctx:
    ctx.prec = 40
    expected = float(1 - Decimal("0.5").sqrt())
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": repr(observed), "expected": repr(expected),
    "detail": 'With a full angle of 8 units, the observations 2**52 + 2 and 2**52 + 4 lie a quarter turn apart. The mean of two unit vectors a quarter turn apart has length sqrt(1/2), so the circular variance is 1 - sqrt(1/2).',
}))
