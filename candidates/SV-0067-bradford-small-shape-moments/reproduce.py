from decimal import Decimal, getcontext
import json
from scipy import stats

c = 0.001

def excess_kurtosis(c):
    """Raw moments of the density c/(log(1+c)(1+cx)) on [0, 1] from I_0 = log(1+c), I_n = 1/n - I_(n-1)/c,
    in 80-digit arithmetic (the recurrence's cancellation costs about 3 digits per step at c = 0.001)."""
    getcontext().prec = 80
    c = Decimal(c)
    k = (1 + c).ln()
    I = [k]
    for n in range(1, 5):
        I.append(Decimal(1) / n - I[-1] / c)
    m1, m2, m3, m4 = (x / k for x in I[1:])
    var = m2 - m1 ** 2
    mu4 = m4 - 4 * m1 * m3 + 6 * m1 ** 2 * m2 - 3 * m1 ** 4
    return float(mu4 / var ** 2 - 3)

expected = excess_kurtosis(c)
observed = float(stats.bradford.stats(c, moments='k'))
print("SIEVARY_RESULT", json.dumps({
    "bug_present": abs(observed - expected) > 1e-12 * abs(expected),
    "observed": repr(observed), "expected": repr(expected),
    "detail": "Excess kurtosis from exact-recurrence raw moments in 80-digit decimal arithmetic.",
}))
