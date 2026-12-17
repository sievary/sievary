"""Record the owner's G9 decision for one candidate. Run it yourself in a terminal.

It rebuilds the owner review packet, asks the five checklist questions from
docs/process-standard.md (G9), signs the decision with your SSH key (ssh-keygen -Y sign,
namespace sievary-g9) and writes evidence/G9-N.json. The ledger counts the decision only if
the signature verifies against owner/allowed_signers and the record still covers every
current G0-G8 record and the reviewed files. Use a key agents cannot use: a hardware key
(ssh-keygen -t ed25519-sk -O verify-required) or a passphrase key never added to ssh-agent.
"""

import argparse
from datetime import UTC, datetime
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile

PIPELINE = Path(__file__).resolve().parents[1]
REPO = PIPELINE.parent
sys.path.insert(0, str(PIPELINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from prepare import prepare  # noqa: E402
from sievary.evidence import record_digest  # noqa: E402
from sievary.files import ReviewError, candidate_file, load_candidate, validate_schema  # noqa: E402
from sievary.ledger import G9_NAMESPACE, _g9_signature_ok, allowed_signers_path, g9_signed_payload  # noqa: E402

CHECKLIST = (
    ("understood_it", "Did you understand the bug and the fix from the report alone?"),
    ("would_want_as_maintainer", "Would you want this report if you maintained the project?"),
    ("patch_minimal", "Is the patch minimal, with nothing unrelated?"),
    ("evidence_complete", "Is the evidence complete enough to trust the claim?"),
    ("ok_to_spend_maintainer_time", "Is it worth a maintainer's time?"),
)
VERDICT = {"approve": "pass", "reject": "fail", "revise": "inconclusive"}


def ask(prompt, choices):
    while True:
        answer = input(f"{prompt} [{'/'.join(choices)}] ").strip().lower()
        if answer in choices:
            return answer


def record_for(packet, checklist, decision, note):
    files = {name: item["sha256"] for name, item in packet["artifacts"].items()}
    files.update({item["path"]: item["file_sha256"] for item in packet["evidence"]})
    summary = {"approve": "The owner approved the report for forwarding.",
               "reject": "The owner rejected the candidate.",
               "revise": "The owner asked for a revision."}[decision]
    record = {
        "schema": "sievary.evidence/v0", "candidate": packet["candidate"], "gate": "G9",
        "verdict": VERDICT[decision], "summary": summary,
        "run_at": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "agent": {"kind": "human", "id": "owner"},
        "inputs": {"files": files, "depends_on": sorted(item["path"] for item in packet["evidence"]),
                   "packet_sha256": packet["packet_sha256"]},
        "command": "pipeline/owner_review/decide.py",
        "result": {"checklist": checklist, "decision": decision, "note": note},
    }
    return record


def sign(payload, key):
    """ssh-keygen prompts on the terminal for a touch, PIN or passphrase as the key requires."""
    run = subprocess.run(["ssh-keygen", "-Y", "sign", "-f", str(key), "-n", G9_NAMESPACE],
                         input=payload, stdout=subprocess.PIPE, check=False)
    if run.returncode != 0 or not run.stdout.startswith(b"-----BEGIN SSH SIGNATURE-----"):
        raise ReviewError("ssh-keygen could not sign the decision; nothing was recorded")
    return run.stdout.decode()


def write_record(candidate_path, schemas, record, key):
    directory = candidate_file(candidate_path, "evidence")
    descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        attempts = [int(m[1]) for name in os.listdir(descriptor) if (m := re.fullmatch(r"G9-(\d+)\.json", name))]
        record["attempt"] = max(attempts, default=0) + 1
        record["signature"] = sign(g9_signed_payload(record), key)
        if not _g9_signature_ok(record, schemas):
            raise ReviewError("Signature did not match the enrolled owner key. No decision was recorded.")
        record["record_sha256"] = record_digest(record)
        validate_schema(record, schemas / "evidence.schema.json")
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--key", type=Path, required=True, help="your private signing key (its public half is in owner/allowed_signers)")
    parser.add_argument("--repo-root", type=Path, default=REPO)
    args = parser.parse_args(argv)
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        parser.exit(2, "decide.py records your own decision; run it yourself in a terminal.\n")
    if not allowed_signers_path(args.repo_root / "schema").is_file():
        parser.exit(2, "No owner key enrolled. Run pipeline/owner_review/enroll.py with your public key first.\n")
    try:
        packet = prepare(args.repo_root, args.candidate)
    except (ReviewError, OSError) as exc:
        parser.exit(2, f"Not ready for a decision: {exc}\n")

    print(f"\n{packet['candidate']}: {packet['title']}")
    print(f"Report: {args.candidate / 'report.md'}")
    print(f"Packet: {packet['packet_sha256']}\n")
    checklist = {key: ask(question, ("y", "n")) == "y" for key, question in CHECKLIST}
    decision = ask("Decision", tuple(VERDICT))
    if decision == "approve" and not all(checklist.values()):
        parser.exit(2, "Approval needs yes to all five questions. Run again and choose revise or reject.\n")
    note = input("Note (required unless you approve): ").strip()
    if decision != "approve" and not note:
        parser.exit(2, "A rejection or revision needs a note saying why.\n")
    confirm = input("Type the first 8 characters of the packet hash to sign: ").strip().lower()
    if confirm != packet["packet_sha256"][:8]:
        parser.exit(2, "The hash did not match; nothing was recorded.\n")

    # The packet must not have changed while you were answering.
    if prepare(args.repo_root, args.candidate)["packet_sha256"] != packet["packet_sha256"]:
        parser.exit(2, "The candidate changed while you were deciding; nothing was recorded. Run again.\n")
    candidate = load_candidate(args.candidate, args.repo_root / "schema")
    try:
        path = write_record(candidate.path, args.repo_root / "schema", record_for(packet, checklist, decision, note), args.key)
    except ReviewError as exc:
        parser.exit(2, f"{exc}\n")
    print(f"Recorded {path.relative_to(candidate.path.parent.parent)}")


if __name__ == "__main__":
    main()
