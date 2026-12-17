"""Build the same review packet for the owner and for subsequent ledger checks."""

import hashlib

from .evidence import read_record
from .files import ReviewError, candidate_file, json_bytes


CHECKLIST = {
    "understood_it": "Did you understand the bug and the fix from the report alone?",
    "would_want_as_maintainer": "Would you want this report if you maintained the project?",
    "patch_minimal": "Is the patch minimal, with nothing unrelated?",
    "evidence_complete": "Is the evidence complete enough to trust the claim?",
    "ok_to_spend_maintainer_time": "Is it worth a maintainer's time?",
}
VERDICT = {"approve": "pass", "reject": "fail", "revise": "inconclusive"}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def review_packet(candidate, schemas, projects, gates, receipts):
    metadata = candidate.metadata
    project = metadata["target"]["project"]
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
    for item in receipts:
        if item["gate"] == "G9" or not item["current_attempt"]:
            continue
        if not item["fresh"]:
            raise ReviewError(f'Current evidence is stale: {item["file"]}')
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

    packet = {
        "schema": "sievary.owner-review/v0", "candidate": metadata["id"], "title": metadata["title"],
        "target": metadata["target"], "target_policy": projects[project].get("policy_url"),
        "claim": metadata["claim"], "calibration": "calibration" in metadata,
        "state": "awaiting_owner_review", "gates": {gate: result for gate, result in gates.items() if gate != "G9"},
        "artifacts": artifacts, "evidence": evidence,
    }
    return {**packet, "packet_sha256": sha256(json_bytes(packet))}


def decision_inputs(packet):
    files = {name: item["sha256"] for name, item in packet["artifacts"].items()}
    files.update({item["path"]: item["file_sha256"] for item in packet["evidence"]})
    return {"files": files, "depends_on": sorted(item["path"] for item in packet["evidence"]),
            "packet_sha256": packet["packet_sha256"]}
