import json
import math
import pandas as pd

times = pd.date_range("2026-01-01", periods=2, freq="ns", unit="ns")
values = pd.Series([0.0, 1.0])

observed = float(values.ewm(times=times, halflife="1ns").mean().iloc[-1])
from fractions import Fraction

expected = float(1 / (1 + Fraction(1, 2)))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=0.0),
    "observed": str(observed), "expected": str(expected),
    "detail": 'After one half-life the older value has weight 1/2 and the new one has weight 1. With observations 0 and 1 the normalized weighted mean is 1/(1 + 1/2) = 2/3.',
}))
