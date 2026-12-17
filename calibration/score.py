"""Print the private calibration table from the current manifests and ledger."""

import argparse
import hashlib
import json
import shlex
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from sievary.cli import load_projects
from sievary.evidence import read_record
from sievary.files import RestrictedCandidate, ReviewError, load_candidate, read_file
from sievary.ledger import GATES, REQUIRED_LANES, candidate_status
from sievary.replay import ENVIRONMENTS


def current_records(candidate, status, schemas):
    records = {}
    for item in status["evidence"]:
        gate = item["gate"]
        if gate not in ("G1", "G2", "G3") or not (item["current_attempt"] and item["fresh"]):
            continue
        path = candidate.path / "evidence" / item["file"]
        raw = read_file(path)
        if hashlib.sha256(raw).hexdigest() != item["file_sha256"]:
            raise ReviewError(f"Evidence changed during scoring: {path.name}")
        record = read_record(path, schemas, status["id"], raw=raw)
        records.setdefault(gate, {})[record.get("lane")] = record
    return records


def verified_runs(record, state):
    """Only report numeric replay outcomes from an effective, verified G1."""
    if state not in {"pass", "fail"}:
        return None, None
    if not record:
        raise ReviewError("The ledger has a decisive G1 without a current record")
    result = record["result"]
    if result["pinned"]["bug_present"] is False:
        return False, None
    return True, result["main"]["bug_present"]


