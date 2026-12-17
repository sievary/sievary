### pandas.Series.rolling: boxcar sum includes the current observation with `closed='left'`

A boxcar-weighted rolling sum returns `102.0` where the left-closed window gives `3.0`.

**Reproducer** (pandas `2e82c4ed4bdeec5ed13253a20421e25b8571955d`, Python 3.14, SciPy required)

```python
import pandas as pd

s = pd.Series([1.0, 2.0, 100.0, 4.0])
print("Actual:", s.rolling(2, win_type="boxcar", min_periods=1, closed="left").sum().iat[2])
print("Expected:", 3.0)
```

Output:
```
Actual: 102.0
Expected: 3.0
```

**Expected:** `3.0`. At label 2, `[0, 2)` contains 1 and 2, each with unit weight.

**Why this is a bug:** The docs say that `'left'` “uses the window [first, last)”. [Rolling documentation](https://github.com/pandas-dev/pandas/blob/2e82c4ed4bdeec5ed13253a20421e25b8571955d/pandas/core/window/rolling.py#L931-L938)

**Impact:** Silent wrong results for callers using weighted rolling with `closed='left'` to aggregate prior observations. Present in pandas 3.1.2.

**Cause:** `Window._apply` sizes and aligns weights using `window` and `center`, ignoring the endpoints that `FixedWindowIndexer` selects using `closed`. [Weighted implementation](https://github.com/pandas-dev/pandas/blob/2e82c4ed4bdeec5ed13253a20421e25b8571955d/pandas/core/window/rolling.py#L1200-L1218)

**Fix:** Mirror `FixedWindowIndexer` bounds, regenerating even non-boxcar weights at `window+1` for `'both'` and `max(window-1, 0)` for `'neither'`. Keep default `min_periods` at `window` as weight counts change, so `'neither'` yields all `NaN` by default. Empty weights bypass modulo indexing, preventing a floating-point exception in uncentered zero-width variance and standard deviation. Centered zero-width calls formerly raised a negative-dimensions `ValueError`, and uncentered `'both'` sums returned `NaN`. With default endpoints, patched zero-width sums return `NaN` and unweighted sums return `0.0`.

The regression covers finite `float64` Series with boxcar weights, each explicit `closed` mode, both `center` settings, and `sum`, `mean`, `var`, and `std`. At `2e82c4ed4bdeec5ed13253a20421e25b8571955d`, 24 cases failed before the fix, all 32 passed afterward, and all 286 existing tests in `pandas/tests/window/test_win_type.py` still passed. The patch pair applies to main at `6a5ad6da25e7e16bc928db2102b9c5a2bae21275`.

<details><summary>Patch</summary>

```diff
diff --git a/pandas/core/window/rolling.py b/pandas/core/window/rolling.py
index 4167d83..90b6a17 100644
--- a/pandas/core/window/rolling.py
+++ b/pandas/core/window/rolling.py
@@ -1196,35 +1196,45 @@ class Window(BaseWindow):
         -------
         y : type of input
         """
+        # Weight the positions FixedWindowIndexer selects: [start, end) around
+        # each label, after applying center and closed.
+        end = 1 + ((self.window - 1) // 2 if self.center or self.window == 0 else 0)
+        start = end - self.window
+        if self.closed in ["left", "both"]:
+            start -= 1
+        if self.closed in ["left", "neither"]:
+            end -= 1
+        offset = end - 1
         # "None" not callable  [misc]
         window = self._scipy_weight_generator(  # type: ignore[misc]
-            self.window, **kwargs
+            max(end - start, 0), **kwargs
         )
-        offset = (len(window) - 1) // 2 if self.center else 0
+        min_periods = self.window if self.min_periods is None else self.min_periods
 
         def homogeneous_func(values: np.ndarray):
             # calculation function
 
             if values.size == 0:
                 return values.copy()
+            if len(window) == 0:
+                # No observations (window=0, or window=1 with closed="neither").
+                # The weighted kernels index the weights modulo their length.
+                return np.full_like(values, np.nan)
 
             def calc(x):
-                additional_nans = np.full(offset, np.nan)
+                additional_nans = np.full(max(offset, 0), np.nan)
                 x = np.concatenate((x, additional_nans))
-                return func(
-                    x,
-                    window,
-                    self.min_periods if self.min_periods is not None else len(window),
-                )
+                return func(x, window, min_periods)
 
             with np.errstate(all="ignore"):
                 # Our weighted aggregations return memoryviews
                 result = np.asarray(calc(values))
 
-            if self.center:
-                result = self._center_window(result, offset)
-
-            return result
+            if offset < 0:
+                # The window ends before the label: shift results later.
+                result = np.concatenate((np.full(-offset, np.nan), result))
+                return result[: len(values)]
+            return self._center_window(result, offset)
 
         return self._apply_columnwise(homogeneous_func, name, numeric_only)[
             :: self.step
diff --git a/pandas/tests/window/test_win_type.py b/pandas/tests/window/test_win_type.py
index 91e69ad..5355817 100644
--- a/pandas/tests/window/test_win_type.py
+++ b/pandas/tests/window/test_win_type.py
@@ -666,3 +666,16 @@ def test_weighted_var_big_window_no_segfault(win_types, center):
     expected = pd.Series(np.nan)
 
     tm.assert_series_equal(result, expected)
+
+
+@pytest.mark.parametrize("closed", ["right", "left", "both", "neither"])
+@pytest.mark.parametrize("method", ["sum", "mean", "var", "std"])
+@pytest.mark.parametrize("center", [False, True])
+def test_weighted_window_endpoints(closed, method, center):
+    pytest.importorskip("scipy")
+    ser = pd.Series([1.0, 2.0, 100.0, 4.0, 8.0])
+    options = {"window": 2, "min_periods": 1, "closed": closed, "center": center}
+    kwargs = {"ddof": 0} if method in ("var", "std") else {}
+    result = getattr(ser.rolling(**options, win_type="boxcar"), method)(**kwargs)
+    expected = getattr(ser.rolling(**options), method)(**kwargs)
+    tm.assert_series_equal(result, expected)
```
</details>

**Related:** none found (2026-12-05)

<sub>Found with AI assistance (Sievary pipeline: Claude and Codex). Reproducer, reference values and patch were checked independently, and the report was reviewed by a person before posting.</sub>
