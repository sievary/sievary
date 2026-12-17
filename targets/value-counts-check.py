"""Compare pandas value counts with a Python Counter on small labelled series."""

from collections import Counter
from fractions import Fraction
from itertools import product
import json
import math
from numbers import Real

import pandas as pd


def label(value):
    if value is None or value is pd.NA or (isinstance(value, Real) and math.isnan(value)):
        return None
    return value.item() if hasattr(value, "item") else value


def main():
    failures = []
    inputs = calls = undefined = 0
    kinds = [("object", ("A", "B"), "object"), ("string", ("A", "B"), "string[python]"),
             ("integer", (10, 20), "Int64"), ("boolean", (False, True), "boolean")]
    for ordered in (False, True):
        kinds.append((f"categorical-{ordered}", ("A", "B"), pd.CategoricalDtype(["B", "C", "A"], ordered=ordered)))
    for name, (a, b), dtype in kinds:
        for length in range(5):
            for sequence in product((a, b, None), repeat=length):
                inputs += 1
                series = pd.Series(sequence, dtype=dtype)
                for dropna, normalize, sort in product((False, True), repeat=3):
                    counts = Counter(x for x in sequence if x is not None or not dropna)
                    if name.startswith("categorical"):
                        for category in dtype.categories:
                            counts.setdefault(category, 0)
                    total = sum(counts.values())
                    if normalize and total == 0:
                        undefined += 1
                        continue
                    calls += 1
                    expected = {k: (float(Fraction(v, total)) if normalize else v) for k, v in counts.items()}
                    key = [name, list(sequence), dropna, normalize, sort]
                    try:
                        result = series.value_counts(dropna=dropna, normalize=normalize, sort=sort)
                        values = {label(k): float(v) for k, v in result.items()}
                        correct = (len(values) == len(result) and values.keys() == expected.keys()
                                   and all(math.isclose(values[k], v, rel_tol=2e-15, abs_tol=0) if normalize
                                           else values[k] == v for k, v in expected.items()))
                        if sort:
                            observed = list(values.values())
                            correct = correct and observed == sorted(observed, reverse=True)
                        if not correct:
                            failures.append({"case": key, "expected": list(expected.items()),
                                             "observed": [[label(k), float(v)] for k, v in result.items()]})
                    except Exception as exc:
                        failures.append({"case": key, "exception": f"{type(exc).__name__}: {exc}"})
    print(json.dumps({"pandas": pd.__version__, "commit": pd.__git_version__, "inputs": inputs, "calls": calls,
                      "undefined_normalizations_omitted": undefined, "discrepancies": failures}, allow_nan=False))
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
