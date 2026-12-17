### pandas.Series.ewm: A one-nanosecond gap produces no decay

With a one-nanosecond half-life, two observations one nanosecond apart can receive equal weight.

**Reproducer** (pandas `2e82c4ed4bdeec5ed13253a20421e25b8571955d`, Python 3.14)

```python
import pandas as pd

times = pd.date_range("2026-01-01", periods=2, freq="ns", unit="ns")
values = pd.Series([0.0, 1.0])
print(values.ewm(times=times, halflife="1ns").mean().iloc[-1])
print(2 / 3)
```

Output:
```
0.5
0.6666666666666666
```

**Expected:** `0.6666666666666666` for the mean. With the default `adjust=True`, the older value has weight `1/2` and the newer value has weight `1`, giving a normalized mean of `2/3`.

**Why this is a bug:** With `times` supplied, pandas defines `halflife` as “a timedelta convertible unit over which an observation decays to half its value.” [Half-life documentation](https://github.com/pandas-dev/pandas/blob/2e82c4ed4bdeec5ed13253a20421e25b8571955d/pandas/core/window/ewm.py#L149-L158)

**Impact:** Silent wrong result on valid input. Users computing means with nanosecond-resolution timestamps and microsecond-scale or shorter half-lives can get incorrect decay. The bug is present in pandas 3.1.2.

**Cause:** `_calculate_deltas` casts absolute nanosecond ticks to `float64` before subtraction, rounding the distinct timestamps in the reproducer to the same value. [Timestamp subtraction](https://github.com/pandas-dev/pandas/blob/2e82c4ed4bdeec5ed13253a20421e25b8571955d/pandas/core/window/ewm.py#L121-L123)

**Fix:** Subtract integer ticks before converting to `float64`, with a floating-point fallback when the difference overflows `int64`. The patch below applies to main at `6a5ad6da25e7e16bc928db2102b9c5a2bae21275`. Both tests use `float64` Series values and `datetime64[ns]` timestamps. The short-gap test uses a `DatetimeIndex` and a string half-life. The overflow test uses a NumPy array and a `Timedelta` half-life. The short-gap test fails before the fix and passes after it. In `pandas/tests/window/test_ewm.py`, 302 tests passed and 28 were skipped.

<details><summary>Patch</summary>

```diff
diff --git a/pandas/core/window/ewm.py b/pandas/core/window/ewm.py
index bd983b5..1c0b759 100644
--- a/pandas/core/window/ewm.py
+++ b/pandas/core/window/ewm.py
@@ -118,9 +118,16 @@ def _calculate_deltas(
     unit = cast("TimeUnit", unit)
     if isinstance(times, ABCSeries):
         times = times._values
-    _times = np.asarray(times.view(np.int64), dtype=np.float64)
+    ticks = np.asarray(times.view(np.int64))
+    tick_deltas = np.diff(ticks)
+    deltas = tick_deltas.astype(np.float64)
+    # Subtract before converting to float to keep short intervals exact.
+    # A wrapped difference has the opposite sign to the timestamp order.
+    overflow = (tick_deltas < 0) != (ticks[1:] < ticks[:-1])
+    if overflow.any():
+        deltas[overflow] = ticks[1:][overflow].astype(np.float64) - ticks[:-1][overflow]
     _halflife = float(Timedelta(halflife).as_unit(unit)._value)
-    return np.diff(_times) / _halflife
+    return deltas / _halflife
 
 
 @set_module("pandas.api.typing")
diff --git a/pandas/tests/window/test_ewm.py b/pandas/tests/window/test_ewm.py
index 455d03f..c0044c1 100644
--- a/pandas/tests/window/test_ewm.py
+++ b/pandas/tests/window/test_ewm.py
@@ -118,6 +118,22 @@ def test_ewma_with_times_variable_spacing(tz_aware_fixture, unit, adjust):
     tm.assert_frame_equal(result, expected)
 
 
+def test_ewma_with_sub_microsecond_halflife():
+    # Epoch nanoseconds in 2026 lose a 1 ns gap when converted to float64
+    # before subtracting.
+    times = pd.date_range("2026-01-01", periods=2, freq="1ns", unit="ns")
+    result = pd.Series([0.0, 1.0]).ewm(halflife="1ns", times=times).mean()
+    tm.assert_series_equal(result, pd.Series([0.0, 2 / 3]))
+
+
+def test_ewma_with_timestamp_difference_exceeding_int64():
+    last_tick = np.iinfo(np.int64).max
+    times = np.array([-last_tick, last_tick], dtype="datetime64[ns]")
+    halflife = pd.Timedelta(last_tick, unit="ns")
+    result = pd.Series([0.0, 1.0]).ewm(halflife=halflife, times=times).mean()
+    tm.assert_series_equal(result, pd.Series([0.0, 4 / 5]))
+
+
 def test_ewm_with_nat_raises(halflife_with_times):
     # GH#38535
     ser = pd.Series(range(1))
```
</details>

**Related:** Time-based EWM rewrite that casts timestamps to `float64` ([#40072](https://github.com/pandas-dev/pandas/pull/40072)), grouped time-delta alignment fix ([#40952](https://github.com/pandas-dev/pandas/pull/40952)), and datetime-unit support in `_calculate_deltas` ([#56262](https://github.com/pandas-dev/pandas/pull/56262)).

<sub>Found with AI assistance (Sievary pipeline: Claude and Codex). Reproducer, reference values and patch were checked independently, and the report was reviewed by a person before posting.</sub>
