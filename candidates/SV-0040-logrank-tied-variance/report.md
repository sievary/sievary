### scipy.stats.logrank: wrong statistic when many events share a time

When many events share a time in right-censored samples, `logrank` can return an incorrect statistic.

**Reproducer** (SciPy `9542bb9269102777b3498661380d3b7dc3ab591c`, Python 3.14)

```python
import math

import numpy as np
from scipy import stats

k, excess = 40_000, 70
x = stats.CensoredData(uncensored=np.ones(k + excess),
                       right=np.full(k - excess, 2.0))
y = stats.CensoredData(uncensored=np.ones(k - excess),
                       right=np.full(k + excess, 2.0))
variance = k**2 / (4*k - 1)
print("actual:", stats.logrank(x, y).statistic)
print("expected:", excess / math.sqrt(variance))
```

Output:
```
actual: 2.221598817558578
expected: 0.699997812496582
```

**Expected:** `0.699997812496582`. At the sole event time, the first sample has 40070 observed events and 40000 expected events, so its signed statistic is their difference divided by the square root of the hypergeometric variance `40000**2 / 159999`.

**Why this is a bug:** The docstring specifies $V_{i,j} = E_{i,j} \left(\frac{N_j-O_j}{N_j}\right)\left(\frac{N_j-N_{i,j}}{N_j-1}\right)$. Substituting the counts into the documented formulas gives the expected statistic above. [Variance formula](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_survival.py#L550-L553) · [Statistic formula](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_survival.py#L543-L544)

**Impact:** The error can silently affect large cohorts. Here the two-sided p-value drops from the expected 0.48 to 0.026, crossing the 0.05 threshold. The bug is present in SciPy 1.18.1.

**Cause:** The variance numerator multiplies four counts in `int64` and overflows before division. [Variance calculation](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_survival.py#L668-L669)

**Fix:** Compute the variance products in `float64`. The patch and regression test below apply to main commit `8eb5fdd42669e363b8c66ca89ef75a8235c13fe5`. The test checks the statistic and p-value for right-censored `CensoredData` inputs with `float64` times. It fails on main and passes with the fix, and the `TestLogRank` suite passes.

<details><summary>Patch</summary>

```diff
diff --git a/scipy/stats/_survival.py b/scipy/stats/_survival.py
index cd6fbf3..474d8cb 100644
--- a/scipy/stats/_survival.py
+++ b/scipy/stats/_survival.py
@@ -664,9 +664,11 @@ def logrank(
     # Subtract from the combined number at risk to get number at risk in Y
     at_risk_y = at_risk_xy - at_risk_x
 
-    # Compute the variance.
-    num = at_risk_x * at_risk_y * deaths_xy * (at_risk_xy - deaths_xy)
-    den = at_risk_xy**2 * (at_risk_xy - 1)
+    # Compute the variance in floating point to avoid integer overflow
+    # in the intermediate products of the counts.
+    num = (np.multiply(at_risk_x, at_risk_y, dtype=np.float64)
+           * deaths_xy * (at_risk_xy - deaths_xy))
+    den = np.square(at_risk_xy, dtype=np.float64) * (at_risk_xy - 1)
     # Note: when `at_risk_xy == 1`, we would have `at_risk_xy - 1 == 0` in the
     # numerator and denominator. Simplifying the fraction symbolically, we
     # would always find the overall quotient to be zero, so don't compute it.
diff --git a/scipy/stats/tests/test_survival.py b/scipy/stats/tests/test_survival.py
index 6ee57af..9841d28 100644
--- a/scipy/stats/tests/test_survival.py
+++ b/scipy/stats/tests/test_survival.py
@@ -1,3 +1,5 @@
+import math
+
 import pytest
 import numpy as np
 from numpy.testing import assert_equal, assert_allclose
@@ -461,6 +463,21 @@ class TestLogRank:
             assert_allclose(res.statistic**2, statistic, atol=1e-10)
             assert_allclose(res.pvalue, pvalue[i], atol=1e-10)
 
+    def test_log_rank_large_tie(self):
+        k, excess = 40_000, 70
+        x = stats.CensoredData(uncensored=np.ones(k + excess),
+                               right=np.full(k - excess, 2.0))
+        y = stats.CensoredData(uncensored=np.ones(k - excess),
+                               right=np.full(k + excess, 2.0))
+
+        # At the only event time, 2k events occur among 4k subjects, of
+        # whom 2k are in X. The hypergeometric variance is k**2 / (4k - 1).
+        variance = k**2 / (4*k - 1)
+        z = excess / math.sqrt(variance)
+        res = stats.logrank(x, y)
+        assert_allclose(res.statistic, z, rtol=1e-12)
+        assert_allclose(res.pvalue, math.erfc(z / math.sqrt(2)), rtol=1e-12)
+
     def test_raises(self):
         sample = stats.CensoredData([1, 2])
 
```
</details>

**Related:** none found (searched 2026-12-05)

<sub>Found with AI assistance (Sievary pipeline: Claude and Codex). Reproducer, reference values and patch were checked independently, and the report was reviewed by a person before posting.</sub>
