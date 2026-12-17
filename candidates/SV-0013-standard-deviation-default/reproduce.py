import json
from statistics import pstdev
import pandas as pd

values = [0., 2.]
observed = float(pd.Series(values).std())
expected = pstdev(values)
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected, "observed": str(observed), "expected": str(expected),
    "detail": "Reference is the population standard deviation of the two recorded values.",
}))
