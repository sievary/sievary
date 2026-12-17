import json
from fractions import Fraction
from statsmodels.duration.survfunc import SurvfuncRight

time, status, entry = [1, 3, 4], [1, 1, 0], [0, 2, 2]
sf = SurvfuncRight(time, status, entry=entry)
observed = [float(p) for p in sf.surv_prob]

# Product-limit estimate from the definition: a subject is at risk at t when entry < t <= time.
survival, expected = Fraction(1), []
for t in sorted({ti for ti, si in zip(time, status) if si == 1}):
    at_risk = sum(1 for e, ti in zip(entry, time) if e < t <= ti)
    events = sum(1 for ti, si in zip(time, status) if ti == t and si == 1)
    survival *= 1 - Fraction(events, at_risk)
    expected.append(float(survival))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": repr(observed), "expected": repr(expected),
    "detail": 'At time 1 one subject is at risk and fails (factor 0); at time 3 two are at risk and one fails (factor 1/2). The product-limit estimates are 0 and 0.',
}))
