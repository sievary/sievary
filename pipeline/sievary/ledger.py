"""Compute review status from current, validated evidence."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile

from .evidence import read_record, record_digest
from .files import RestrictedCandidate, ReviewError, candidate_file, json_bytes, load_candidate, read_file
from .gates import intake
from .provenance import verify_runtime


GATES = tuple(f"G{number}" for number in range(10))
REQUIRED_LANES = {"G2": ("a", "b"), "G3": ("a", "refuter"), "G6": ("script", "review")}
BLIND_REFERENCE = {"claimed_expected", "claim_reasoning", "other_lanes", "calibration_outcome"}
REVIEW_AGENT_KINDS = {"codex", "claude"}
G9_CHECKLIST = {"understood_it", "would_want_as_maintainer", "patch_minimal", "evidence_complete", "ok_to_spend_maintainer_time"}
G9_NAMESPACE = "sievary-g9"
G9_PRINCIPAL = "owner"


def allowed_signers_path(schemas):
    """The owner's public signing key, committed by the owner at owner/allowed_signers (ssh-keygen ALLOWED SIGNERS format)."""
    return Path(schemas).parent / "owner" / "allowed_signers"


def g9_signed_payload(record):
    """What the owner's key signs: the record without its digest and signature."""
    content = {key: value for key, value in record.items() if key not in ("record_sha256", "signature")}
    return hashlib.sha256(json_bytes(content)).hexdigest().encode()


def _g9_signature_ok(record, schemas):
    signature, signers = record.get("signature"), allowed_signers_path(schemas)
    if not isinstance(signature, str) or not signature.startswith("-----BEGIN SSH SIGNATURE-----") or not signers.is_file():
        return False
    with NamedTemporaryFile("w", suffix=".sig") as handle:
        handle.write(signature)
        handle.flush()
        try:
            check = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", str(signers), "-I", G9_PRINCIPAL,
                                    "-n", G9_NAMESPACE, "-s", handle.name],
                                   input=g9_signed_payload(record), capture_output=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            return False
    return check.returncode == 0


def _owner_decision(candidate, schemas, records, latest, freshness):
    """(status, summary, decision) for G9. Only a signed decision that saw every current G0-G8 record counts."""
    name = latest.get(("G9", None))
    if name is None:
        return "pending", None, None
    record = records[name]
    result, inputs, metadata = record["result"], record["inputs"], candidate.metadata
    current = {f"evidence/{other}" for other in latest.values() if records[other]["gate"] != "G9"}
    artifacts = {"candidate.yaml", metadata["reproducer"]["path"], "report.md",
                 *(metadata.get("patch", {}).get(key) for key in ("fix", "test") if metadata.get("patch", {}).get(key))}
    if record["agent"]["kind"] != "human" or not inputs.get("packet_sha256"):
        return "inconclusive", "Owner approval requires a decision recorded by the owner.", None
    if not freshness[name] or set(inputs.get("depends_on", [])) != current or not artifacts <= set(inputs["files"]):
        return "inconclusive", "The evidence changed after the owner's decision; it goes back to the owner.", None
    if not _g9_signature_ok(record, schemas):
        return "inconclusive", "The owner decision is not signed by the key in owner/allowed_signers.", None
    decision, checklist = result.get("decision"), result.get("checklist")
    if (record["verdict"] == "pass" and decision == "approve" and isinstance(checklist, dict)
            and set(checklist) == G9_CHECKLIST and all(value is True for value in checklist.values())):
        return "pass", record["summary"], decision
    if record["verdict"] == "fail" and decision == "reject":
        return "fail", record["summary"], decision
    if decision == "revise":
        return "inconclusive", "The owner asked for a revision.", decision
    return "inconclusive", "The owner decision is incomplete.", None
REPORT_WORD_LIMIT = 250