def interpreter_path(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        path = Path(value).expanduser()
    except RuntimeError:
        return None
    # Distinct virtual environments can symlink bin/python to the same executable.
    return path if path.is_absolute() and ".." not in path.parts else None


def pinned_interpreter(record):
    if not record:
        return None
    try:
        argv = shlex.split(record["command"])
    except (KeyError, TypeError, ValueError):
        return None
    if "reproduce" not in argv:
        return None
    root = str(Path.home() / "sc-review")
    for index, arg in enumerate(argv):
        if arg == "--review-root":
            root = argv[index + 1] if index + 1 < len(argv) else ""
        elif arg.startswith("--review-root="):
            root = arg.partition("=")[2]
    root = interpreter_path(root)
    env = record.get("env", {}).get("runner_env")
    if env == "system":
        return Path("/usr/bin/python3")
    return root / env / "bin/python" if root and env in ENVIRONMENTS else None


def review_decision(gate, state, records, pinned):
    """Qualify only decisive ledger verdicts, using the lanes that decided them."""
    if state not in {"pass", "fail"}:
        return state, None
    lanes = [records.get(lane) for lane in REQUIRED_LANES[gate]]
    if all(lanes) and len({record["verdict"] for record in lanes}) > 1:
        lanes.append(records.get("adjudication"))
    if not pinned or any(not record or interpreter_path(record.get("env", {}).get("python")) != pinned
                         for record in lanes):
        return "inconclusive", "A deciding reviewer lacks a matching pinned G1 interpreter."
    return state, None


def review_counts(cases, wanted, count_key):
    counts = {"total": len(cases)}
    for gate in ("G2", "G3"):
        decisions = [case["gates"][gate] for case in cases]
        decided = sum(state in {"pass", "fail"} for state in decisions)
        counts[gate] = {"decided": decided, count_key: decisions.count(wanted), "undecided": len(cases) - decided}
    return counts


def calibration_results(candidate_root):
    schemas = ROOT / "schema"
    projects = load_projects(ROOT)
    cases = {}
    for path in sorted(candidate_root.glob("SV-*")):
        try:
            candidate = load_candidate(path, schemas)
        except RestrictedCandidate:
            continue
        if "calibration" not in candidate.metadata:
            continue
        label = candidate.metadata["calibration"]
        if not label.get("source") or not label.get("known_outcome"):
            raise ReviewError(f"Missing calibration source or outcome in {path.name}")
        status = candidate_status(candidate, schemas, projects)
        if status["errors"]:
            raise ReviewError(f"{path.name} contains invalid evidence: {status['errors']}")
        case_id = status["id"]
        if case_id in cases:
            raise ReviewError(f"Multiple calibration records have ID {case_id}")
        records = current_records(candidate, status, schemas)
        g1 = next(iter(records.get("G1", {}).values()), None)
        gates = {gate: status["gates"][gate]["status"] for gate in ("G1", "G2", "G3")}
        pinned, main = verified_runs(g1, gates["G1"])
        qualifications = {}
        interpreter = pinned_interpreter(g1)
        for gate in ("G2", "G3"):
            gates[gate], reason = review_decision(gate, gates[gate], records.get(gate, {}), interpreter)
            if reason:
                qualifications[gate] = reason
        first_unpassed = next((gate for gate in GATES
                               if gates.get(gate, status["gates"][gate]["status"]) != "pass"), None)
        cases[case_id] = {
            "directory": path.name, "known_outcome": label["known_outcome"], "source": label["source"],
            "pinned_differs": pinned, "main_differs": main, "status": status["status"],
            "gates": gates, "qualifications": qualifications, "first_unpassed_gate": first_unpassed,
        }
    if not cases:
        raise ReviewError("No sourced calibration cases found")

    historical = [case for case in cases.values() if case["known_outcome"] == "real_bug"]
    paired = [case for case in historical if case["pinned_differs"] is not None and case["main_differs"] is not None]
    false_cases = [case for case in cases.values() if case["known_outcome"] == "not_a_bug"]
    summary = {
        "known_real_reviews": review_counts(historical, "pass", "passed"),
        "historical_bugs": {"total": len(historical), "both_revisions_verified": len(paired),
                            "fixed_on_main": sum(case["pinned_differs"] and not case["main_differs"] for case in paired)},
        "known_false": review_counts(false_cases, "fail", "rejected"),
    }
    return {"schema": "sievary.calibration/v0", "cases": cases, "summary": summary}


def print_markdown(results):
    print("| Case | Historical outcome | Pin differs | Main differs | G1 | G2 | G3 | First unpassed | Pipeline |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    discrepancy = {True: "yes", False: "no", None: "unverified"}
    for case_id, case in results["cases"].items():
        row = (
            f"[{case_id}](../candidates/{case['directory']}/candidate.yaml)",
            f"[{case['known_outcome']}]({case['source']})",
            discrepancy[case["pinned_differs"]], discrepancy[case["main_differs"]],
            *(case["gates"][gate] for gate in ("G1", "G2", "G3")), case["first_unpassed_gate"] or "all passed", case["status"],
        )
        print("| " + " | ".join(row) + " |")
    bugs = results["summary"]["historical_bugs"]
    print(f"\nG1 verified both revisions for {bugs['both_revisions_verified']} of {bugs['total']} historical bugs. "
          f"{bugs['fixed_on_main']} reproduced at the pin and had disappeared at the checked main revision.")
    for gate in ("G2", "G3"):
        counts = results["summary"]["known_real_reviews"][gate]
        print(f"{gate} passed {counts['passed']} of {counts['decided']} decided historical cases on their pin "
              f"({counts['undecided']} without a decision).")
    false = results["summary"]["known_false"]
    for gate in ("G2", "G3"):
        tally = false[gate]
        if tally["decided"]:
            print(f"{gate} rejected {tally['rejected']} of {tally['decided']} decided known-false cases "
                  f"({tally['undecided']} without a decision).")
        else:
            print(f"{gate} has no decisive result for the {false['total']} known-false cases yet.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, default=ROOT / "candidates",
                        help="candidate collection containing the receipts to score")
    parser.add_argument("--json", action="store_true", help="emit the same results as structured JSON")
    args = parser.parse_args()
    try:
        results = calibration_results(args.candidates)
        if args.json:
            print(json.dumps(results, ensure_ascii=False, allow_nan=False, separators=(",", ":")))
        else:
            print_markdown(results)
    except (OSError, ReviewError) as error:
        sys.exit(f"Calibration scoring failed: {error}")
