"""Replay candidate predicates against the verified wheels of a stable-release snapshot."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

from sievary.files import RestrictedCandidate, ReviewError, load_candidate
from sievary.gates import parse_protocol
from sievary.provenance import verify_release_runtime
from sievary.replay import run_reproducer

ROOT = Path(__file__).resolve().parents[1]


def check(candidate, root, distributions):
    project = candidate.metadata["target"]["project"]
    artifact = distributions.get(project, {})
    if not artifact.get("installed_record_sha256"):
        raise ReviewError(f"Missing verified release for {project}")
    source = candidate.read(candidate.metadata["reproducer"]["path"])
    replay = run_reproducer(source, distribution=project, environment="sp", review_root=root,
                            timeout=120, verify_build=True)
    runtime = (replay.environment or {}).get("runtime", {})
    verify_release_runtime(project, runtime, artifact)
    record = {"id": candidate.metadata["id"], "calibration": bool(candidate.metadata.get("calibration")),
            "project": project, "version": artifact["version"], "wheel_sha256": artifact["sha256"],
            "reproducer_sha256": hashlib.sha256(source).hexdigest(), "runtime": runtime,
            "execution": {"exit": replay.returncode, "timed_out": replay.timed_out,
                          "stdout_sha256": replay.stdout_sha256, "stderr_sha256": replay.stderr_sha256}}
    try:
        record["measurement"] = parse_protocol(replay)
    except ReviewError as exc:
        record["error"] = str(exc)
        record["stderr_tail"] = replay.stderr.splitlines()[-8:]
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("releases", type=Path, help="release root prepared with build_releases.py")
    parser.add_argument("output", type=Path, help="new JSON evidence file")
    parser.add_argument("cases", type=int, nargs="*", help="numeric case IDs, defaults to all local cases")
    args = parser.parse_args()
    manifest = (args.releases / "summary.json").read_bytes()
    distributions = json.loads(manifest)["distributions"]
    cases = {f"SV-{n:04d}" for n in args.cases}
    directories = sorted((ROOT / "candidates").glob("SV-????-*"))
    if cases - {p.name[:7] for p in directories}:
        parser.error("One or more requested case IDs do not exist")
    if args.output.exists():
        parser.error("Choose a fresh output file")
    records, errors = [], {}
    for directory in directories:
        if cases and directory.name[:7] not in cases:
            continue
        try:
            candidate = load_candidate(directory, ROOT / "schema")
            record = check(candidate, args.releases, distributions)
            records.append(record)
            outcome = record.get("measurement", {}).get("bug_present", record.get("error"))
            print(record["id"], record["project"], record["version"], outcome, flush=True)
            if "error" in record:
                errors[record["id"]] = record["error"]
        except RestrictedCandidate:
            continue
        except (ReviewError, OSError, ValueError) as exc:
            errors[directory.name[:7]] = str(exc)
            print(directory.name[:7], str(exc), file=sys.stderr, flush=True)
    with args.output.open("x") as stream:
        json.dump({"as_of": datetime.now(timezone.utc).isoformat(),
                   "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
                   "cases": records, "errors": errors}, stream, indent=2)
        stream.write("\n")
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
