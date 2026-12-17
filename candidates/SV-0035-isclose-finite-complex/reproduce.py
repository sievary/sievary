import json
from decimal import Decimal, localcontext

import numpy as np

a = np.array([complex(1.25e308, 1.25e308)])
b = np.array([complex(1.4e308, 1.4e308)])
observed = bool(np.isclose(a, b)[0])

# Documented test: absolute(a - b) <= atol + rtol * absolute(b), default
# rtol=1e-5 and atol=1e-8, evaluated in 90-digit decimal arithmetic from the
# exact binary64 components. Both operands have equal real and imaginary parts,
# so each magnitude is |component| * sqrt(2).
with localcontext() as ctx:
    ctx.prec = 90
    root2 = Decimal(2).sqrt()
    re_a, re_b = Decimal(a[0].real), Decimal(b[0].real)
    distance = abs(re_a - re_b) * root2
    tolerance = Decimal(1e-8) + Decimal(1e-5) * abs(re_b) * root2
    expected = bool(distance <= tolerance)

print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected,
    "observed": repr(observed), "expected": repr(expected),
    "detail": f"distance {distance:.6E}, tolerance {tolerance:.6E}; |b| = {abs(re_b) * root2:.6E} "
              "exceeds the binary64 maximum",
}))
