"""Check Xarray's labeled dot product or Dask's positional contraction with Python sums."""

import argparse
from importlib.metadata import version
import json

import numpy as np


def left_value(station, i):
    return (station + 2) * (i + 1) - 5


def right_value(i, band):
    return (i + 2) * (band + 1) - 4


def reference(pairs):
    return [[sum(left_value(s, i) * right_value(j, b) for i, j in pairs)
             for b in range(3)] for s in range(2)]


def arrays(nleft, nright, dtype):
    left = np.array([[left_value(s, i) for i in range(nleft)] for s in range(2)], dtype=dtype)
    right = np.array([[right_value(j, b) for b in range(3)] for j in range(nright)], dtype=dtype)
    return left, right


def xarray_cases():
    import xarray as xr

    left_labels = ["A", "B", "C", "D"]
    orders = [left_labels, left_labels[::-1], ["D", "B"], ["Z", "C", "A"], ["Y", "Z"]]
    for labels in orders:
        pairs = [(left_labels.index(label), j) for j, label in enumerate(labels) if label in left_labels]
        for dtype in ("int64", "float64"):
            left, right = arrays(len(left_labels), len(labels), dtype)
            a = xr.DataArray(left, dims=("station", "sensor"), coords={"station": [2, 1], "sensor": left_labels})
            b = xr.DataArray(right, dims=("sensor", "band"), coords={"sensor": labels, "band": ["H", "L", "M"]})
            for transposed in (False, True):
                def compute(a=a.T if transposed else a, b=b.T if transposed else b):
                    with xr.set_options(arithmetic_join="inner"):
                        result = xr.dot(a, b, dim="sensor").transpose("station", "band")
                    if set(result.station.values) != {1, 2} or set(result.band.values) != {"H", "L", "M"}:
                        raise ValueError("Output coordinate labels changed")
                    return result.sel(station=[2, 1], band=["H", "L", "M"]).values.tolist()
                yield {"right_labels": labels, "dtype": dtype, "transposed": transposed}, reference(pairs), compute


def dask_cases():
    import dask.array as da

    for length in (1, 2, 4, 5, 8):
        expected = reference([(i, i) for i in range(length)])
        for dtype in ("int64", "float64"):
            left, right = arrays(length, length, dtype)
            for left_chunk, right_chunk in ((length, length), (1, 2), (3, 2)):
                a = da.from_array(left, chunks=(1, left_chunk))
                b = da.from_array(right, chunks=(right_chunk, 2))
                for transposed in (False, True):
                    def compute(a=a, b=b, transposed=transposed):
                        if transposed:
                            product = da.tensordot(a.T, b.T, axes=((0,), (1,)))
                        else:
                            product = da.tensordot(a, b, axes=((1,), (0,)))
                        return product.compute(scheduler="synchronous").tolist()
                    yield {"length": length, "chunks": [left_chunk, right_chunk], "dtype": dtype,
                           "transposed": transposed}, expected, compute


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", choices=("xarray", "dask"))
    project = parser.parse_args().project
    cases = xarray_cases() if project == "xarray" else dask_cases()
    calls = mismatches = 0
    examples = []
    for inputs, expected, compute in cases:
        calls += 1
        try:
            actual = compute()
        except Exception as exc:
            actual = f"{type(exc).__name__}: {exc}"
        if actual != expected:
            mismatches += 1
            if len(examples) < 10:
                examples.append({**inputs, "expected": expected, "actual": actual})
    print(json.dumps({project: version(project), "numpy": np.__version__, "calls": calls,
                      "mismatches": mismatches, "first_mismatches": examples}))
    raise SystemExit(int(bool(mismatches)))
