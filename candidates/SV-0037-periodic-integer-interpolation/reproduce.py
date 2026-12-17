import json
from fractions import Fraction

import numpy as np

ticks = 10**18 + np.arange(4, dtype=np.int64)
xp = [0., 1., 2., 3.]
fp = [0., 1., 2., 3.]
period = 4.
observed = np.interp(ticks, xp, fp, period=period).tolist()

# Reduce each integer query modulo the period exactly. Every phase lands on
# a knot, so the interpolant equals that knot's sample value.
cycle = Fraction(period)
knot_value = {Fraction(x) % cycle: Fraction(f) for x, f in zip(xp, fp)}
expected = [float(knot_value[Fraction(int(t)) % cycle]) for t in ticks.tolist()]

print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": repr(observed), "expected": repr(expected),
    "detail": "Queries 10**18 + [0, 1, 2, 3] have exact phases 0, 1, 2, 3 modulo 4.",
}))