def _fresh_records(candidate, records, active):
    cache = {}

    def current(name, visiting):
        if name in cache:
            return cache[name]
        if name in visiting or name not in records or len(visiting) > len(GATES) * 3:
            return False
        record = records[name]
        inputs = record["inputs"]
        hashes = inputs["files"]
        if "candidate.yaml" not in hashes:
            cache[name] = False
            return False
        try:
            files_match = candidate.hashes(*hashes) == hashes
        except ReviewError:
            files_match = False
        dependencies = inputs.get("depends_on", [])
        cache[name] = files_match and all(
            dependency in hashes and dependency.startswith("evidence/")
            and dependency.removeprefix("evidence/") in active
            and current(dependency.removeprefix("evidence/"), visiting | {name})
            for dependency in dependencies
        )
        return cache[name]

    return {name: current(name, set()) for name in records}


def _read_records(candidate, schemas):
    records = {}
    file_hashes = {}
    errors = []
    directory = candidate_file(candidate.path, "evidence")
    if not directory.exists():
        return records, file_hashes, errors
    if not directory.is_dir():
        raise ReviewError("Candidate evidence must be a directory")
    for path in sorted(directory.glob("*.json")):
        try:
            raw = read_file(path)
            records[path.name] = read_record(path, schemas, candidate.metadata["id"], raw=raw)
            file_hashes[path.name] = hashlib.sha256(raw).hexdigest()
        except ReviewError as exc:
            errors.append({"file": path.name, "error": str(exc)})
    return records, file_hashes, errors


def _g1_verdict(record, candidate):
    result = record["result"]
    provenance = record.get("env", {}).get("provenance")
    if not isinstance(provenance, dict) or provenance.get("kind") not in ("runtime_git_metadata", "review_installations"):
        return "inconclusive"

    def verified(lane, requested):
        receipt = result[lane]
        env = provenance.get(lane, {})
        if not isinstance(env, dict) or not isinstance(receipt, dict) or not isinstance(requested, str):
            return False
        try:
            revision = verify_runtime(env.get("runtime", {}), requested, env.get("build_receipt"))
        except (ReviewError, AttributeError, TypeError, KeyError):
            return False
        return (receipt.get("protocol_valid") is True and isinstance(receipt.get("bug_present"), bool)
                and receipt.get("commit") == revision
                and re.fullmatch(r"[0-9a-f]{64}", str(receipt.get("stdout_sha256"))))

    if not verified("pinned", candidate.metadata["target"]["pinned_commit"]):
        return "inconclusive"
    if result["pinned"]["bug_present"] is False:
        return "fail"
    main = result["main"]
    if (not isinstance(main, dict) or main.get("requested_commit") != main.get("commit")
            or not main.get("head_checked_at") or not verified("main", main.get("requested_commit"))):
        return "inconclusive"
    return "pass" if main["bug_present"] else "fail"


def _agent_review(record):
    agent = record["agent"]
    return (agent["kind"] in REVIEW_AGENT_KINDS and bool(agent.get("model"))
            and bool(record["inputs"].get("packet_sha256")))


def _g6_patch_passes(result):
    if not all(result.get(name) is True for name in
               ("test_fails_before", "test_passes_after", "scope_ok")):
        return False
    neighbors = result.get("neighbor_tests")
    if not isinstance(neighbors, dict) or not neighbors.get("command"):
        return False
    baseline = neighbors.get("baseline_failures")
    patched = neighbors.get("patched_failures")
    if not all(isinstance(failures, list) and all(isinstance(name, str) for name in failures)
               for failures in (baseline, patched)):
        return False
    return neighbors.get("new_failures", []) == [] and set(patched) <= set(baseline)


def _g7_report_passes(record):
    result = record["result"]
    report_hash = record["inputs"]["files"].get("report.md")
    if not report_hash or result.get("report_sha256") != report_hash:
        return False
    words = result["word_count"]
    lint = result["lint"]
    return (type(words) is int and 0 < words <= REPORT_WORD_LIMIT and isinstance(lint, list) and bool(lint)
            and all(isinstance(item, dict) and item.get("ok") is True for item in lint))


def _g8_has_independent_writer(record, records):
    dependencies = (records[path.removeprefix("evidence/")] for path in record["inputs"].get("depends_on", []))
    writers = [dependency["agent"] for dependency in dependencies if dependency["gate"] == "G7"]
    return (len(writers) == 1 and writers[0]["kind"] in REVIEW_AGENT_KINDS
            and writers[0]["kind"] != record["agent"]["kind"])


