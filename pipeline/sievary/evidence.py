"""Append and verify evidence records without rewriting previous attempts."""

from datetime import UTC, datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from .files import ReviewError, candidate_file, json_bytes, load_object, read_file, validate_schema


EVIDENCE_SCHEMA = "evidence.schema.json"
EVIDENCE_PATTERN = re.compile(r"(G[0-9])-([1-9][0-9]{0,9})(?:-([a-z][a-z0-9_]{0,31}))?\.json\Z")


def record_digest(record):
    content = {key: value for key, value in record.items() if key != "record_sha256"}
    return hashlib.sha256(json_bytes(content)).hexdigest()


def read_record(path, schemas, candidate_id, *, raw=None):
    match = EVIDENCE_PATTERN.fullmatch(path.name)
    if not match:
        raise ReviewError("Expected evidence filename <gate>-<attempt>[-<lane>].json")
    record = load_object(read_file(path) if raw is None else raw, path)
    validate_schema(record, schemas / EVIDENCE_SCHEMA)
    gate, attempt, lane = match.groups()
    if (record["gate"], record["attempt"], record.get("lane")) != (gate, int(attempt), lane):
        raise ReviewError("Evidence filename and record disagree")
    if record["candidate"] != candidate_id:
        raise ReviewError("Evidence belongs to another candidate")
    if "record_sha256" in record and record["record_sha256"] != record_digest(record):
        raise ReviewError("Evidence record hash does not match its content")
    return record


def append_record(candidate, schemas, *, gate, verdict, summary, agent, inputs, result, lane=None, **extra):
    if not re.fullmatch(r"G[0-8]", gate):
        raise ReviewError("The pipeline can write evidence for G0 through G8")
    if lane is not None and not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", lane):
        raise ReviewError("Invalid evidence lane")
    directory = candidate_file(candidate.path, "evidence")
    directory.mkdir(exist_ok=True)
    descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        attempts = []
        for filename in os.listdir(descriptor):
            match = EVIDENCE_PATTERN.fullmatch(filename)
            if match and match[1] == gate and match[3] == lane:
                attempts.append(int(match[2]))
        attempt = max(attempts, default=0) + 1
        suffix = f"-{lane}" if lane is not None else ""
        name = f"{gate}-{attempt}{suffix}.json"
        if not EVIDENCE_PATTERN.fullmatch(name):
            raise ReviewError("Evidence attempt number exceeds the file format")
        record = {
            "schema": "sievary.evidence/v0", "candidate": candidate.metadata["id"],
            "gate": gate, "attempt": attempt, "verdict": verdict, "summary": summary,
            "run_at": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "agent": agent, "inputs": inputs, "result": result, **extra,
        }
        if lane is not None:
            record["lane"] = lane
        record["record_sha256"] = record_digest(record)
        validate_schema(record, schemas / EVIDENCE_SCHEMA)
        content = (json.dumps(record, ensure_ascii=True, allow_nan=False, sort_keys=True, indent=2) + "\n").encode()
        with NamedTemporaryFile(dir=directory, prefix=".record-") as temporary:
            temporary.write(content)
            temporary.flush()
            os.fchmod(temporary.fileno(), 0o644)
            os.fsync(temporary.fileno())
            os.link(Path(temporary.name).name, name, src_dir_fd=descriptor, dst_dir_fd=descriptor)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return directory / name, record


def append_script_record(candidate, schemas, *, inputs, **details):
    return append_record(candidate, schemas, agent={"kind": "script", "id": "sievary-cli"},
                         inputs={"files": inputs}, **details)
