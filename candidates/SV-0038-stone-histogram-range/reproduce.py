import json
from fractions import Fraction

import numpy as np

x = [0, 0.25, 0.5, 0.75, 1]
lower, upper = 0, 2
observed = np.histogram_bin_edges(x, bins="stone", range=(lower, upper)).tolist()


def stone_loss(samples, lo, hi, bins):
    # Leave-one-out estimate of the integrated squared error for equal bins
    # on [lo, hi], with the right edge in the last bin (exact arithmetic).
    width = (hi - lo) / bins
    counts = [0] * bins
    for s in samples:
        counts[min(int((s - lo) // width), bins - 1)] += 1
    n = len(samples)
    return (sum(c * c for c in counts) / (n * n * width)
            - 2 * sum(c * (c - 1) for c in counts) / (n * (n - 1) * width))


samples = [Fraction(v) for v in x]
lo, hi = Fraction(lower), Fraction(upper)
losses = {b: stone_loss(samples, lo, hi, b) for b in range(1, 101)}
best = min(losses, key=losses.get)
expected = [float(lo + (hi - lo) * k / best) for k in range(best + 1)]

print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": repr(observed), "expected": repr(expected),
    "detail": f"Exact loss: {best} bins {losses[best]}, "
              f"{len(observed) - 1} bins {losses[len(observed) - 1]}",
}))