def _lane_verdict(record, candidate):
    gate = record["gate"]
    agent = record["agent"]
    result = record["result"]
    declared = record["verdict"]
    if gate == "G9":
        return "inconclusive"  # decided only by _owner_decision
    if agent["id"] == candidate.metadata["provenance"]["submitted_by"]:
        return "inconclusive"
    if gate in {"G0", "G1"} and agent["kind"] != "script":
        return "inconclusive"
    if gate == "G1":
        return declared if _g1_verdict(record, candidate) == declared else "inconclusive"
    if gate == "G2":
        blindness = set(record.get("independence", {}).get("blind_to", []))
        if not _agent_review(record):
            return "inconclusive"
        required_blindness = BLIND_REFERENCE if record.get("lane") != "adjudication" else {"claimed_expected", "calibration_outcome"}
        if not required_blindness <= blindness:
            return "inconclusive"
    if gate == "G6":
        lane = record.get("lane")
        if lane not in REQUIRED_LANES[gate]:
            return "inconclusive"
        if (lane == "script" and agent["kind"] != "script") or (lane == "review" and not _agent_review(record)):
            return "inconclusive"
    if gate in {"G7", "G8"} and not _agent_review(record):
        return "inconclusive"
    if declared != "pass":
        return declared
    if gate == "G2" and (result["agrees_with_claim"] is not True or result["agrees_with_library"] is not False):
        return "inconclusive"
    elif gate == "G3":
        if result["contract_violated"] is not True or not result["citations"]:
            return "inconclusive"
        if record.get("lane") == "refuter" and result.get("counterargument_defeated") is not True:
            return "inconclusive"
    elif gate == "G4" and (not result["queries"] or result["fixed_on_main"] is not False):
        return "inconclusive"
    elif gate == "G5" and (result["worth_reporting"] is not True or result["severity"] not in ("S1", "S2", "S3")):
        return "inconclusive"
    elif gate == "G6":
        if lane == "script" and not _g6_patch_passes(result):
            return "inconclusive"
        # The review lane attests minimum supported versions. Inputs it lists as left wrong go into the
        # report as limits; they do not hold the gate when the reviewer still passes the patch.
        if lane == "review" and (result.get("scope_ok") is not True or result.get("unrelated_changes") != []
                                 or result.get("min_versions_ok") is not True):
            return "inconclusive"
    elif gate == "G7" and not _g7_report_passes(record):
        return "inconclusive"
    elif gate == "G8" and not all(result[key] is True for key in ("reproduced", "patch_verified", "report_self_contained")):
        return "inconclusive"
    return declared


def _aggregate_review(gate, lanes, candidate):
    required = REQUIRED_LANES[gate]
    assigned = [lanes[lane] for lane in required if lane in lanes]
    if not assigned:
        return "inconclusive", "Required independent lanes have no current records."
    verdicts = [_lane_verdict(record, candidate) for record in assigned]
    if len(assigned) < len(required):
        return "inconclusive", "An independent review lane is still missing."
    if len({record['agent']['id'] for record in assigned}) != len(required):
        return "inconclusive", "The review lanes identify the same reviewer."
    if gate == "G2" and len({record['agent']['kind'] for record in assigned}) != len(required):
        return "inconclusive", "The reference lanes did not use different model providers."
    if gate == "G6" and "fail" in verdicts:
        failed = next(record for record, verdict in zip(assigned, verdicts) if verdict == "fail")
        return "fail", failed["summary"]
    if len(set(verdicts)) == 1:
        return verdicts[0], None
    if set(verdicts) == {"pass", "fail"} and "adjudication" in lanes:
        review = lanes["adjudication"]
        if review["agent"]["id"] not in {record['agent']['id'] for record in assigned}:
            return _lane_verdict(review, candidate), review["summary"]
    held = "; ".join(f"lane {lane} is {verdict}: {record['summary'].rstrip('.')}"
                     for lane, record, verdict in zip(required, assigned, verdicts) if verdict != "pass")
    return "inconclusive", f"Independent lanes disagree or have an unresolved result ({held})."


