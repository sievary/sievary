"""Compare private scientific submissions for shared source records or patch work."""

import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
from itertools import combinations
import json
from pathlib import Path
import re
import subprocess

from sievary.files import RestrictedCandidate, ReviewError, load_candidate

ROOT = Path(__file__).resolve().parents[1]
HUNK = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$")


def origin_key(origin):
    match = re.search(r"https?://[^\s)>]+", origin)
    if not match:
        return origin.strip()
    url = match[0]
    # Two imports of the same registry entry may cite different snapshots.
    return re.sub(r"(/scientific-correctness/(?:tree|blob))/[0-9a-f]{7,40}/(findings/)", r"\1/\2", url)


def changed_hunks(data):
    """Count edited lines for matching file, hunk context and added/removed text."""
    hunks = Counter()
    name, old, context = b"", b"", b""
    remaining_old = remaining_new = 0
    edits = []
    for line in data.splitlines():
        if remaining_old or remaining_new:
            marker = line[:1]
            if marker in (b"+", b"-"):
                edits.append(line)
            remaining_old -= marker in (b" ", b"-")
            remaining_new -= marker in (b" ", b"+")
            if remaining_old < 0 or remaining_new < 0:
                raise ValueError("Invalid unified diff hunk lengths")
            if not (remaining_old or remaining_new) and edits:
                digest = hashlib.sha256(b"\n".join(edits)).digest()
                hunks[(name, context, digest, len(edits))] += 1
                edits = []
        elif line.startswith(b"diff --git "):
            name = old = b""
        elif line.startswith(b"--- "):
            old = line[4:].split(b"\t", 1)[0].removeprefix(b"a/")
        elif line.startswith(b"+++ "):
            new = line[4:].split(b"\t", 1)[0]
            name = old if new == b"/dev/null" else new.removeprefix(b"b/")
        elif match := HUNK.match(line):
            if not name:
                raise ValueError("Missing file header before unified diff hunk")
            remaining_old = int(match[2] if match[2] is not None else 1)
            remaining_new = int(match[4] if match[4] is not None else 1)
            context = match[5].strip()
    if remaining_old or remaining_new:
        raise ValueError("Incomplete unified diff hunk")
    return hunks


@dataclass
class Submission:
    id: str
    project: str
    origin: str
    patch_id: str
    hunks: Counter

    @classmethod
    def read(cls, candidate):
        m = candidate.metadata
        fix = (m.get("patch") or {}).get("fix")
        raw = candidate.read(fix) if fix else b""
        pid = subprocess.run(["git", "patch-id", "--stable"], input=raw, capture_output=True, check=True).stdout.split()
        return cls(m["id"], m["target"]["project"], origin_key(m["provenance"].get("origin", "")),
                   pid[0].decode() if pid else "", changed_hunks(raw))


def overlap(a, b):
    if a.project != b.project:
        return None
    shared = a.hunks & b.hunks
    same_origin = bool(a.origin) and a.origin == b.origin
    same_patch = bool(a.patch_id) and a.patch_id == b.patch_id
    if not (shared or same_origin or same_patch):
        return None
    return {"candidates": [a.id, b.id], "project": a.project, "same_origin": same_origin,
            "same_git_patch_id": same_patch, "shared_hunks": sum(shared.values()),
            "shared_changed_lines": sum(key[3] * n for key, n in shared.items()),
            "shared_files": sorted({key[0].decode("utf-8", "replace") for key in shared})}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=int, nargs="*", help="optional numeric IDs, for example 23 24")
    parser.add_argument("--candidates", type=Path, default=ROOT / "candidates")
    args = parser.parse_args()
    selected = {f"SV-{n:04d}" for n in args.cases}
    submissions, seen, errors = [], set(), []
    for directory in sorted(args.candidates.glob("SV-????-*")):
        if selected and directory.name[:7] not in selected:
            continue
        try:
            candidate = load_candidate(directory, ROOT / "schema")
            seen.add(candidate.metadata["id"])
            if not candidate.metadata.get("calibration"):
                submissions.append(Submission.read(candidate))
        except RestrictedCandidate:
            continue
        except (ReviewError, ValueError, OSError, subprocess.CalledProcessError) as exc:
            errors.append({"directory": directory.name, "error": str(exc)})
    if selected - seen:
        parser.error(f"Unavailable case IDs: {', '.join(sorted(selected - seen))}")
    matches = [result for a, b in combinations(submissions, 2) if (result := overlap(a, b))]
    print(json.dumps({"submissions": len(submissions), "pairs": matches, "errors": errors}, indent=2))
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
