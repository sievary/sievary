import json
import math
import warnings
import numpy as np
from scipy import stats
from statsmodels.stats.meta_analysis import combine_effects

effect, variance, nobs = [0.2, 0.5, 0.8], [0.04, 0.04, 0.04], 8
res = combine_effects(np.array(effect), np.array(variance), use_t=True)
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    res.summary_frame(use_t=True)
low, high = res.conf_int_samples(use_t=True, nobs=nobs)
observed = (float(low[0]), float(high[0]))

# Student t interval for the first study: effect +/- sqrt(variance) * t_{0.975, nobs - 1}.
half_width = math.sqrt(variance[0]) * float(stats.t.ppf(0.975, nobs - 1))
expected = (effect[0] - half_width, effect[0] + half_width)
matches = all(math.isclose(o, e, rel_tol=1e-12, abs_tol=0.0) for o, e in zip(observed, expected))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not matches,
    "observed": repr(observed), "expected": repr(expected),
    "detail": 'The first study interval should be 0.2 +/- 0.2 * t_{0.975, 7}, with t_{0.975, 7} = 2.3646...; the normal quantile 1.95996... gives the observed interval.',
}))
