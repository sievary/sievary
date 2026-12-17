import json
import pandas as pd

values = [1.0, 2.0, 100.0, 4.0]
s = pd.Series(values)

observed = float(s.rolling(2, win_type="boxcar", min_periods=1, closed="left").sum().iat[2])

# closed="left": the width-2 window at label 2 is [0, 2); boxcar weights are all 1.
expected = sum(values[0:2])
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": repr(observed), "expected": repr(expected),
    "detail": 'With closed="left" the width-2 window at label 2 holds labels 0 and 1 (values 1 and 2); boxcar weights are 1, so the sum is 3.',
}))
