"""Bounded independent numerical checks for the two native patch candidates.

Run this file inside a review environment against each wheel separately.
`compare BASE.json PATCHED.json` checks the same cases were measured twice.
"""

import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
import tempfile


def as_decimal(value):
    n, d = value.as_integer_ratio()
    return Decimal(n) / Decimal(d)


def complex_sign():
    import numpy as np
    results = {}
    with localcontext() as ctx, np.errstate(all="ignore"):
        ctx.prec = 100
        for complex_type in (np.complex64, np.complex128, np.clongdouble):
            dtype = np.empty((), dtype=complex_type).real.dtype
            real = dtype.type
            finfo = np.finfo(real)
            one = real(1)
            magnitudes = {
                "zero": real(0), "min-sub": finfo.smallest_subnormal,
                "two-sub": real(2) * finfo.smallest_subnormal, "max-sub": np.nextafter(finfo.tiny, real(0)),
                "min-normal": finfo.tiny, "above-min-normal": np.nextafter(finfo.tiny, one),
                "below-one": np.nextafter(one, real(0)), "one": one, "above-one": np.nextafter(one, real(2)),
                "half-max": finfo.max / real(2), "above-half-max": np.nextafter(finfo.max / real(2), finfo.max),
                "max": finfo.max,
            }
            rtol = 4 * as_decimal(finfo.eps)
            half_sub = as_decimal(finfo.smallest_subnormal) / 2
            for rname, re in magnitudes.items():
                for iname, im in magnitudes.items():
                    dr, di = as_decimal(re), as_decimal(im)
                    norm = (dr * dr + di * di).sqrt()
                    for sr, si in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                        key = f"{complex_type.__name__}/{rname}/{iname}/{sr}/{si}"
                        z = np.empty((), dtype=complex_type)
                        z.real, z.imag = sr * re, si * im
                        actual = np.sign(z)
                        wanted = (dr * sr / norm, di * si / norm) if norm else (Decimal(0), Decimal(0))
                        values = actual.real[()], actual.imag[()]
                        # Half a subnormal covers unavoidable representational rounding near zero.
                        results[key] = all(np.isfinite(v) and abs(as_decimal(v) - w) <= max(rtol * abs(w), half_sub)
                                           for v, w in zip(values, wanted))
    return np.version.git_revision, results


def russell_rao():
    import numpy as np
    import scipy
    from scipy.spatial.distance import cdist, pdist, russellrao

    results = {}

    def measure(key, x, y, weights):
        w = [Fraction(*v.as_integer_ratio()) for v in weights]
        total = sum(w)
        expected = sum(weight for a, b, weight in zip(x, y, w) if not (a and b)) / total
        paths = {"scalar": russellrao(x, y, w=weights),
                 "pdist": pdist(np.stack([x, y]), metric="russellrao", w=weights)[0],
                 "cdist": cdist(x[None], y[None], metric="russellrao", w=weights)[0, 0]}
        for name, actual in paths.items():
            f = np.finfo(np.asarray(actual).dtype)
            tolerance = max(4 * Fraction(*f.eps.as_integer_ratio()) * abs(expected),
                            Fraction(*f.smallest_subnormal.as_integer_ratio()) / 2)
            results[f"{key}/{name}"] = bool(np.isfinite(actual) and
                                             abs(Fraction(*actual.as_integer_ratio()) - expected) <= tolerance)

    with np.errstate(all="ignore"):
        for dtype in (np.float16, np.float32, np.float64):
            used = set()
            for exponent in (0, 4, 10, 15, 20, 24, 25, 30, 50, 54, 64, 100, 126, 149, 200, 512, 1022, 1074):
                small = dtype(2.0 ** -exponent)
                if small <= 0 or small.as_integer_ratio() in used:
                    continue
                used.add(small.as_integer_ratio())
                for order, weights in (("large-first", [dtype(1), small]), ("small-first", [small, dtype(1)])):
                    for state in range(16):
                        x = np.array([bool(state & 1), bool(state & 2)])
                        y = np.array([bool(state & 4), bool(state & 8)])
                        measure(f"{dtype.__name__}/{exponent}/{order}/{state}", x, y, np.array(weights))
            for length in (2048, 2049, 4095, 4096, 8191):
                x = np.ones(length, dtype=bool)
                y = x.copy()
                y[-1] = False
                measure(f"{dtype.__name__}/unit/{length}", x, y, np.ones(length, dtype=dtype))
    return scipy.version.git_revision, results


