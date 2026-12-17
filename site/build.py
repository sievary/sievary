"""Build the private preview from the pipeline's read-only ledger and input files."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from documents import render_document
from render import GATES, contribute, detail, overview, process


SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
sys.path.insert(0, str(ROOT / "pipeline"))
from sievary.evidence import EVIDENCE_PATTERN, read_record  # noqa: E402
from sievary.files import ReviewError, load_object, read_file  # noqa: E402


ID = re.compile(r"SV-[0-9]{4}\Z")
SLUG = re.compile(r"SV-[0-9]{4}-[a-z0-9]+(?:-[a-z0-9]+)*\Z")
GATE_STATES = {"pending", "pass", "fail", "inconclusive", "stale"}
STATES = {
    "intake": "intake",
    "in_review": "in-review",
    "needs_work": "needs-work",
    "rejected": "rejected",
    "blocked": "blocked",
    "awaiting_owner": "awaiting-owner",
    "sieved": "owner-approved",
    "forwarded": "forwarded",
    "resolved": "resolved",
}
PROCESS_DOCS = {
    "docs/process-standard.md": "Process standard",
    "docs/agents.md": "Reviewer roles",
    "docs/severity.md": "Severity rubric",
    "docs/report-template.md": "Maintainer report template",
    "docs/research/prior-art.md": "Prior research and lessons",
}
CONTRIBUTE_DOCS = {
    "docs/contributing.md": "Contributor guide",
    "targets/README.md": "Starter tasks and project policies",
}
LINKED_DOCS = {
    "AGENTS.md": "Working rules and coordination",
    "targets/projects.json": "Target registry",
    "schema/candidate.schema.json": "Candidate schema",
    "pipeline/README.md": "Review CLI guide",
    ".github/workflows/intake.yml.disabled": "Inactive intake workflow",
    ".github/ISSUE_TEMPLATE/candidate.yml": "Candidate intake form",
    ".github/pull_request_template.md": "Review handoff template",
}


def pipeline_ledger(root, candidates):
    command = [sys.executable, "-m", "sievary", "ledger", str(candidates)]
    result = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False,
                            env={**os.environ, "PYTHONPATH": str(root / "pipeline")})
    try:
        data = json.loads(result.stdout)
    except ValueError as exc:
        raise ReviewError(f"Pipeline ledger did not emit JSON. {result.stderr.strip()}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("candidates"), list):
        raise ReviewError("Pipeline ledger did not emit a candidate array")
    return data


def optional_file(path):
    if path.exists() or path.is_symlink():
        return read_file(path).decode("utf-8")
    return ""


def display_records(row, folder, id_, schemas):
    records = {gate: [] for gate, _, _ in GATES}
    evidence = folder / "evidence"
    if evidence.is_symlink():
        raise ReviewError(f"Expected a local evidence directory for {id_}")
    for entry in row.get("evidence", []):
        filename = entry["file"]
        if not EVIDENCE_PATTERN.fullmatch(filename):
            raise ReviewError(f"Unexpected evidence name for {id_}")
        path = evidence / filename
        content = read_file(path)
        if entry["file_sha256"] != hashlib.sha256(content).hexdigest():
            raise ReviewError(f"Evidence changed during build for {id_}: {filename}")
        record = read_record(path, schemas, id_, raw=content)
        freshness = "Inputs changed" if not entry.get("fresh") else (
            "Current attempt" if entry.get("current_attempt") else "Earlier attempt"
        )
        records[record["gate"]].append({
            "record": record, "freshness": freshness, "record_sha256": entry["record_sha256"],
        })
    for group in records.values():
        group.sort(key=lambda item: (item["record"]["attempt"], item["record"].get("lane", "")), reverse=True)
    return records


def candidate_entry(row, candidates, schemas):
    id_, basename = row["id"], row["directory"]
    if not ID.fullmatch(id_) or not SLUG.fullmatch(basename) or not basename.startswith(id_ + "-"):
        raise ReviewError("Invalid candidate name in ledger")
    folder = candidates / basename
    if folder.is_symlink():
        raise ReviewError(f"Expected a local candidate directory for {id_}")
    path = folder / "candidate.yaml"
    content = read_file(path)
    metadata = load_object(content, path, is_yaml=True)
    if metadata.get("security") is not False:
        return None
    if row.get("security") is True:
        return None
    if row["id"] != metadata.get("id") or row["title"] != metadata.get("title"):
        raise ReviewError(f"Candidate metadata changed during build for {id_}")
    if row["metadata_sha256"] != hashlib.sha256(content).hexdigest():
        raise ReviewError(f"Candidate metadata changed during build for {id_}")
    records = display_records(row, folder, id_, schemas)
    gates = {}
    for gate, _, _ in GATES:
        source = row["gates"].get(gate, {})
        state = source.get("status", "pending")
        gates[gate] = {
            "state": state if state in GATE_STATES else "unverified",
            "reason": source.get("summary"),
            "records": records[gate],
        }
    state = STATES.get(row["status"], "unverified")
    if row.get("owner_review_required") is True and row["status"] == "in_review":
        state = "awaiting-owner"
    return {
        "id": id_, "title": metadata["title"], "target": metadata["target"],
        "claim": metadata["claim"], "calibration": metadata.get("calibration"),
        "state": state, "gates": gates,
        "report": optional_file(folder / "report.md"),
        "patches": candidate_patches(metadata, folder),
    }


def candidate_patches(metadata, folder):
    patches = []
    for kind, label in (("fix", "Implementation patch"), ("test", "Regression test patch")):
        name = metadata.get("patch", {}).get(kind)
        if name is None:
            continue
        path = Path(name)
        if len(path.parts) != 2 or path.parts[0] != "patch" or path.name == "..":
            raise ReviewError("Expected a patch in the candidate patch directory")
        if (folder / "patch").is_symlink():
            raise ReviewError("Expected a local patch directory")
        patches.append((label, optional_file(folder / path)))
    return patches


def install_sources(root, output):
    documents = {**PROCESS_DOCS, **CONTRIBUTE_DOCS, **LINKED_DOCS}
    routes = {
        name: f"sources/{name}.html" for name in documents if (root / name).is_file()
    }
    for name, route in routes.items():
        content = read_file(root / name).decode("utf-8")
        section = "process" if name in PROCESS_DOCS else "contribute"
        write_page(output / route, render_document(content, name, documents[name], routes, section))
    return routes


def write_page(path, markup):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(markup, encoding="utf-8")


def build(root, candidates, output, ledger):
    output.mkdir(parents=True, exist_ok=True)
    entries = []
    seen = set()
    issues = len(ledger.get("errors", []))
    for row in ledger["candidates"]:
        try:
            entry = candidate_entry(row, candidates, root / "schema")
        except (ReviewError, KeyError, TypeError, UnicodeError) as exc:
            print(f"Candidate omitted from preview: {exc}", file=sys.stderr)
            issues += 1
            continue
        if entry is None:
            continue
        if entry["id"] in seen:
            raise ReviewError(f'Duplicate candidate id in ledger: {entry["id"]}')
        seen.add(entry["id"])
        entries.append(entry)
    entries.sort(key=lambda entry: entry["id"])
    warning = "The pipeline could not read every candidate. Check the ledger locally and rebuild." if issues else ""

    shutil.copytree(SITE / "assets", output / "assets")
    routes = install_sources(root, output)
    process_docs = [(routes[name], label) for name, label in PROCESS_DOCS.items() if name in routes]
    write_page(output / "index.html", overview(entries, warning=warning))
    write_page(output / "process.html", process(process_docs, entries))
    write_page(output / "contribute.html", contribute(routes))
    for entry in entries:
        write_page(output / "candidates" / f'{entry["id"].lower()}.html', detail(entry))
    return len(entries)


def update_output(staging, output):
    """Replace only files the previous build recorded as outputs."""
    if output.is_symlink():
        raise ReviewError("The preview directory cannot be a symlink")
    manifest = output / ".sievary-preview.json"
    previous = []
    if manifest.exists() or manifest.is_symlink():
        previous = load_object(read_file(manifest), manifest)["files"]
    elif output.is_dir() and any(output.iterdir()):
        raise ReviewError("Choose an empty directory or an existing Sievary preview")
    files = sorted(path.relative_to(staging) for path in staging.rglob("*") if path.is_file())
    for relative in set(files) | {Path(path) for path in previous}:
        if relative.is_absolute() or ".." in relative.parts or relative == Path("."):
            raise ReviewError("Invalid path in the preview manifest")
        path = output / relative
        if path.is_symlink() or any(parent.is_symlink() for parent in path.parents if parent != output.parent):
            raise ReviewError("The preview cannot write through a symlink")
    for relative in files:
        dst = output / relative
        dst.parent.mkdir(parents=True, exist_ok=True)
        (staging / relative).replace(dst)
    for stale in set(map(Path, previous)) - set(files):
        (output / stale).unlink(missing_ok=True)
    stage_manifest = staging / manifest.name
    stage_manifest.write_text(json.dumps({"files": [str(path) for path in files]}, indent=2) + "\n")
    stage_manifest.replace(manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=SITE / "_build")
    parser.add_argument("--candidates", type=Path, default=ROOT / "candidates")
    args = parser.parse_args()
    output, candidates = args.output.absolute(), args.candidates.resolve()
    try:
        ledger = pipeline_ledger(ROOT, candidates)
        output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".sievary-preview-", dir=output.parent) as path:
            staging = Path(path)
            count = build(ROOT, candidates, staging, ledger)
            update_output(staging, output)
    except (ReviewError, OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"Preview build failed: {exc}\n")
    print(f"Built {count} candidate pages in {output}")


if __name__ == "__main__":
    main()
