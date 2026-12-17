import json
import math
from statsmodels.stats.gof import powerdiscrepancy

g, p = powerdiscrepancy([0, 15, 15], [10, 10, 10], lambd=0)
g_ref = 60 * math.log(1.5)
p_ref = math.exp(-g_ref / 2)
matches = math.isclose(g, g_ref, rel_tol=1e-12) and math.isclose(p, p_ref, rel_tol=1e-12)
expected = "(24.327906486489862, 5.215095050846569e-06)"
print("SIEVARY_RESULT", json.dumps({
    "bug_present": not matches, "observed": str((float(g), float(p))),
    "expected": expected, "detail": f"Observed G={g}, p={p}; reference G={g_ref}, p={p_ref}",
}))
