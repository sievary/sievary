"""Compare explicit-bin NumPy histogram counts with direct Python comparisons."""

import json
import numpy as np


def main():
    failures = []
    inputs = calls = 0
    for edges in ((-2, 0, 3), (-3, -1, 0, 4), (0, 1, 2), (0, 2, 3, 7)):
        for dtype in (np.int8, np.uint8, np.int64, np.float32, np.float64):
            if dtype is np.uint8 and min(edges) < 0:
                continue
            samples = []
            for edge in edges:
                if np.issubdtype(dtype, np.floating):
                    e = dtype(edge)
                    samples.extend([np.nextafter(e, dtype(-np.inf)), e, np.nextafter(e, dtype(np.inf))])
                else:
                    samples.extend(n for n in (edge - 1, edge, edge + 1) if n >= 0 or dtype is not np.uint8)
            if len(samples) % 2:
                samples.append(samples[0])
            flat = np.array(samples, dtype=dtype)
            # Present the same observations through a non-contiguous view and a 2D input.
            for shape, a in (("flat", flat), ("reverse", flat[::-1]), ("matrix", flat.reshape(2, -1))):
                for edge_type in dict.fromkeys((np.dtype(dtype), np.dtype("int64"), np.dtype("float64"))):
                    bins = np.array(edges, dtype=edge_type)
                    inputs += 1
                    for kind in ("unweighted", "integer", "half"):
                        weights = None
                        if kind != "unweighted":
                            weights = (np.arange(a.size, dtype=np.int64) % 5).reshape(a.shape)
                            if kind == "half":
                                weights = weights / 2
                        expected = [0] * (len(edges) - 1)
                        for v, w in zip(a.flat, weights.flat if weights is not None else [1] * a.size):
                            value = v.item()
                            for i, (left, right) in enumerate(zip(edges, edges[1:])):
                                if left <= value < right or (i == len(expected) - 1 and value == right):
                                    expected[i] += float(w)
                                    break
                        calls += 1
                        key = [list(edges), dtype.__name__, str(edge_type), shape, kind]
                        try:
                            got, got_edges = np.histogram(a, bins=bins, weights=weights)
                            if (got.tolist() != expected or got_edges.tolist() != list(edges)
                                    or (weights is not None and got.dtype != weights.dtype)):
                                failures.append({"case": key, "expected": expected, "observed": got.tolist(),
                                                 "edges": got_edges.tolist(), "dtype": str(got.dtype)})
                        except Exception as exc:
                            failures.append({"case": key, "exception": f"{type(exc).__name__}: {exc}"})
    print(json.dumps({"numpy": np.__version__, "commit": np.version.git_revision, "inputs": inputs,
                      "calls": calls, "discrepancies": failures}, allow_nan=False))
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
