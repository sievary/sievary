"""Record a personal G9 decision in a trusted Sievary checkout.

Review the report, patches and evidence before deciding. Nothing is sent upstream.
"""

import argparse
from datetime import UTC, datetime
import fcntl
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile

PIPELINE = Path(__file__).resolve().parents[1]
REPO = PIPELINE.parent
sys.path.insert(0, str(PIPELINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from prepare import candidate_path, prepare  # noqa: E402
from sievary.evidence import record_digest  # noqa: E402
from sievary.files import ReviewError, candidate_file, validate_schema  # noqa: E402
from sievary.owner import CHECKLIST, VERDICT, decision_inputs  # noqa: E402


def ask(prompt, choices):
    while True:
        answer = input(f"{prompt} [{'/'.join(choices)}] ").strip().lower()
        if answer in choices:
            return answer


def record_for(packet, checklist, decision, note):
    summary = {"approve": "The owner approved the report for forwarding.",
               "reject": "The owner rejected the candidate.",
               "revise": "The owner asked for a revision."}[decision]
    record = {
        "schema": "sievary.evidence/v0", "candidate": packet["candidate"], "gate": "G9",
        "verdict": VERDICT[decision], "summary": summary,
        "run_at": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "agent": {"kind": "human", "id": "owner"},
        "inputs": decision_inputs(packet),
        "command": "pipeline/owner_review/decide.py",
        "result": {"checklist": checklist, "decision": decision, "note": note},
    }
    return record


def write_record(root, path, record):
    directory = candidate_file(path, "evidence")
    descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        # Recheck under the same lock used by the technical gates and other owner sessions.
        current = prepare(root, path)
        if current["candidate"] != record["candidate"] or decision_inputs(current) != record["inputs"]:
            raise ReviewError("The submission changed during review. Please review it again.")
        attempts = [int(m[1]) for name in os.listdir(descriptor) if (m := re.fullmatch(r"G9-(\d+)\.json", name))]
        record["attempt"] = max(attempts, default=0) + 1
        record["record_sha256"] = record_digest(record)
        validate_schema(record, root / "schema/evidence.schema.json")
        name = f"G9-{record['attempt']}.json"
        content = (json.dumps(record, ensure_ascii=True, allow_nan=False, sort_keys=True, indent=2) + "\n").encode()
        with NamedTemporaryFile(dir=directory, prefix=".record-") as temporary:  # complete file or none
            temporary.write(content)
            temporary.flush()
            os.fchmod(temporary.fileno(), 0o644)
            os.fsync(temporary.fileno())
            os.link(Path(temporary.name).name, name, src_dir_fd=descriptor, dst_dir_fd=descriptor)  # never overwrites
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return directory / name


def review(packet, path):
    print(f"\n{packet['candidate']} — {packet['title']}")
    print(f"Review the report, both patches and the evidence in {path.resolve()}.")
    print("Only the owner should answer. Press Ctrl+C to cancel.\n")
    checklist = {name: ask(question, ("y", "n")) == "y" for name, question in CHECKLIST.items()}
    choices = tuple(VERDICT) if all(checklist.values()) else ("reject", "revise")
    decision = ask("Decision", (*choices, "cancel"))
    if decision == "cancel":
        return None
    note = ""
    if decision != "approve":
        note = input("Reason (will be public): ").strip()
        if not note:
            raise ReviewError("A rejection or revision needs a reason.")
    return record_for(packet, checklist, decision, note)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path, help="submission ID or directory")
    parser.add_argument("--repo-root", type=Path, default=REPO)
    args = parser.parse_args(argv)
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        parser.exit(2, "Run this command yourself in a terminal to record your decision.\n")
    try:
        path = candidate_path(args.repo_root, args.candidate)
        packet = prepare(args.repo_root, path)
        record = review(packet, path)
        if record is None:
            print("Cancelled. Nothing was recorded.")
            return
        saved = write_record(args.repo_root, path, record)
    except (KeyboardInterrupt, EOFError):
        parser.exit(2, "\nReview interrupted.\n")
    except (ReviewError, OSError) as exc:
        parser.exit(2, f"Owner review: {exc}\n")
    print(f"Recorded {saved.resolve()}. Nothing was sent upstream.")


if __name__ == "__main__":
    main()
