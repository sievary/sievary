"""Check statsmodels' odds and risk ratios against exact fractions on positive 2×2 tables."""

from fractions import Fraction
from itertools import product
import json
import math
import sys

import numpy as np
import statsmodels
from statsmodels.stats.contingency_tables import Table2x2


def run():
    tables = calls = mismatches = 0
    examples = []
    for a, b, c, d in product((1, 2, 3, 7), repeat=4):
        odds = Fraction(a, b) / Fraction(c, d)
        risk = Fraction(a, a + b) / Fraction(c, c + d)
        expected = {"oddsratio": float(odds), "riskratio": float(risk),
                    "log_oddsratio": math.log(odds), "log_riskratio": math.log(risk)}
        for left, right in ((1, 1), (2**36, 1), (1, 2**36)):
            cells = [[left * a, left * b], [right * c, right * d]]
            tables += 1
            for form in ("list", "int64", "float64"):
                data = cells if form == "list" else np.array(cells, dtype=form)
                for name, value in expected.items():
                    calls += 1
                    try:
                        actual = float(getattr(Table2x2(data, shift_zeros=False), name))
                        abs_tol = 64 * sys.float_info.epsilon if name.startswith("log_") else 0
                        if math.isclose(actual, value, rel_tol=16 * sys.float_info.epsilon, abs_tol=abs_tol):
                            continue
                        observed = repr(actual)
                    except Exception as exc:
                        observed = f"{type(exc).__name__}: {exc}"
                    mismatches += 1
                    if len(examples) < 10:
                        examples.append({"cells": cells, "input": form, "property": name,
                                         "expected": value, "observed": observed})
    return {"statsmodels": statsmodels.__version__, "numpy": np.__version__, "tables": tables,
            "property_checks": calls, "mismatches": mismatches, "first_mismatches": examples}


if __name__ == "__main__":
    result = run()
    print(json.dumps(result, allow_nan=False))
    raise SystemExit(int(bool(result["mismatches"])))
