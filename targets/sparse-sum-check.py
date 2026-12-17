"""Compare SciPy CSR sums with exact Python sums on a fixed set of small arrays."""

import json

import numpy as np
import scipy
from scipy.sparse import csr_array


def stored_rows(dense, layout):
    data, indices, indptr = [], [], [0]
    for row in dense:
        columns = range(len(row)) if layout == "canonical" else reversed(range(len(row)))
        for column in columns:
            value = row[column]
            if layout == "canonical" and value == 0:
                continue
            parts = [value] if layout != "split" else [value // 2, value - value // 2]
            for part in parts:
                indices.append(column)
                data.append(part)
        indptr.append(len(data))
    return tuple(data), tuple(indices), tuple(indptr)


def examples():
    shapes = [(0, 0), (0, 3), (3, 0), (1, 4), (4, 1), (2, 3), (3, 2)]
    for dtype in (np.dtype("int8"), np.dtype("uint8"), np.dtype("int16")):
        large = int(np.iinfo(dtype).max) // 2 + 1
        for rows, cols in shapes:
            seen = set()
            for pattern in ("positive", "varying"):
                dense = []
                for i in range(rows):
                    row = []
                    for j in range(cols):
                        value = large
                        if pattern == "varying":
                            sign = (i + 2 * j) % 3
                            value = (0, large, -large if dtype.kind == "i" else 1)[sign]
                        row.append(value)
                    dense.append(row)
                for layout in ("canonical", "reversed", "split"):
                    stored = stored_rows(dense, layout)
                    if stored in seen:
                        continue
                    seen.add(stored)
                    yield dtype, (rows, cols), pattern, layout, dense, stored


def run():
    inputs = checks = 0
    differences = []
    for dtype, shape, pattern, layout, dense, (values, indices, indptr) in examples():
        inputs += 1
        rows = [sum(row) for row in dense]
        columns = [sum(row[j] for row in dense) for j in range(shape[1])]
        for axis, expected in [(None, sum(rows)), (0, columns), (1, rows), (-2, columns), (-1, rows)]:
            for requested in (None, np.int64):
                checks += 1
                expected_shape = () if axis is None else (len(expected),)
                expected_dtype = np.dtype(requested or (np.intp if dtype.kind == "i" else np.uintp))
                try:
                    # Each reduction receives a fresh copy of the declared storage.
                    a = csr_array((np.array(values, dtype=dtype), np.array(indices, dtype=np.int32),
                                   np.array(indptr, dtype=np.int32)), shape=shape)
                    actual = np.asarray(a.sum(axis=axis, dtype=requested))
                    if actual.shape == expected_shape and actual.tolist() == expected and actual.dtype == expected_dtype:
                        continue
                    outcome = {"value": actual.tolist(), "shape": actual.shape, "dtype": str(actual.dtype)}
                except Exception as error:
                    outcome = {"error": type(error).__name__, "message": str(error)}
                differences.append({
                    "input_dtype": str(dtype), "shape": shape, "pattern": pattern, "storage": layout,
                    "axis": axis, "accumulator": "default" if requested is None else "int64",
                    "expected": expected, "expected_shape": expected_shape, "expected_dtype": str(expected_dtype),
                    "actual": outcome,
                })
    return {"scipy": scipy.__version__, "revision": scipy.version.git_revision, "numpy": np.__version__,
            "distinct_inputs": inputs, "calls": checks, "differences": differences}


if __name__ == "__main__":
    results = run()
    print(json.dumps(results, allow_nan=False))
    raise SystemExit(int(bool(results["differences"])))
