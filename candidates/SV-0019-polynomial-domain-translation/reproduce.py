import json

from numpy.polynomial import Polynomial

origin = 1_000_000_000
series = Polynomial([-origin, 1], domain=[origin, origin + 1],
                    window=[origin + 1, origin + 2])
coordinates = [origin, origin + 0.5, origin + 1]
observed = series(coordinates).tolist()

from fractions import Fraction

expected = [float(Fraction(x) + 1 - origin) for x in coordinates]

print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": str(observed), "expected": str(expected), "detail": 'The requested affine map is a unit translation.',
}))
