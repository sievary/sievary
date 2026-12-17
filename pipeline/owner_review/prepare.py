"""Assemble the exact review inputs for an owner decision without writing evidence."""

import argparse
import hashlib
import json
from pathlib import Path
import sys


PIPELINE = Path(__file__).resolve().parents[1]
REPO = PIPELINE.parent
sys.path.insert(0, str(PIPELINE))

from sievary.cli import load_projects  # noqa: E402
from sievary.evidence import read_record  # noqa: E402
from sievary.files import ReviewError, candidate_file, json_bytes, load_candidate  # noqa: E402
from sievary.ledger import GATES, candidate_status  # noqa: E402


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def prepare(root, path):
    schemas = root / "schema"
    projects = load_projects(root)
    candidate = load_candidate(path, schemas)
    status = candidate_status(candidate, schemas, projects)
    metadata = candidate.metadata
    if not status["owner_review_required"]:
        pending = [f'{gate} {status["gates"][gate]["status"]}'
                   for gate in GATES[:-1] if status["gates"][gate]["status"] != "pass"]
        detail = ", ".join(pending) or "unresolved evidence errors"
        raise ReviewError(f'{metadata["id"]} has incomplete technical review: {detail}')

    patch = metadata.get("patch", {})
    if not patch.get("fix") or not patch.get("test"):
        raise ReviewError("Owner review needs both the implementation and regression test patches")
    names = ("candidate.yaml", metadata["reproducer"]["path"], patch["fix"], patch["test"], "report.md")
    artifacts = {}
    for name in names:
        data = candidate.read(name)
        try:
            content = data.decode("utf-8")
        except UnicodeError as exc:
            raise ReviewError(f"Owner review requires plain UTF-8 text: {name}") from exc
        artifacts[name] = {"sha256": sha256(data), "content": content}
    if not artifacts["report.md"]["content"].strip():
        raise ReviewError("The report is empty")

    evidence = []
    for item in status["evidence"]:
        if item["gate"] == "G9" or not item["current_attempt"] or not item["fresh"]:
            continue
        relative = f'evidence/{item["file"]}'
        content = candidate.read(relative)
        if sha256(content) != item["file_sha256"]:
            raise ReviewError(f"Evidence changed while preparing owner review: {relative}")
        record = read_record(candidate_file(candidate.path, relative), schemas, metadata["id"], raw=content)
        for name, digest in record["inputs"]["files"].items():
            if name in artifacts and artifacts[name]["sha256"] != digest:
                raise ReviewError(f"An owner review artifact changed: {name}")
        evidence.append({
            "path": relative, "file_sha256": item["file_sha256"],
            "record_sha256": item["record_sha256"], "gate": item["gate"], "lane": item["lane"],
            "agent": record["agent"], "verdict": item["verdict"], "summary": item["summary"],
            "run_at": item["run_at"], "dependencies": record["inputs"].get("depends_on", []),
        })

    # Recheck using a new manifest and target snapshot to catch an intervening change.
    fresh_candidate = load_candidate(path, schemas)
    fresh_projects = load_projects(root)
    latest = candidate_status(fresh_candidate, schemas, fresh_projects)
    project = metadata["target"]["project"]
    expected = {name: item["sha256"] for name, item in artifacts.items()}
    if latest != status or fresh_candidate.hashes(*names) != expected or fresh_projects.get(project) != projects.get(project):
        raise ReviewError("Review inputs changed while preparing the packet. Retry from the current tree.")
    packet = {
        "schema": "sievary.owner-review/v0", "candidate": metadata["id"], "title": metadata["title"],
        "target": metadata["target"], "target_policy": projects[project].get("policy_url"),
        "claim": metadata["claim"], "calibration": status["calibration"],
        "state": "awaiting_owner_review", "gates": {gate: status["gates"][gate] for gate in GATES[:-1]},
        "artifacts": artifacts, "evidence": evidence,
    }
    return {**packet, "packet_sha256": sha256(json_bytes(packet))}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--repo-root", type=Path, default=REPO)
    args = parser.parse_args(argv)
    try:
        packet = prepare(args.repo_root, args.candidate)
    except (ReviewError, OSError) as exc:
        parser.exit(2, f"Owner review packet: {exc}\n")
    print(json.dumps(packet, indent=2, ensure_ascii=True, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
