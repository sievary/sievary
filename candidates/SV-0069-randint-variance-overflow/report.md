### scipy.stats.randint.var: Integer overflow produces a negative variance

`randint.var(0, 2**32)` returns a negative variance.

**Reproducer** (SciPy commit `9542bb9269102777b3498661380d3b7dc3ab591c`, Python 3.14)

```python
from scipy import stats

low, high = 0, 2**32
n = high - low
print("Actual", stats.randint.var(low, high))
print("Expected", (n**2 - 1) / 12)
```

Output:
```
Actual -0.08333333333333333
Expected 1.5372286728091292e+18
```

**Expected:** `1.5372286728091292e+18`. The discrete uniform variance is `(n**2 - 1) / 12` for `n = high - low`, with the numerator computed exactly before division rounds the result to binary64.

**Why this is a bug:** `var` promises the “Variance of the distribution.” The documented uniform distribution on the integers from `low` through `high - 1` has positive variance for these bounds. [Variance docstring](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_distn_infrastructure.py#L1426) · [Distribution definition](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_discrete_distns.py#L1194-L1199)

**Impact:** Silent wrong result for wide integer ranges. At a width of `10**10`, callers get a positive variance about 13 times too small. The bug is present in SciPy 1.18.1.

**Cause:** `randint_gen._stats` squares `high - low` in `int64` for these inputs, so the product wraps to zero before division. [Source](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_discrete_distns.py#L1273-L1276)

**Fix:** Recover the width for integer dtypes other than `uint64` using `int64` subtraction and a `uint64` cast, then square in `float64`. Patch and regression test below. The test checks variance and excess kurtosis for Python `int`, NumPy `int32`, and NumPy `int8` scalar bounds. On `9542bb9269102777b3498661380d3b7dc3ab591c`, 6 regression cases failed before the fix and all 7 passed after it. All 3 baseline tests in `scipy/stats/tests/test_distributions.py::TestRandInt` still passed.

<details><summary>Patch</summary>

```diff
--- a/scipy/stats/_discrete_distns.py
+++ b/scipy/stats/_discrete_distns.py
@@ -1272,7 +1272,16 @@
     def _stats(self, low, high):
         m2, m1 = np.asarray(high), np.asarray(low)
         mu = (m2 + m1 - 1.0) / 2
-        d = m2 - m1
+        if (m2.dtype.kind in 'iu' and m1.dtype.kind in 'iu'
+                and np.uint64 not in (m2.dtype, m1.dtype)):
+            # high - low can overflow a narrow integer type. Both bounds fit
+            # in int64, where the difference wraps at most once, modulo
+            # 2**64, so its uint64 reading is exact.
+            d = (m2.astype(np.int64) - m1.astype(np.int64)).astype(np.uint64)
+        else:
+            d = m2 - m1
+        # (high - low)**2 overflows int64 once high - low exceeds about 3e9.
+        d = np.asarray(d, dtype=np.float64)
         var = (d*d - 1) / 12.0
         g1 = 0.0
         g2 = -6.0/5.0 * (d*d + 1.0) / (d*d - 1.0)
--- a/scipy/stats/tests/test_distributions.py
+++ b/scipy/stats/tests/test_distributions.py
@@ -386,6 +386,16 @@
         vals = stats.randint.cdf(x, 5, 30)
         assert_array_almost_equal(vals, out, decimal=12)
 
+    @pytest.mark.parametrize("low, high", [
+        (0, 2**32), (-2**31, 2**31), (0, 10**10), (2**62, 2**62 + 10),
+        (-5*10**18, 5*10**18), (np.int32(-2*10**9), np.int32(2*10**9)),
+        (np.int8(-100), np.int8(100))])
+    def test_stats_large_range(self, low, high):
+        d = int(high) - int(low)
+        var, kurt = stats.randint.stats(low, high, moments='vk')
+        assert_allclose(var, (d*d - 1) / 12, rtol=1e-15)
+        assert_allclose(kurt, -1.2 * (d*d + 1) / (d*d - 1), rtol=1e-15)
+
 
 class TestBinom:
     def setup_method(self):
```
</details>

**Related:** none found (2026-12-05).

<sub>Found with AI assistance (Sievary pipeline: Claude and Codex). Reproducer, reference values and patch were checked independently, and the report was reviewed by a person before posting.</sub>