def candidate_status(candidate, schemas, projects):
    records, file_hashes, errors = _read_records(candidate, schemas)
    latest = {}
    for name, record in records.items():
        key = record["gate"], record.get("lane")
        if key not in latest or record["attempt"] > records[latest[key]]["attempt"]:
            latest[key] = name
    active = set(latest.values())
    freshness = _fresh_records(candidate, records, active)

    gates, owner_decision = {}, None
    for gate in GATES:
        gate_records = [record for record in records.values() if record["gate"] == gate]
        lanes = {lane: records[name] for (key, lane), name in latest.items()
                 if key == gate and freshness[name]}
        status, summary = "pending", None
        if gate == "G9" and not any(error["file"].startswith("G9-") for error in errors):
            status, summary, owner_decision = _owner_decision(candidate, schemas, records, latest, freshness)
        elif any(error["file"].startswith(f"{gate}-") for error in errors):
            status, summary = "inconclusive", "One or more evidence files could not be validated."
        elif gate_records and not lanes:
            status, summary = "inconclusive", "The latest evidence no longer matches its inputs."
        elif lanes:
            representative = max(lanes.values(), key=lambda record: record["run_at"])
            summary = representative["summary"]
            if gate in REQUIRED_LANES:
                status, qualification = _aggregate_review(gate, lanes, candidate)
                summary = qualification or summary
            elif len(lanes) == 1:
                status = _lane_verdict(representative, candidate)
                if gate == "G8" and status == "pass" and (gates["G7"]["status"] != "pass"
                                                           or not _g8_has_independent_writer(representative, records)):
                    status, summary = "inconclusive", "Cold replay must bind a passing report written by a different model provider."
            else:
                status, summary = "inconclusive", "This gate has competing evidence lanes."
            if gate == "G0" and status == "pass" and not all(intake(candidate, projects)[0].values()):
                status, summary = "inconclusive", "The candidate no longer passes current intake checks."
        gates[gate] = {"status": status, "summary": summary, "records": len(gate_records)}

    metadata = candidate.metadata
    target = metadata["target"]
    gate_states = {gates[gate]["status"] for gate in GATES[:-1]}
    owner = gates["G9"]["status"]
    disposition = "intake"
    if "fail" in gate_states or (gate_states == {"pass"} and owner == "fail"):
        disposition = "rejected"
    elif "inconclusive" in gate_states or errors:
        disposition = "needs_work"
    elif gate_states == {"pass"} and owner == "pass":
        disposition = "sieved"
    elif gate_states == {"pass"} and owner_decision == "revise":
        disposition = "needs_work"  # a stale or unsigned decision instead goes back to the owner
    elif "pass" in gate_states:
        disposition = "in_review"
    evidence = [{"file": name, "gate": record["gate"], "lane": record.get("lane"),
                 "attempt": record["attempt"], "run_at": record["run_at"],
                 "summary": record["summary"], "verdict": record["verdict"],
                 "file_sha256": file_hashes[name], "record_sha256": record_digest(record),
                 "fresh": freshness[name], "current_attempt": name in active}
                for name, record in records.items()]
    return {"id": metadata["id"], "directory": candidate.path.name, "title": metadata["title"],
            "metadata_sha256": hashlib.sha256(candidate.manifest).hexdigest(),
            "project": target["project"], "api": target["api"], "summary": metadata["claim"]["summary"],
            "calibration": "calibration" in metadata, "status": disposition,
            "owner_review_required": (gate_states == {"pass"} and owner not in ("pass", "fail")
                                      and owner_decision != "revise" and not errors),
            "gates": gates, "evidence": evidence, "errors": errors}


def build_ledger(root, schemas, projects):
    candidates = []
    errors = []
    if not root.exists():
        return {"candidates": candidates, "errors": errors}
    if not root.is_dir():
        raise ReviewError(f"Expected a candidate collection directory: {root}")
    for path in sorted(root.glob("SV-*")):
        try:
            candidate = load_candidate(path, schemas)
            candidates.append(candidate_status(candidate, schemas, projects))
        except RestrictedCandidate:
            continue
        except ReviewError as exc:
            errors.append({"directory": path.name, "error": str(exc)})
    return {"candidates": candidates, "errors": errors}
