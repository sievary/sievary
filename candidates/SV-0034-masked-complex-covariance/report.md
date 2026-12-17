### numpy.ma.cov: Returns zero variance for a varying imaginary signal

`numpy.ma.cov` returns zero variance for a varying, purely imaginary signal without masked values.

**Reproducer** (NumPy commit `61ae52f1aef6b3a4e2d62af9ea830cc24a7784bb`, Python 3.14)

```python
import warnings
import numpy as np

x = 1j * np.arange(3)
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    actual = np.ma.cov(x)

print("Actual:", actual)
print("Expected:", np.cov(x))
for warning in caught:
    print(warning.category.__name__)
```

Output:
```
Actual: 0.0
Expected: (1+0j)
ComplexWarning
```

**Expected:** `(1+0j)`. The squared magnitudes of the centered observations sum to 2, and the default sample divisor is 2.

**Why this is a bug:** The docstring says, “Except for the handling of missing data this function does the same as `numpy.cov`.” [Source](https://github.com/numpy/numpy/blob/61ae52f1aef6b3a4e2d62af9ea830cc24a7784bb/numpy/ma/extras.py#L1728-L1729)

**Impact:** Wrong covariance with a `ComplexWarning`. Users analyzing complex signals get estimates based only on the real components. The bug is present in NumPy 2.5.5.

**Cause:** `_covhelper` discards the imaginary components by converting `x` and `y` to `float`. [Conversion of `x`](https://github.com/numpy/numpy/blob/61ae52f1aef6b3a4e2d62af9ea830cc24a7784bb/numpy/ma/extras.py#L1671) · [Conversion of `y`](https://github.com/numpy/numpy/blob/61ae52f1aef6b3a4e2d62af9ea830cc24a7784bb/numpy/ma/extras.py#L1697)

**Fix:** Preserve complex dtypes with at least `float64` precision. The tests cover unmasked `complex128` arrays in both `rowvar` orientations and separate `clongdouble` vectors for `x` and `y`. At the reproducer commit, the regression cases failed before the fix and passed afterward, and existing tests in `numpy/ma/tests/test_extras.py` still passed. Both diffs apply to main at `c8fa8d8b9a58d4286e5d6d8865da6011c46d45cf`.

The new dtype check can repeat the existing masked-element conversion `UserWarning` when a list containing `np.ma.masked` is passed as `x` or `y`.

<details><summary>Patch</summary>

```diff
--- a/numpy/ma/extras.py
+++ b/numpy/ma/extras.py
@@ -1668,7 +1668,13 @@
     coefficients.
 
     """
-    x = ma.array(x, ndmin=2, copy=True, dtype=float)
+    def cov_dtype(values):
+        # Keep the imaginary part, and the precision, of complex input.
+        if np.iscomplexobj(values):
+            return np.promote_types(np.asarray(values).dtype, np.float64)
+        return float
+
+    x = ma.array(x, ndmin=2, copy=True, dtype=cov_dtype(x))
     xmask = ma.getmaskarray(x)
     # Quick exit if we can't process masked data
     if not allow_masked and xmask.any():
@@ -1694,7 +1700,7 @@
             xnm_dtype = np.float32
         xnotmask = np.logical_not(xmask).astype(xnm_dtype)
     else:
-        y = array(y, copy=False, ndmin=2, dtype=float)
+        y = array(y, copy=False, ndmin=2, dtype=cov_dtype(y))
         ymask = ma.getmaskarray(y)
         if not allow_masked and ymask.any():
             raise ValueError("Cannot process masked data.")
diff --git a/numpy/ma/tests/test_extras.py b/numpy/ma/tests/test_extras.py
--- a/numpy/ma/tests/test_extras.py
+++ b/numpy/ma/tests/test_extras.py
@@ -1340,6 +1340,22 @@
             np.vstack((~mask, ~mask)),
         )
 
+    @pytest.mark.parametrize("func", [cov, corrcoef])
+    @pytest.mark.parametrize("rowvar", [True, False])
+    def test_complex_covariance(self, func, rowvar):
+        x = np.array([[0, 1, 2], [0, 1j, 2j]])
+        expected = [[1, -1j], [1j, 1]]
+        result = func(x if rowvar else x.T, rowvar=rowvar)
+        assert not np.ma.getmaskarray(result).any()
+        np.testing.assert_allclose(result.data, expected)
+
+    def test_complex_covariance_separate_inputs(self):
+        # The three adjacent values remain distinct in the input precision.
+        offset = 2.0 ** (np.finfo(np.clongdouble).nmant - 1)
+        values = offset + np.arange(3, dtype=np.clongdouble)
+        result = cov(1j * values, (1 + 1j) * values)
+        np.testing.assert_allclose(result, [[1, 1+1j], [1-1j, 2]])
+
     def test_1d_without_missing(self):
         # Test cov on 1D variable w/o missing values
         x = self._create_data()
```
</details>

**Related:** [#15601 discusses masked covariance with missing observations](https://github.com/numpy/numpy/issues/15601). [#26285 speeds up masked covariance](https://github.com/numpy/numpy/pull/26285).

<sub>Found with AI assistance (Sievary pipeline: Claude and Codex). Reproducer, reference values and patch were checked independently, and the report was reviewed by a person before posting.</sub>
