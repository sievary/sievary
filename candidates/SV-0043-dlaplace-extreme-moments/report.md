### scipy.stats.dlaplace: Intermediate overflow gives wrong excess kurtosis

`dlaplace.stats(180.0, moments="k")` returns `-3.0` for a distribution with positive excess kurtosis.

**Reproducer** (SciPy commit `9542bb9269102777b3498661380d3b7dc3ab591c`, Python 3.14)

```python
from scipy.stats import dlaplace

print("Actual:", dlaplace.stats(180.0, moments="k"))
print("Expected:", 7.446921003909191e+77)
```

Output:
```
RuntimeWarning: overflow encountered in power
Actual: -3.0
Expected: 7.446921003909191e+77
```

**Expected:** `7.446921003909191e+77`. Summing the PMF gives `2 + cosh(a)`, evaluated with decimal arithmetic.

**Why this is a bug:** The PMF is defined for “`a > 0`,” and `moments="k"` requests “(Fisher's) kurtosis.” The correct value fits in binary64. [PMF](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_discrete_distns.py#L1495-L1501) · [Moment convention](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_distn_infrastructure.py#L1159-L1164)

**Impact:** Wrong result with an overflow warning at an extreme shape. SciPy 1.18.1 also returned `-3.0` for the example.

**Cause:** At `180.0`, the fourth-moment denominator overflows, zeroing the computed moment. For Python floats, sampled shapes from `178` to `236` return `-3.0`, and at `237` the numerator also overflows, giving `nan`. At `710.0`, `exp(a)` itself overflows, as it does in float32 for `np.float32(180)` and `np.uint16(400)`, yielding `nan` kurtosis in each case. [Source](https://github.com/scipy/scipy/blob/9542bb9269102777b3498661380d3b7dc3ab591c/scipy/stats/_discrete_distns.py#L1537-L1541)

**Fix:** Evaluate `2 + cosh(a)` in at least float64 because `cosh` would overflow in float32 for both NumPy inputs.

The separate variance calculation yields zero around `355` and `nan` at `710.0` for Python floats.

On base commit `9542bb9269102777b3498661380d3b7dc3ab591c`, four regression cases failed before and passed after the fix. The three existing tests in `scipy/stats/tests/test_distributions.py::TestDLaplace` passed with the fix. Both patches apply to main at `8eb5fdd42669e363b8c66ca89ef75a8235c13fe5`.

<details><summary>Patch</summary>

```diff
diff --git a/scipy/stats/_discrete_distns.py b/scipy/stats/_discrete_distns.py
index 32f01e3..90cf349 100644
--- a/scipy/stats/_discrete_distns.py
+++ b/scipy/stats/_discrete_distns.py
@@ -1537,8 +1537,11 @@ class dlaplace_gen(rv_discrete):
     def _stats(self, a):
         ea = exp(a)
         mu2 = 2.*ea/(ea-1.)**2
-        mu4 = 2.*ea*(ea**2+10.*ea+1.) / (ea-1.)**4
-        return 0., mu2, 0., mu4/mu2**2 - 3.
+        # mu4/mu2**2 - 3 simplifies to 2 + cosh(a), which avoids the
+        # cancellation and overflow of the ratio.
+        with np.errstate(over='ignore'):
+            kurt = 2 + cosh(np.asarray(a, dtype=np.result_type(a, np.float64)))
+        return 0., mu2, 0., kurt
 
     def _entropy(self, a):
         return a / sinh(a) - log(tanh(a/2.0))
diff --git a/scipy/stats/tests/test_distributions.py b/scipy/stats/tests/test_distributions.py
index ce58209..ea4ebe0 100644
--- a/scipy/stats/tests/test_distributions.py
+++ b/scipy/stats/tests/test_distributions.py
@@ -3366,6 +3366,20 @@ class TestDLaplace:
         assert val.dtype.char in typecodes['AllInteger']
         assert stats.dlaplace.rvs(0.8, random_state=self.rng) is not None
 
+    @pytest.mark.parametrize('a, kurt', [
+        (180., 7.446921003909191e77),
+        (np.float32(180), 7.446921003909191e77),
+        (np.uint16(400), 2.610734844882072e173),
+        (710., 1.1169973830808555e308),
+    ])
+    def test_stats_extreme_shape(self, a, kurt):
+        # The excess kurtosis of the two-sided geometric PMF is 2 + cosh(a).
+        # exp(a) and the variance still overflow at these shapes (a separate
+        # issue); only the kurtosis is checked here.
+        with np.errstate(over='ignore', invalid='ignore'):
+            k = stats.dlaplace.stats(a, moments='k')
+        assert_allclose(k, kurt, rtol=2e-14, atol=0)
+
     def test_stats(self):
         # compare the explicit formulas w/ direct summation using pmf
         a = 1.
```
</details>

**Related:** An earlier audit flagged the discrete Laplace variance formula ([#1272](https://github.com/scipy/scipy/issues/1272)). The follow-up restored PMF normalization in the same moment calculation ([#2562](https://github.com/scipy/scipy/pull/2562)).

<sub>Found with AI assistance (Sievary pipeline: Claude and Codex). Reproducer, reference values and patch were checked independently, and the report was reviewed by a person before posting.</sub>
