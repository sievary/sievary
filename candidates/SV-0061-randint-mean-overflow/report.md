### scipy.stats.randint.mean: Negative mean for positive integer endpoints

`randint.mean(2**62, 2**62 + 10)` returns a negative mean for a distribution supported entirely on positive integers.

**Reproducer** (SciPy `9542bb9269102777b3498661380d3b7dc3ab591c`, Python 3.14)

```python
from fractions import Fraction
from scipy.stats import randint

low, high = 2**62, 2**62 + 10
print("Observed", randint.mean(low, high))
print("Expected", float(Fraction(low + high - 1, 2)))
```

Output:
```
Observed -4.611686018427388e+18
Expected 4.611686018427388e+18
```

**Expected:** `4.611686018427388e+18`. The exact mean is `(low + high - 1) / 2`, which is `2**62 + 4.5` and rounds to `2**62` in `float64`.

**Why this is a bug:** `randint` is uniform on the integers from `low` through `high - 1`, and `mean` returns “the mean of the distribution.” Every value in the example’s support is positive. [Distribution documentation](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_discrete_distns.py#L1190-L1199) · [Mean documentation](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_distn_infrastructure.py#L1400-L1418)

**Impact:** The endpoint sum can overflow without warning even when both endpoints fit their dtype. The bug is present in SciPy 1.18.1, where the same call returned `-4.611686018427388e+18` on the release wheel.

**Cause:** `randint_gen._stats` adds the endpoints before subtracting `1.0`. The sum can wrap in a fixed-width integer dtype or lose precision when mixed `int64` and `uint64` endpoints promote to floating point. [Endpoint sum](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_discrete_distns.py#L1272-L1274)

**Fix:** The patch computes the mean numerator with Python integer arithmetic and returns the mean as `float64`. The regression test checks the mean for Python integers, `np.int32` pairs, `np.int8` pairs, and mixed `np.int64`/`np.uint64` endpoints. At `9542bb9269102777b3498661380d3b7dc3ab591c`, all four cases failed before the fix and passed after it, and all 89 baseline passes in `scipy/stats/tests/test_discrete_distns.py` still passed. The fix and regression test diffs apply to main at `8eb5fdd42669e363b8c66ca89ef75a8235c13fe5`.

<details><summary>Patch</summary>

```diff
diff --git a/scipy/stats/_discrete_distns.py b/scipy/stats/_discrete_distns.py
index 32f01e3..5c0c4fc 100644
--- a/scipy/stats/_discrete_distns.py
+++ b/scipy/stats/_discrete_distns.py
@@ -1271,7 +1271,10 @@ class randint_gen(rv_discrete):
 
     def _stats(self, low, high):
         m2, m1 = np.asarray(high), np.asarray(low)
-        mu = (m2 + m1 - 1.0) / 2
+        # Add as Python numbers: the sum of the endpoints can overflow their
+        # dtype even when both endpoints fit.
+        mu = np.asarray((m2.astype(object) + m1.astype(object) - 1) / 2,
+                        dtype=np.float64)
         d = m2 - m1
         var = (d*d - 1) / 12.0
         g1 = 0.0
diff --git a/scipy/stats/tests/test_discrete_distns.py b/scipy/stats/tests/test_discrete_distns.py
index 8ba8da8..8666cd7 100644
--- a/scipy/stats/tests/test_discrete_distns.py
+++ b/scipy/stats/tests/test_discrete_distns.py
@@ -745,3 +745,13 @@ class TestRandInt:
         assert (res > 0).all()
         ref = 1 / (np.asarray(all_b_1, dtype=np.float64) - a)
         assert_allclose(res, ref)
+
+    @pytest.mark.parametrize("low, high, expected", [
+        (2**62, 2**62 + 10, 2.0**62),
+        (np.int32(2_000_000_000), np.int32(2_100_000_000), 2049999999.5),
+        (np.int8(100), np.int8(116), 107.5),
+        (np.int64(-2**63), np.uint64(2**63 + 3), 1.0),
+    ])
+    def test_integer_endpoint_mean(self, low, high, expected):
+        # low + high used to overflow or round in the endpoints' dtype.
+        assert_equal(randint.mean(low, high), expected)
```
</details>

**Related:** none found (2026-12-05).

<sub>Found with AI assistance (Sievary pipeline: Claude and Codex). Reproducer, reference values and patch were checked independently, and the report was reviewed by a person before posting.</sub>
