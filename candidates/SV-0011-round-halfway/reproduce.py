from decimal import Decimal, ROUND_HALF_UP
import json
import numpy as np

observed = float(np.round(4.5))
expected = float(Decimal("4.5").quantize(Decimal(1), rounding=ROUND_HALF_UP))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected, "observed": str(observed),
    "expected": str(expected), "detail": "The submitted comparison uses half-up rounding.",
}))
