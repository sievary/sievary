"""Replay selected December 5 cases in a fresh directory; the default is the original 16."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from sievary.files import ReviewError, load_candidate

ROOT = Path(__file__).resolve().parents[1]
BUILDS = Path.home() / ".cache/sievary-w5-20261205"


def runtime_args(number, project, builds, nightlies, *, pinned_commit=None):
    current = builds / "current" / project
    snapshot = current.resolve(strict=True) if current.is_symlink() or current.exists() else None
    if project in {"dask", "networkx", "xarray"}:
        pinned = builds / "snapshots" / f"{project}-{pinned_commit}"
        if not (pinned / "receipt.json").is_file() or not snapshot or not (snapshot / "receipt.json").is_file():
            raise FileNotFoundError(f"Prepare the pinned and current {project} wheel receipts before replaying.")
        return ["--review-root", pinned, "--main-review-root", snapshot,
                "--pinned-build-receipt", pinned / "receipt.json", "--main-build-receipt", snapshot / "receipt.json"]
    if project == "statsmodels":
        pinned = builds / "verified/statsmodels-pinned"
        receipt = builds / "receipts/statsmodels-pinned.json"
        if pinned_commit:
            prepared = builds / "snapshots" / f"statsmodels-{pinned_commit}"
            if (prepared / "receipt.json").is_file():
                pinned, receipt = prepared, prepared / "receipt.json"
        return [
            "--review-root", pinned,
            "--main-review-root", snapshot or builds / "verified/statsmodels-main-clean",
            "--pinned-build-receipt", receipt,
            "--main-build-receipt", snapshot / "receipt.json" if snapshot else builds / "receipts/statsmodels-main-clean.json",
        ]
    pinned = nightlies
    if 9 <= number <= 12:
        pinned = builds / "historical/numpy-1.26.4"
    if number in (15, 16):
        pinned = builds / "historical/scipy-1.17.1"
    main = snapshot or builds / "envs" / project
    return ["--review-root", pinned, "--main-review-root", main]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for candidate copies and receipts")
    parser.add_argument("cases", nargs="*", type=int, metavar="N", help="case numbers in this checkout; default 1–16")
    parser.add_argument("--builds", type=Path, default=BUILDS, help="root containing the prepared builds")
    parser.add_argument("--nightlies", type=Path, default=Path.home() / "sc-review")
    args = parser.parse_args()
    cases = args.cases or list(range(1, 17))
    if any(n < 1 or n > 9999 for n in cases) or len(set(cases)) != len(cases):
        parser.error("Select distinct case numbers between 1 and 9999.")
    inputs = {}
    for number in cases:
        paths = sorted((ROOT / "candidates").glob(f"SV-{number:04d}-*"))
        if len(paths) != 1:
            parser.error(f"Expected one source directory for SV-{number:04d}.")
        inputs[number] = load_candidate(paths[0], ROOT / "schema")
    output = args.output.resolve()
    if output.is_relative_to(ROOT / "candidates"):
        parser.error("Choose an output directory outside the shared candidates.")
    output.mkdir(parents=True, exist_ok=False)
    problem = False
    for number, candidate in inputs.items():
        dest = output / candidate.path.name
        patch = candidate.metadata.get("patch", {})
        files = ["candidate.yaml", candidate.metadata["reproducer"]["path"]]
        files.extend(patch[key] for key in ("fix", "test") if key in patch)
        for name in files:
            data = candidate.read(name)
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        target = candidate.metadata["target"]
        options = runtime_args(
            number, target["project"], args.builds.resolve(), args.nightlies.resolve(),
            pinned_commit=target["pinned_commit"],
        )
        for command, flags in (("gate", ["G0"]), ("reproduce", options)):
            run = subprocess.run([sys.executable, "-m", "sievary", "--repo-root", ROOT, command, dest, *flags],
                                 capture_output=True, text=True)
            if not run.stdout.strip():
                print(f"{candidate.metadata['id']} {command} error: {run.stderr.strip()}", file=sys.stderr)
                problem = True
                break
            record = json.loads(run.stdout)
            print(f"{record['candidate']} {record['gate']} {record['verdict']}  {record['summary']}", flush=True)
            if record["verdict"] == "inconclusive" or (command == "gate" and record["verdict"] != "pass"):
                problem = True
                break
    print(f"Fresh receipts: {output}")
    return int(problem)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ReviewError, ValueError) as error:
        sys.exit(f"Pilot replay failed: {error}")
