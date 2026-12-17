### scipy.stats.randint.var: negative variance for integer bounds

`randint.var(0, 2**32)` returns a negative variance.

**Reproducer** (SciPy `9542bb9269102777b3498661380d3b7dc3ab591c`, Python 3.14, NumPy 2.6.0.dev0)

```python
import numpy as np
from scipy.stats import randint

cases = [
    ("0, 2**32", 0, 2**32, "", ""),
    ("-2**63, 2**63 - 1", -2**63, 2**63 - 1, "", ".3e"),
    ("2**63 - 10, 2**63", 2**63 - 10, 2**63, ".4f", ""),
    ("np.int32(0), np.int32(100000)", np.int32(0), np.int32(100000), ".2f", ""),
    ("np.int8(100), np.int8(116)", np.int8(100), np.int8(116), ".4f", ""),
]
print("randint.var arguments | Actual | Expected")
for args, low, high, actual_fmt, expected_fmt in cases:
    n = int(high) - int(low)
    actual = randint.var(low, high)
    expected = (n * n - 1) / 12
    print(f"{args} | {actual:{actual_fmt}} | {expected:{expected_fmt}}")
```

Output:
```
randint.var arguments | Actual | Expected
0, 2**32 | -0.08333333333333333 | 1.5372286728091292e+18
-2**63, 2**63 - 1 | 0.0 | 2.836e+37
2**63 - 10, 2**63 | -0.0833 | 8.25
np.int32(0), np.int32(100000) | 117505450.58 | 833333333.25
np.int8(100), np.int8(116) | -0.0833 | 21.25
```

**Expected:** `1.5372286728091292e+18` for the first call. The closed-form variance for `n` consecutive equally likely integers is `(n**2 - 1) / 12`.

**Why this is a bug:** `var` promises “the variance of the distribution,” and `randint` defines a discrete uniform distribution from `low` through `high - 1`. [Variance documentation](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_distn_infrastructure.py#L1426-L1441) · [Distribution definition](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_discrete_distns.py#L1190-L1199)

**Impact:** Silent wrong variance. The bug is present in SciPy 1.18.1, and the `np.int32` example above shows how the wrong result can look plausible because it is positive.

**Cause:** In `_stats`, subtracting the bounds or squaring the width can overflow before floating-point division. The bounds `2**63 - 10` and `2**63` become `int64` and `uint64`, and promotion to floating point rounds their difference to zero. The shared square also gives excess kurtosis `1.2` instead of `-1.2` for `(0, 2**32)`. [Implementation](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_discrete_distns.py#L1272-L1279)

**Fix:** Subtract as Python numbers and square the resulting width in `float64`, also correcting the shared excess kurtosis calculation. The regression covers Python integer bounds inferred as `int64`, mixed `int64`/`uint64` bounds, and NumPy `int32` and `int8` scalars. At `9542bb9269102777b3498661380d3b7dc3ab591c`, it fails before the fix and passes after it, and all 89 baseline tests in `scipy/stats/tests/test_discrete_distns.py` still pass. Both patches apply to checked main at `8eb5fdd42669e363b8c66ca89ef75a8235c13fe5`.

<details><summary>Patch</summary>

```diff
diff --git a/scipy/stats/_discrete_distns.py b/scipy/stats/_discrete_distns.py
index 32f01e3..5334f76 100644
--- a/scipy/stats/_discrete_distns.py
+++ b/scipy/stats/_discrete_distns.py
@@ -1272,7 +1272,9 @@ class randint_gen(rv_discrete):
     def _stats(self, low, high):
         m2, m1 = np.asarray(high), np.asarray(low)
         mu = (m2 + m1 - 1.0) / 2
-        d = m2 - m1
+        # Subtract as Python numbers: in the endpoints' dtype the width and
+        # its square can overflow or round. Square it as a float.
+        d = np.asarray(m2.astype(object) - m1.astype(object), dtype=np.float64)
         var = (d*d - 1) / 12.0
         g1 = 0.0
         g2 = -6.0/5.0 * (d*d + 1.0) / (d*d - 1.0)
diff --git a/scipy/stats/tests/test_discrete_distns.py b/scipy/stats/tests/test_discrete_distns.py
index 8ba8da8..f14b784 100644
--- a/scipy/stats/tests/test_discrete_distns.py
+++ b/scipy/stats/tests/test_discrete_distns.py
@@ -736,6 +736,15 @@ class TestPoissonBinomial:
 
 
 class TestRandInt:
+    def test_integer_endpoint_variance(self):
+        # The support width and its square used to overflow or round in
+        # the endpoints' dtype, giving negative or wrong variances.
+        assert_allclose(randint.var(0, 2**32), (2**64 - 1) / 12)
+        assert_allclose(randint.var(-2**63, 2**63 - 1), (2**128 - 1) / 12)
+        assert_equal(randint.var(2**63 - 10, 2**63), 8.25)
+        assert_equal(randint.var(np.int32(0), np.int32(100000)), 833333333.25)
+        assert_equal(randint.var(np.int8(100), np.int8(116)), 21.25)
+
     def test_gh19759(self):
         # test zero PMF values within the support reported by gh-19759
         a = -354
```
</details>

**Related:** The fourth-moment fix introduced the integer square that overflows here. [PR #2904](https://github.com/scipy/scipy/pull/2904)

<sub>Found with AI assistance (Sievary pipeline: Claude and Codex). Reproducer, reference values and patch were checked independently, and the report was reviewed by a person before posting.</sub>
