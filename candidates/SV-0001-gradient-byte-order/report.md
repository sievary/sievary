### numpy.gradient: Wrong slopes with non-native integer coordinates

`numpy.gradient` returns incorrect slopes for non-native `int64` and `uint64` coordinates.

**Reproducer** (NumPy `61ae52f1aef6b3a4e2d62af9ea830cc24a7784bb`, Python 3.14)

```python
import numpy as np

x = np.array([0, 1, 2, 3], dtype=np.dtype("int64").newbyteorder("S"))
f = [0., 1., 2., 3.]
print("Actual:", np.gradient(f, x).tolist())
print("From buffer:", np.gradient(f, np.frombuffer(x.tobytes(), dtype=x.dtype)).tolist())
print("Expected:", [1.0, 1.0, 1.0, 1.0])
```

Output:
```
Actual: [1.3877787807814457e-17, 1.3877787807814457e-17, 1.3877787807814457e-17, 1.3877787807814457e-17]
From buffer: [1.3877787807814457e-17, 1.3877787807814457e-17, 1.3877787807814457e-17, 1.3877787807814457e-17]
Expected: [1.0, 1.0, 1.0, 1.0]
```

**Expected:** Exactly `1.0` throughout. The endpoint secants and centered differences of `y = x` have unit slope. The submitted array example returned `1.0` throughout on NumPy 2.5.5.

**Why this is a bug:** The docstring accepts arrays that “specify the coordinates of the values along each dimension of F.” Changing byte order preserves those values. [Coordinate arguments](https://github.com/numpy/numpy/blob/61ae52f1aef6b3a4e2d62af9ea830cc24a7784bb/numpy/lib/_function_base_impl.py#L1026-L1037)

**Impact:** Finite, incorrect slopes without warning for callers reading coordinates from buffers in their original byte order.

**Cause:** `distances.view(np.uint64)` reads non-native bytes in native order, turning unit spacing into `2**56`. Non-native `timedelta64[ns]` coordinates also fail because `np.issubdtype(np.timedelta64, np.integer)` is true. [Integer-coordinate branch](https://github.com/numpy/numpy/blob/61ae52f1aef6b3a4e2d62af9ea830cc24a7784bb/numpy/lib/_function_base_impl.py#L1263-L1267)

**Fix:** Use the unsigned view for native byte order and cast non-native coordinates to `uint64`. At `61ae52f1aef6b3a4e2d62af9ea830cc24a7784bb`, both non-native `int64` and `uint64` regression cases failed before the fix and passed after it. All 1528 previously passing tests in `test_function_base.py` still passed. The hunks apply with offsets at the tested commit. The patch pair applies to checked main `c8fa8d8b9a58d4286e5d6d8865da6011c46d45cf`.

<details><summary>Patch</summary>

```diff
diff --git a/numpy/lib/_function_base_impl.py b/numpy/lib/_function_base_impl.py
index 893728c..94c1cf4 100644
--- a/numpy/lib/_function_base_impl.py
+++ b/numpy/lib/_function_base_impl.py
@@ -1264,7 +1264,7 @@ def gradient(f, *varargs, axis=None, edge_order=1):
                 # Differences of integers are exact modulo 2**64 in uint64,
                 # take the sign from a comparison in the original dtype since
                 # the true difference may need 65 bits.
-                if distances.dtype.itemsize == 8:
+                if distances.dtype.itemsize == 8 and distances.dtype.isnative:
                     u = distances.view(np.uint64)
                 else:
                     u = distances.astype(np.uint64)
diff --git a/numpy/lib/tests/test_function_base.py b/numpy/lib/tests/test_function_base.py
index b0a62b8..d0d59a0 100644
--- a/numpy/lib/tests/test_function_base.py
+++ b/numpy/lib/tests/test_function_base.py
@@ -1404,6 +1404,11 @@ def test_integer_spacing_precision(self):
 
         assert_array_equal(result, np.ones(4))
 
+    @pytest.mark.parametrize('dtype', [np.int64, np.uint64])
+    def test_integer_spacing_non_native(self, dtype):
+        x = np.arange(4).astype(np.dtype(dtype).newbyteorder('S'))
+        assert_array_equal(gradient([0., 1., 2., 3.], x), np.ones(4))
+
     def test_return_type(self):
         res = np.gradient(([1, 2], [2, 3]))
         assert type(res) is tuple
```
</details>

**Related:**

- Reported rounding of large integer coordinates in `gradient`. [#33173](https://github.com/numpy/numpy/issues/33173)
- The merged timestamp-precision fix introduced the view that causes this regression. [#33174](https://github.com/numpy/numpy/pull/33174)
- Closed unmerged timestamp-precision alternative whose casts also corrected these slopes. [#33255](https://github.com/numpy/numpy/pull/33255)

<sub>Found with AI assistance (Sievary pipeline: Claude and Codex). Reproducer, reference values and patch were checked independently, and the report was reviewed by a person before posting.</sub>
