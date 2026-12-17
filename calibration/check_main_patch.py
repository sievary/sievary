"""Run the existing patch checker on a private copy pinned to the live main commit."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import mkdtemp
from urllib.parse import unquote, urlsplit

import yaml

from sievary.cli import load_projects
from sievary.evidence import read_record
from sievary.files import load_candidate
from sievary.gates import fetch_main
from wheel_receipts import verify_installation


REPO = Path(__file__).resolve().parents[1]
SCHEMAS = REPO / "schema"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("review_root", type=Path, help="trusted installation of this project's current main")
    parser.add_argument("output", type=Path, help="new JSON file for this non-gating receipt")
    parser.add_argument("--work-root", type=Path, default=Path.home() / ".cache/sievary/main-execution")
    parser.add_argument("--build-receipt", type=Path, help="source-build attestation for a wheel without a runtime Git ID")
    args = parser.parse_args()
    cand = load_candidate(args.candidate, SCHEMAS)
    meta, target = cand.metadata, cand.metadata["target"]
    policy = load_projects(REPO).get(target["project"], {})
    if policy.get("repo") != target["repo"] or policy.get("opt_out"):
        parser.error("The candidate must target an enabled upstream project.")
    if args.output.exists():
        parser.error("Choose a new receipt path to preserve the earlier execution.")
    revision, checked = fetch_main(target["repo"])
    envdir = args.review_root.resolve() / meta["reproducer"]["runner_env"]
    dist, = envdir.glob(f"lib/python*/site-packages/{target['project']}-*.dist-info")
    archive = urlsplit(json.loads((dist / "direct_url.json").read_bytes())["url"])
    if archive.scheme != "file" or archive.netloc:
        parser.error("The trusted installation must identify its local wheel archive.")
    wheel = Path(unquote(archive.path))
    installation = verify_installation(wheel, dist)

    args.work_root.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(prefix=f"{meta['id']}-", dir=args.work_root)).resolve()
    isolated = work / cand.path.name
    isolated.mkdir()
    patch = meta["patch"]
    files = [meta["reproducer"]["path"], patch["test"], patch["fix"]]
    hashes = cand.hashes("candidate.yaml", *files)
    for name in files:
        path = isolated / name
        path.parent.mkdir(exist_ok=True, parents=True)
        data = cand.read(name)
        if hashlib.sha256(data).hexdigest() != hashes[name]:
            raise ValueError("A submitted file changed while the diagnostic copy was being prepared.")
        path.write_bytes(data)
    diagnostic = {**meta, "target": {**target, "pinned_commit": revision}}
    (isolated / "candidate.yaml").write_text(yaml.safe_dump(diagnostic, sort_keys=False))
    cli = [sys.executable, "-m", "sievary", "--repo-root", str(REPO)]
    reproduce = [*cli, "reproduce", str(isolated), "--review-root", str(args.review_root.resolve()),
                 "--main-review-root", str(args.review_root.resolve())]
    if args.build_receipt:
        reproduce += ["--pinned-build-receipt", str(args.build_receipt), "--main-build-receipt", str(args.build_receipt)]
    commands = [[*cli, "gate", str(isolated), "G0"], reproduce,
                [sys.executable, str(REPO / "pipeline/agents/g6.py"), str(isolated),
                 "--review-root", str(args.review_root.resolve())]]
    with (work / "commands.log").open("w") as log:
        for command in commands:
            subprocess.run(command, env={**os.environ, "SIEVARY_RUNS": str(work / "runs")},
                           cwd=REPO, stdout=log, stderr=subprocess.STDOUT, check=True)
    g1 = read_record(isolated / "evidence/G1-1.json", SCHEMAS, meta["id"])
    g6 = read_record(isolated / "evidence/G6-1-script.json", SCHEMAS, meta["id"])
    if any(g1["result"][lane]["commit"] != revision for lane in ("pinned", "main")):
        raise ValueError("The authenticated reproducer did not run on the requested main revision.")
    result = g6["result"]
    config = result.get("pytest_config")
    if config and config["commit"] != revision:
        raise ValueError("The pytest configuration differs from the tested main revision.")
    if load_candidate(cand.path, SCHEMAS).hashes(*hashes) != hashes:
        raise ValueError("The canonical submission changed during the independent run.")
    final_head, finished = fetch_main(target["repo"])
    neighbors = result.get("neighbor_tests", {})
    receipt = {
        "purpose": "Independent main execution for owner review", "candidate": meta["id"],
        "repo": target["repo"], "main_commit": revision, "main_checked_at": checked,
        "main_after_run": final_head, "main_rechecked_at": finished, "submission_sha256": hashes,
        "diagnostic_manifest_sha256": hashlib.sha256((isolated / "candidate.yaml").read_bytes()).hexdigest(),
        "reproducer_wheel": {"filename": wheel.name, **installation}, "pytest_config": config,
        "verdict": g6["verdict"], "summary": g6["summary"],
        "selected": {phase: data["counts"] for phase, data in result.get("regression_test", {}).items()},
        "neighbors": {k: neighbors[k] for k in ("baseline_counts", "patched_counts", "new_failures", "lost_tests")
                      if k in neighbors},
        "g1_record_sha256": g1["record_sha256"], "g6_record_sha256": g6["record_sha256"],
        "junit_sha256": result.get("junit_sha256", result.get("build_receipt", {}).get("junit_sha256", {})),
        "retained_work": str(work).replace(str(Path.home()), "~", 1),
    }
    if build := result.get("build_receipt"):
        receipt["tested_native_wheels"] = {phase: value["wheel_sha256"] for phase, value in build["phases"].items()}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as output:
        output.write(json.dumps(receipt, indent=2) + "\n")
    print(f"{meta['id']} {g6['verdict']} {revision[:12]} {args.output}")
    return 0 if final_head == revision and g6["verdict"] == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())
