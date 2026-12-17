import json
import signal
import subprocess
import sys

# The call kills the interpreter, so run it in a child process and report how it ended.
code = 'import pandas as pd; print(repr(float(pd.Series([1.0, 2.0, 3.0]).rolling(0, win_type="boxcar").var().iat[0])))'
child = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
if child.returncode < 0:
    observed = f"Process killed by {signal.Signals(-child.returncode).name} (signal {-child.returncode}); no value is returned"
elif child.returncode == 0:
    observed = child.stdout.strip()
else:
    observed = f"exit {child.returncode}: {child.stderr.strip().splitlines()[-1] if child.stderr.strip() else ''}"

# A width-0 window holds no observations, so the variance is missing (NaN), as for the
# unweighted rolling(0).var() and the weighted sum and mean with window=0.
expected = "nan"
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": observed, "expected": expected,
    "detail": "rolling(0, win_type='boxcar').var() should return NaN at every label; the child process exit code was "
              f"{child.returncode}.",
}))
