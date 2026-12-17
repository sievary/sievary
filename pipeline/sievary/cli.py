"""Command-line entry point for the private review checkout."""

import argparse
import json
from pathlib import Path
import sys

from .files import ReviewError, load_candidate, load_object, read_file
from .gates import intake, reproduce, run_intake
from .ledger import build_ledger, candidate_status


def load_projects(root):
    path = root / "targets/projects.json"
    return load_object(read_file(path), path)


def _parser():
    parser = argparse.ArgumentParser(description="Sievary scientific correctness review")
    parser.add_argument("--repo-root", type=Path, default=Path.cwd(), help="checkout with schema/ and targets/")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, description in (
        ("validate", "run read-only G0 intake checks"),
        ("gate", "run G0 and record its result"),
        ("reproduce", "replay G1 against verified local runtime revisions"),
        ("status", "derive review status for a candidate"),
    ):
        command = commands.add_parser(name, help=description)
        command.add_argument("candidate", type=Path, help="candidate directory")
        if name == "gate":
            command.add_argument("gate", choices=["G0"])
        if name == "reproduce":
            command.add_argument("--review-root", type=Path, default=Path.home() / "sc-review",
                                 help="directory containing the named local review environments")
            command.add_argument("--main-review-root", type=Path,
                                 help="separate review root for an installed build of current upstream main")
            command.add_argument("--pinned-build-receipt", type=Path,
                                 help="trusted local wheel build receipt for the pinned installation")
            command.add_argument("--main-build-receipt", type=Path,
                                 help="trusted local wheel build receipt for the main installation")
    ledger = commands.add_parser("ledger", help="derive the ledger for a collection of candidates")
    ledger.add_argument("candidate_root", type=Path, nargs="?", help="defaults to the checkout's candidates/")
    return parser


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    args = _parser().parse_args(argv)
    schemas = args.repo_root / "schema"
    code = 0
    try:
        projects = load_projects(args.repo_root)
        if args.command == "ledger":
            payload = build_ledger(args.candidate_root or args.repo_root / "candidates", schemas, projects)
        else:
            candidate = load_candidate(args.candidate, schemas)
            if args.command == "status":
                payload = candidate_status(candidate, schemas, projects)
            elif args.command == "validate":
                checks, _ = intake(candidate, projects)
                failed = [name for name, ok in checks.items() if not ok]
                if failed:
                    raise ReviewError(f"Intake checks failed: {', '.join(failed)}")
                payload = {"candidate": candidate.metadata["id"], "verdict": "pass", "checks": checks}
            else:
                command = ["sievary", *argv]
                if args.command == "gate":
                    path, record = run_intake(candidate, schemas, projects, command)
                else:
                    if args.main_build_receipt is not None and args.main_review_root is None:
                        raise ReviewError("A main build receipt requires --main-review-root")
                    path, record = reproduce(candidate, schemas, projects, args.review_root, command,
                                             main_review_root=args.main_review_root,
                                             pinned_build_receipt=args.pinned_build_receipt,
                                             main_build_receipt=args.main_build_receipt)
                payload = {"path": str(path), "candidate": record["candidate"], "gate": record["gate"],
                           "verdict": record["verdict"], "summary": record["summary"]}
                code = {"pass": 0, "fail": 2, "inconclusive": 3}[record["verdict"]]
        print(json.dumps(payload, ensure_ascii=True, allow_nan=False, sort_keys=True, indent=2))
    except (ReviewError, OSError) as exc:
        print(f"sievary: {exc}", file=sys.stderr)
        return 2
    return code
