### numpy.sign: incorrect sign for extreme finite complex inputs

`numpy.sign` can return the wrong direction or magnitude for finite complex inputs at the limits of their dtype.

**Reproducer** (NumPy commit `61ae52f1aef6b3a4e2d62af9ea830cc24a7784bb`, Python 3.14)

```python
from math import sqrt
import numpy as np

limits = np.finfo(np.float64)
for name in ('max', 'smallest_subnormal'):
    component = getattr(limits, name)
    direction = np.sign(complex(component, component))
    print(name, [float(direction.real), float(direction.imag)])
unit = sqrt(0.5)
print('expected for both:', [unit, unit])
```

Output:
```
max [0.0, 1.0]
smallest_subnormal [1.0, 1.0]
expected for both: [0.7071067811865476, 0.7071067811865476]
```

**Expected:** `[0.7071067811865476, 0.7071067811865476]` for both inputs, within floating-point rounding. Dividing equal positive components by their exact magnitude gives `sqrt(1/2)` per component.

**Why this is a bug:** “For complex inputs, the sign function returns `x / abs(x)`.” [NumPy documentation](https://numpy.org/doc/2.5/reference/generated/numpy.sign.html)

**Impact:** Wrong result at dtype limits. Code that uses complex sign as a phase factor can propagate the error. The maximum-value case emits an overflow warning by default and reproduces in NumPy 2.5.5.

**Cause:** The loop computes the magnitude with unscaled `hypot`. Overflow selects the infinite-magnitude branch, and rounding a subnormal magnitude distorts the division. [Complex sign loop](https://github.com/numpy/numpy/blob/61ae52f1aef6b3a4e2d62af9ea830cc24a7784bb/numpy/_core/src/umath/loops.c.src#L2395-L2419)

**Fix:** Scale extreme finite inputs by their largest absolute component before computing the magnitude. The regression test covers maximum and smallest subnormal component magnitudes for `complex64`, `complex128`, and `clongdouble`. At `61ae52f1aef6b3a4e2d62af9ea830cc24a7784bb`, all six cases failed with the test patch alone and passed with both patches. `test_umath.py` had no new failures. The patch pair applies to main at `c8fa8d8b9a58d4286e5d6d8865da6011c46d45cf`.

<details><summary>Patch</summary>

```diff
diff --git a/numpy/_core/src/umath/loops.c.src b/numpy/_core/src/umath/loops.c.src
index 6f3475c..6003d20 100644
--- a/numpy/_core/src/umath/loops.c.src
+++ b/numpy/_core/src/umath/loops.c.src
@@ -22,6 +22,7 @@
 
 #include "ufunc_object.h"
 
+#include <float.h>
 #include <string.h> /* for memchr */
 
 /*
@@ -2093,6 +2094,7 @@ HALF_ldexp_int64(char **args, npy_intp const *dimensions, npy_intp const *steps,
  * #c = f, , l#
  * #C = F, , L#
  * #SIMD = 1, 1, 0#
+ * #LIM = FLT, DBL, LDBL#
  */
 
 #if !@SIMD@
@@ -2395,8 +2397,19 @@ NPY_NO_EXPORT void
 @TYPE@_sign(char **args, npy_intp const *dimensions, npy_intp const *steps, void *NPY_UNUSED(func))
 {
     UNARY_LOOP {
-        const @ftype@ in_r = ((@ftype@ *)ip1)[0];
-        const @ftype@ in_i = ((@ftype@ *)ip1)[1];
+        @ftype@ in_r = ((@ftype@ *)ip1)[0];
+        @ftype@ in_i = ((@ftype@ *)ip1)[1];
+        if (npy_isfinite(in_r) && npy_isfinite(in_i)) {
+            const @ftype@ abs_r = npy_fabs@c@(in_r);
+            const @ftype@ abs_i = npy_fabs@c@(in_i);
+            const @ftype@ scale = abs_r > abs_i ? abs_r : abs_i;
+            if (NPY_UNLIKELY(scale > @LIM@_MAX / 2 ||
+                             (scale != 0 && scale < @LIM@_MIN))) {
+                /* Rescale before hypot can overflow or round to a subnormal. */
+                in_r /= scale;
+                in_i /= scale;
+            }
+        }
         const @ftype@ in_abs = npy_hypot@c@(in_r, in_i);
         if (NPY_UNLIKELY(npy_isnan(in_abs))) {
             ((@ftype@ *)op1)[0] = NPY_NAN@C@;
diff --git a/numpy/_core/tests/test_umath.py b/numpy/_core/tests/test_umath.py
index a87c36c..3f65730 100644
--- a/numpy/_core/tests/test_umath.py
+++ b/numpy/_core/tests/test_umath.py
@@ -3288,6 +3288,24 @@ def test_sign_complex(self):
             assert_(res is out)
             assert_equal(res, tgt)
 
+    @pytest.mark.parametrize("dtype", [np.complex64, np.complex128, np.clongdouble])
+    @pytest.mark.parametrize("limit", ["max", "smallest_subnormal"])
+    def test_sign_complex_finite_range(self, dtype, limit):
+        finfo = np.finfo(dtype)
+        value = getattr(finfo, limit)
+        samples = np.empty(4, dtype=dtype)
+        samples.real = [value, -value, value, -value]
+        samples.imag = [value, value, -value, -value]
+
+        unit = np.sqrt(finfo.dtype.type(0.5))
+        expected = np.empty_like(samples)
+        expected.real = [unit, -unit, unit, -unit]
+        expected.imag = [unit, unit, -unit, -unit]
+        with np.errstate(over='ignore', under='ignore'):
+            result = np.sign(samples)
+        assert_equal(result.dtype, expected.dtype)
+        assert_allclose(result, expected, rtol=2 * finfo.eps, atol=0)
+
     def test_sign_dtype_object(self):
         # In reference to github issue #6229
 
```
</details>

**Related:** The complex-sign definition change introduced this magnitude calculation. [PR #25441](https://github.com/numpy/numpy/pull/25441)

<sub>Found with AI assistance (Sievary pipeline: Claude and Codex). Reproducer, reference values and patch were checked independently, and the report was reviewed by a person before posting.</sub>