def compare(base, patched):
    for field in ("exercise", "cases", "case_grid_sha256", "oracle_sha256", "upstream"):
        if base[field] != patched[field]:
            raise ValueError(f"Cannot pair results with different {field}")
    before, after = set(base["failures"]), set(patched["failures"])
    return {"cases": base["cases"], "fixed": len(before - after), "newly_incorrect": sorted(after - before),
            "still_incorrect": sorted(after & before), "correct_on_both": base["cases"] - len(before | after)}


def check_wheel(wheel, wheelhouse):
    """Install and exercise the submitted wheel inside the native runner's sandbox."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline/agents"))
    from native_g6 import PYTHON, digest, sandbox

    project = wheel.name.split("-", 1)[0]
    modes = {"numpy": "complex-sign", "scipy": "russell-rao"}
    if project not in modes or not wheel.is_file() or wheel.suffix != ".whl":
        raise ValueError("Use a NumPy or SciPy wheel from the native build receipt.")
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        site = scratch / "site"
        site.mkdir()
        mounts = [("--ro-bind", wheel.resolve(), "/input/" + wheel.name), ("--bind", site, "/site")]
        paths = ["/input/" + wheel.name]
        if project == "scipy":
            dep, = wheelhouse.glob("numpy-*.whl")
            mounts.append(("--ro-bind", dep.resolve(), "/deps/" + dep.name))
            paths.append("/deps/" + dep.name)
        log = scratch / "install.log"
        code = sandbox([PYTHON, "-m", "pip", "install", "--no-deps", "--no-index", "--target=/site", *paths],
                       mounts, log, timeout=180)
        if code:
            raise ValueError(f"Wheel installation failed: {log.read_text()[-400:]}")
        run = [PYTHON, "-I", "-B", "-c", "import sys,runpy; sys.path.insert(0,'/site'); "
               "runpy.run_path('/oracle.py',run_name='__main__')", modes[project]]
        mounts = [("--ro-bind", site, "/site"), ("--ro-bind", Path(__file__).resolve(), "/oracle.py")]
        log = scratch / "results.json"
        if sandbox(run, mounts, log, timeout=300):
            raise ValueError(f"Numerical check failed: {log.read_text()[-400:]}")
        result = json.loads(log.read_bytes())
        result["wheel_sha256"] = digest(wheel)
        result["oracle_sha256"] = digest(Path(__file__))
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="mode", required=True)
    for name in ("complex-sign", "russell-rao"):
        subs.add_parser(name)
    built = subs.add_parser("wheel", help="install and check one exact build in the offline sandbox")
    built.add_argument("wheel", type=Path)
    built.add_argument("--wheelhouse", type=Path, default=Path.home() / ".cache/sievary/native/wheelhouse")
    pair = subs.add_parser("compare")
    pair.add_argument("baseline", type=Path)
    pair.add_argument("patched", type=Path)
    args = parser.parse_args()
    if args.mode == "wheel":
        output = check_wheel(args.wheel, args.wheelhouse)
    elif args.mode == "compare":
        output = compare(json.loads(args.baseline.read_bytes()), json.loads(args.patched.read_bytes()))
    else:
        pin, cases = (complex_sign if args.mode == "complex-sign" else russell_rao)()
        labels = json.dumps(sorted(cases), separators=(",", ":")).encode()
        output = {"exercise": args.mode, "upstream": pin, "case_grid_sha256": hashlib.sha256(labels).hexdigest(),
                  "oracle_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "cases": len(cases), "failures": sorted(key for key, correct in cases.items() if not correct)}
    print(json.dumps(output, sort_keys=True))
