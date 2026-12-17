### `scipy.stats.boltzmann`: mean outside the distribution’s support

`boltzmann.mean` can return a value outside the distribution’s support for small positive rates.

**Reproducer** (SciPy commit `9542bb9269102777b3498661380d3b7dc3ab591c`, Python 3.14)

```python
from scipy.stats import boltzmann

print("Actual:", boltzmann.mean(1e-12, 4))
print("Expected:", 1.49999999999875)
```

Output:
```
Actual: 27756036.256835938
Expected: 1.49999999999875
```

**Expected:** The reference mean comes from normalizing the documented PMF weights and summing the weighted support points in 100-digit decimal arithmetic.

**Why this is a bug:** The documentation accepts `lambda > 0` and defines the PMF “for `k = 0,..., N-1`”. With `N = 4`, the mean must lie in `[0, 3]`. [Boltzmann documentation](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_discrete_distns.py#L1123-L1131)

**Impact:** Near-uniform Boltzmann distributions can yield incorrect means, including `nan` from `boltzmann.mean(1e-17, 4)`. The bug is present in SciPy 1.18.1.

**Cause:** Subtracting exponentials from `1` loses precision in both denominators. The mean then subtracts terms of order `1/lambda`, so `expm1` alone gives `1.5` for the reproducer. [Mean calculation](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_discrete_distns.py#L1165-L1168)

**Fix:** Use `expm1` for the denominators and a Bernoulli series for `lambda*N < 1`. The regression test checks the mean on both branches with a NumPy `float64` rate array and a scalar Python `int` for `N`. On `9542bb9269102777b3498661380d3b7dc3ab591c`, it failed before and passed after the fix. All 89 neighboring tests in `test_discrete_distns.py` passed both times. The patch pair applies to main at `8eb5fdd42669e363b8c66ca89ef75a8235c13fe5`.

At `1e-17`, the patched mean returns `1.5` with divide-by-zero and invalid-value `RuntimeWarning`s from the other moment calculations. For the reproducer, those calculations can yield a variance of about `5.55e19` (reference `1.25`).

<details><summary>Patch</summary>

```diff
diff --git a/scipy/stats/_discrete_distns.py b/scipy/stats/_discrete_distns.py
index 32f01e3..0715130 100644
--- a/scipy/stats/_discrete_distns.py
+++ b/scipy/stats/_discrete_distns.py
@@ -1165,7 +1165,18 @@ class boltzmann_gen(rv_discrete):
     def _stats(self, lambda_, N):
         z = exp(-lambda_)
         zN = exp(-lambda_*N)
-        mu = z/(1.0-z)-N*zN/(1-zN)
+        with np.errstate(all='ignore'):
+            mu = z/-expm1(-lambda_) - N*zN/-expm1(-lambda_*N)
+        # For lambda*N < 1 the two terms of mu nearly cancel. Use the series
+        # 1/expm1(x) = 1/x - 1/2 + sum_j B_2j x**(2j-1) / (2j)! instead.
+        Nf = np.asarray(N, dtype=np.float64)
+        small = lambda_*Nf < 1
+        lam = np.where(small, lambda_, 0.0)
+        series = (Nf - 1) / 2
+        for j in range(1, 13):
+            c = special.bernoulli(2*j)[-1] / special.factorial(2*j)
+            series = series + c*(lam**(2*j-1) - Nf*(lam*Nf)**(2*j-1))
+        mu = np.where(small, series, mu)
         var = z/(1.0-z)**2 - N*N*zN/(1-zN)**2
         trm = (1-zN)/(1-z)
         trm2 = (z*trm**2 - N*N*zN)
diff --git a/scipy/stats/tests/test_discrete_distns.py b/scipy/stats/tests/test_discrete_distns.py
index 8ba8da8..70c636a 100644
--- a/scipy/stats/tests/test_discrete_distns.py
+++ b/scipy/stats/tests/test_discrete_distns.py
@@ -137,6 +137,17 @@ def test_boltzmann_upper_bound():
     assert_allclose(c, expected, rtol=1e-13)
 
 
+def test_boltzmann_near_uniform_moments():
+    # Direct 100-digit summation of k*exp(-rate*k) over k = 0, 1, 2, 3.
+    rate = np.array([1e-17, 1e-12, 0.25])
+    expected = [1.5, 1.49999999999875, 1.1929048367104929]
+    # The other moments still divide by 1 - exp(-rate), which is 0 at 1e-17
+    # (a separate issue); only the mean is checked here.
+    with np.errstate(divide='ignore', invalid='ignore'):
+        mean = boltzmann.mean(rate, 4)
+    assert_allclose(mean, expected, rtol=5e-15)
+
+
 def test_betabinom_a_and_b_unity():
     # test limiting case that betabinom(n, 1, 1) is a discrete uniform
     # distribution from 0 to n
```

</details>

**Related:** none found (searched 2026-12-05)

<sub>Found with AI assistance (Sievary pipeline: Claude and Codex). Reproducer, reference values and patch were checked independently, and the report was reviewed by a person before posting.</sub>
