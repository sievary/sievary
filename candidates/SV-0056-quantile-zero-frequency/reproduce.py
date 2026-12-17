import json
import statistics
from statsmodels.stats.weightstats import DescrStatsW

levels = [1.0, 10.0, 20.0, 30.0, 100.0]
counts = [0, 2, 0, 2, 0]
observed = float(DescrStatsW(levels, weights=counts).quantile([0.5], return_pandas=False)[0])

# Case weights: replicate each level by its count, then take the median of the sample.
sample = [x for x, n in zip(levels, counts) for _ in range(n)]
expected = float(statistics.median(sample))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": repr(observed), "expected": repr(expected),
    "detail": 'Replicating each level by its frequency gives [10, 10, 30, 30], whose median is (10 + 30)/2 = 20; the zero-frequency level 20 contributes no observations.',
}))
