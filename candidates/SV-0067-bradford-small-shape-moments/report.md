### scipy.stats.bradford.stats: Excess kurtosis below its mathematical minimum

`scipy.stats.bradford.stats` returns an excess kurtosis below the mathematical minimum at `c = 0.001`.

**Reproducer** (SciPy commit `9542bb9269102777b3498661380d3b7dc3ab591c`, Python 3.14)

```python
from decimal import Decimal, localcontext
from scipy import stats

c = 0.001
with localcontext() as ctx:
    ctx.prec = 80
    shape = Decimal(c)
    normalizer = (1 + shape).ln()
    integral = normalizer
    raw = []
    for n in range(1, 5):
        integral = 1 / Decimal(n) - integral / shape
        raw.append(integral / normalizer)
    mean, second, third, fourth = raw
    variance = second - mean**2
    central_fourth = fourth - 4*mean*third + 6*mean**2*second - 3*mean**4
    expected = central_fourth / variance**2 - 3

print('Actual', stats.bradford.stats(c, moments='k'))
print('Expected', float(expected))
```

Output:
```
Actual -17.4652776706976
Expected -1.1999998687027384
```

**Expected:** `-1.1999998687027384`. An exact recurrence for the raw moments of the Bradford density gives this value when evaluated in 80-digit decimal arithmetic.

**Why this is a bug:** The documented domain is `c > 0`, and `moments='k'` requests “(Fisher's) kurtosis.” The result falls below the minimum of `-2`. [Bradford density](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_continuous_distns.py#L1103-L1105) · [Moment definitions](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_distn_infrastructure.py#L1159-L1164)

**Impact:** Users computing Bradford moments at small positive shapes can get silently incorrect results. The bug is present in SciPy `1.18.1`, which returned `-17.4652776706976` for the same call.

**Cause:** As `c` approaches zero, the closed-form moment expressions subtract nearly equal terms and lose precision. [Bradford `_stats`](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_continuous_distns.py#L1128-L1139)

**Fix:** Evaluate moments with a series for `c < 3` in at least `float64` precision, keeping the original closed forms for `c >= 3`. The regression test below checks all four moments for small and moderate Python floats, a `float32` scalar, and subnormal `float16` and `float64` scalars. At `9542bb9269102777b3498661380d3b7dc3ab591c`, five cases failed before the fix and all six passed after it. The existing `TestBradford` case in `scipy/stats/tests/test_distributions.py` still passed. The fix and test diffs apply to main at `8eb5fdd42669e363b8c66ca89ef75a8235c13fe5`.

<details><summary>Patch</summary>

```diff
--- a/scipy/stats/_continuous_distns.py
+++ b/scipy/stats/_continuous_distns.py
@@ -1125,18 +1125,38 @@
         return sc.expm1(q * sc.log1p(c)) / c
 
     def _stats(self, c, moments='mv'):
+        # The closed forms below cancel catastrophically as c -> 0 (at c=0.001 the
+        # excess kurtosis comes out as -17.5 instead of -1.2). For c < 3, use the
+        # moments e_n of y = x - 1/2: the density is r/(1 + 2*h*y) with h = c/(2+c)
+        # and r = 2*h/log(1+c), and expanding it in powers of y over [-1/2, 1/2]
+        # leaves s3 = sum h**(2i)/(2i+3) and s5 = sum h**(2i)/(2i+5). For c >= 3
+        # the closed forms are accurate to about 3e-14. Arithmetic is in at least
+        # binary64, and r and the skewness avoid h, which underflows at subnormal c.
+        c = np.asarray(c, dtype=np.result_type(c, np.float64))
+        small = c < 3
+        cs, c = np.where(small, c, 1.0), np.where(small, 3.0, c)
+        h = cs / (2 + cs)
+        s3 = s5 = 0
+        for i in range(39, -1, -1):  # h**80 < 2e-18 for c < 3
+            s3, s5 = 1/(2*i + 3) + h*h*s3, 1/(2*i + 5) + h*h*s5
+        r = (cs / np.log1p(cs)) * (2 / (2 + cs))
+        a, b = -r*s3/2, -r*s5/8
+        e1, e2, e3, e4 = a*h, r*s3/4, b*h, r*s5/16
         k = np.log(1.0+c)
-        mu = (c-k)/(c*k)
-        mu2 = ((c+2.0)*k-2.0*c)/(2*c*k*k)
+        mu = np.where(small, 0.5 + e1, (c-k)/(c*k))
+        mu2 = np.where(small, e2 - e1**2, ((c+2.0)*k-2.0*c)/(2*c*k*k))
         g1 = None
         g2 = None
         if 's' in moments:
             g1 = np.sqrt(2)*(12*c*c-9*c*k*(c+2)+2*k*k*(c*(c+3)+3))
             g1 /= np.sqrt(c*(c*(k-2)+2*k))*(3*c*(k-2)+6*k)
+            g1 = np.where(small, cs * ((b - 3*a*e2 + 2*a*e1**2)
+                                       / ((2 + cs)*mu2**1.5)), g1)
         if 'k' in moments:
             g2 = (c**3*(k-3)*(k*(3*k-16)+24)+12*k*c*c*(k-4)*(k-3) +
                   6*c*k*k*(3*k-14) + 12*k**3)
             g2 /= 3*c*(c*(k-2)+2*k)**2
+            g2 = np.where(small, (e4 - 4*e1*e3 + 6*e1**2*e2 - 3*e1**4) / mu2**2 - 3, g2)
         return mu, mu2, g1, g2
 
     def _entropy(self, c):
diff --git a/scipy/stats/tests/test_distributions.py b/scipy/stats/tests/test_distributions.py
index ce58209..30aab2e 100644
--- a/scipy/stats/tests/test_distributions.py
+++ b/scipy/stats/tests/test_distributions.py
@@ -521,6 +521,26 @@ class TestBradford:
         xx = stats.bradford.ppf(q, c)
         assert_allclose(x, xx)
 
+    # The closed-form moments cancel catastrophically for small c.
+    @pytest.mark.parametrize('c, ref', [
+        # mean, variance, skewness and excess kurtosis from the raw moments
+        # I_n = 1/n - I_(n-1)/c, I_0 = log(1+c), in 80-digit arithmetic
+        (1e-10, [0.49999999999166667, 0.08333333333333333,
+                 3.46410161496455e-11, -1.2]),
+        (1e-3, [0.49991670830696316, 0.08333333194583209,
+                0.00034623706948314645, -1.1999998687027384]),
+        (2.5, [0.3982356001479281, 0.08123196678961235,
+               0.42950343542989783, -0.9978202742298612]),
+        (np.float32(2.5), [0.3982356001479281, 0.08123196678961235,
+                           0.42950343542989783, -0.9978202742298612]),
+        (np.float16(2.**-24), [0.4999999950329464, 1/12,
+                               2.0647654008266244e-8, -1.1999999999999995]),
+        (3*np.nextafter(0., 1.), [0.5, 1/12, np.nextafter(0., 1.), -1.2]),
+    ])
+    def test_stats_small_c(self, c, ref):
+        res = stats.bradford.stats(c, moments='mvsk')
+        assert_allclose(res, ref, rtol=1e-14)
+
 
 class TestCauchy:
 
```
</details>

**Related:** none found (searched 2026-12-05).

<sub>Found with AI assistance (Sievary pipeline: Claude and Codex). Reproducer, reference values and patch were checked independently, and the report was reviewed by a person before posting.</sub>
