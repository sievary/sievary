import json
import math
import numpy as np
from scipy import stats

k, excess = 40_000, 70
x = stats.CensoredData(uncensored=np.ones(k + excess), right=np.full(k - excess, 2.0))
y = stats.CensoredData(uncensored=np.ones(k - excess), right=np.full(k + excess, 2.0))

observed = float(stats.logrank(x, y).statistic)
# One event time: 80000 events among 160000 at risk, 80000 of them in x.
# O - E = 70 and V = 40000 * (1/2) * (80000/159999) = 40000**2/159999.
expected = 7 * math.sqrt(159999) / 4000
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": repr(observed), "expected": repr(expected),
    "detail": 'All 80000 events occur at time 1 among 160000 subjects at risk, 80000 of them in x. O - E = 40070 - 40000 = 70 and the hypergeometric variance is 40000*(1/2)*(80000/159999) = 40000**2/159999, so Z = 70/sqrt(V) = 7*sqrt(159999)/4000.',
}))
