### scipy.stats.exponweib.sf: returns 1.0 near the median

`scipy.stats.exponweib.sf(0.001, 0.01, 10)` returns `1.0` instead of `0.4988127663727277`.

**Reproducer** (SciPy `9542bb9269102777b3498661380d3b7dc3ab591c`, Python 3.14)

```python
from decimal import Decimal, localcontext
from scipy import stats

x, a, c = 0.001, 0.01, 10
with localcontext() as ctx:
    ctx.prec = 80
    xd, ad = Decimal(x), Decimal(a)
    expected = 1 - (1 - (-(xd**c)).exp())**ad

print(stats.exponweib.sf(x, a, c))
print(float(expected))
```

Output:
```
1.0
0.4988127663727277
```

**Expected:** `0.4988127663727277`. The complement of the documented CDF was evaluated from the binary64 inputs in 80-digit decimal arithmetic and rounded to binary64.

**Why this is a bug:** SciPy defines `sf` as the “Survival function (1 - `cdf`) at x of the given RV.” The inputs satisfy the documented domain `x > 0`, `a > 0`, `c > 0`. [Survival function](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_distn_infrastructure.py#L2218) · [Exponentiated Weibull CDF and domain](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_continuous_distns.py#L2327-L2329)

**Impact:** Silent wrong result on valid input. Small `a` and very small `x**c` can distort survival estimates near the median. The submitted example also returns `1.0` on SciPy `1.18.1`.

**Cause:** In `_sf`, `-exp(-x**c)` rounds to `-1` before `_pow1pm1` uses it. The inverse path has the same cancellation when its complement rounds to `1` before `log`. [Source](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_continuous_distns.py#L2371-L2375)

**Fix:** Use `expm1` and `log1p` for small complements and work in log space where intermediates underflow. The added binary64 scalar cases cover `sf` near the median, small and underflowing `x**c`, and `isf` at the median and with an underflowing exponential. At `9542bb9269102777b3498661380d3b7dc3ab591c`, all 5 added cases fail with the test patch alone and pass with both patches. All 19 baseline cases in `scipy/stats/tests/test_distributions.py::TestExponWeib` still pass.

<details><summary>Patch</summary>

```diff
--- a/scipy/stats/_continuous_distns.py
+++ b/scipy/stats/_continuous_distns.py
@@ -2369,10 +2369,32 @@
         return (-sc.log1p(-q**(1.0/a)))**np.asarray(1.0/c)
 
     def _sf(self, x, a, c):
-        return -_pow1pm1(-np.exp(-x**c), a)
+        # sf = 1 - exp(a*L) with L = log(1 - exp(-x**c)).  Computing
+        # 1 - exp(-x**c) loses digits as x**c -> 0, so below log(2) take
+        # L = log(-expm1(-x**c)), and below 1e-16, where the two agree to
+        # double precision, L = c*log(x), which survives x**c underflowing.
+        def small(x, a, c, xc):
+            L = xpx.apply_where(xc < 1e-16, (x, c, xc),
+                                lambda x, c, xc: c*np.log(x),
+                                lambda x, c, xc: np.log(-sc.expm1(-xc)))
+            return -sc.expm1(a*L)
+
+        xc = x**c
+        return xpx.apply_where(
+            xc < np.log(2), (x, a, c, xc), small,
+            lambda x, a, c, xc: -_pow1pm1(-np.exp(-xc), a))
 
     def _isf(self, p, a, c):
-        return (-np.log(-_pow1pm1(-p, 1/a)))**(1/c)
+        # u = log(1 - exp(-x**c)).  Below u = -log(2), x**c is
+        # -log1p(-exp(u)), which keeps the digits that -log(1 - exp(u))
+        # loses; below u = -37 that is exp(u) to double precision, so
+        # x = exp(u/c), which survives exp(u) underflowing.
+        u = sc.log1p(-p) / a
+        xc = xpx.apply_where(
+            u < -np.log(2), (u, p, a),
+            lambda u, p, a: -sc.log1p(-np.exp(u)),
+            lambda u, p, a: -np.log(-_pow1pm1(-p, 1/a)))
+        return np.where(u < -37, np.exp(u/c), xc**(1/c))
 
 
 exponweib = exponweib_gen(a=0.0, name='exponweib')
--- a/scipy/stats/tests/test_distributions.py
+++ b/scipy/stats/tests/test_distributions.py
@@ -7710,7 +7710,10 @@
          (250, 2.5, 0.75, 1.2391389689773512e-27),
          (250, 0.03125, 0.75, 1.548923711221689e-29),
          (3, 0.03125, 3.0,  5.873527551689983e-14),
-         (2e80, 10.0, 0.02, 2.9449084156902135e-17)]
+         (2e80, 10.0, 0.02, 2.9449084156902135e-17),
+         (1e-3, 0.01, 10.0, 0.4988127663727277),
+         (1e-20, 0.1, 1.0, 0.99),
+         (1e-33, 0.01, 10.0, 0.9994988127663728)]
     )
     def test_sf(self, x, a, c, ref):
         sf = stats.exponweib.sf(x, a, c)
@@ -7739,7 +7742,9 @@
          (3e-16, 2.5, 0.75, 121.77966713102938),
          (1e-12, 1, 2, 5.256521769756932),
          (2e-13, 0.03125, 3, 2.953915059484589),
-         (5e-14, 10.0, 0.02, 7.57094886384687e+75)]
+         (5e-14, 10.0, 0.02, 7.57094886384687e+75),
+         (0.5, 0.01, 10.0, 0.0009765625),
+         (0.9995, 0.01, 10.0, 9.76562499998926e-34)]
     )
     def test_isf(self, p, a, c, ref):
         isf = stats.exponweib.isf(p, a, c)
```
</details>

**Related:** The survival and inverse-survival overrides were introduced to improve right-tail accuracy. [PR #18269](https://github.com/scipy/scipy/pull/18269)

<sub>Found with AI assistance (Sievary pipeline: Claude and Codex). Reproducer, reference values and patch were checked independently, and the report was reviewed by a person before posting.</sub>
