"""Assemble the exact review inputs for an owner decision without writing evidence."""

import argparse
import json
from pathlib import Path
import re
import sys


PIPELINE = Path(__file__).resolve().parents[1]
REPO = PIPELINE.parent
sys.path.insert(0, str(PIPELINE))

from sievary.cli import load_projects  # noqa: E402
from sievary.files import ReviewError, load_candidate  # noqa: E402
from sievary.ledger import candidate_status  # noqa: E402
from sievary.owner import review_packet  # noqa: E402


def candidate_path(root, path):
    if not re.fullmatch(r"SV-[0-9]{4}", str(path)):
        return path
    matches = list((root / "candidates").glob(f"{path}-*"))
    if len(matches) != 1:
        raise ReviewError(f"Expected one candidate directory for {path}, found {len(matches)}")
    return matches[0]


def prepare(root, path):
    schemas = root / "schema"
    projects = load_projects(root)
    candidate = load_candidate(path, schemas)
    metadata = candidate.metadata
    if re.match(r"SV-[0-9]{4}-", path.name) and not path.name.startswith(metadata["id"] + "-"):
        raise ReviewError("The submission ID and candidate directory disagree")
    status = candidate_status(candidate, schemas, projects)
    if not status["owner_review_required"]:
        pending = [f'{gate} {status["gates"][gate]["status"]}'
                   for gate in status["gates"] if gate != "G9" and status["gates"][gate]["status"] != "pass"]
        if not pending and not status["errors"]:
            raise ReviewError(f'{metadata["id"]} already has an owner decision')
        detail = ", ".join(pending) or "unresolved evidence errors"
        raise ReviewError(f'{metadata["id"]} has incomplete technical review: {detail}')

    packet = review_packet(candidate, schemas, projects, status["gates"], status["evidence"])
    # Recheck using a new manifest and target snapshot to catch an intervening change.
    fresh_candidate = load_candidate(path, schemas)
    fresh_projects = load_projects(root)
    latest = candidate_status(fresh_candidate, schemas, fresh_projects)
    project = metadata["target"]["project"]
    expected = {name: item["sha256"] for name, item in packet["artifacts"].items()}
    if latest != status or fresh_candidate.hashes(*expected) != expected or fresh_projects.get(project) != projects.get(project):
        raise ReviewError("Review inputs changed while preparing the packet. Retry from the current tree.")
    return packet


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path, help="submission ID or directory")
    parser.add_argument("--repo-root", type=Path, default=REPO)
    args = parser.parse_args(argv)
    try:
        packet = prepare(args.repo_root, candidate_path(args.repo_root, args.candidate))
    except (ReviewError, OSError) as exc:
        parser.exit(2, f"Owner review packet: {exc}\n")
    print(json.dumps(packet, indent=2, ensure_ascii=True, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
