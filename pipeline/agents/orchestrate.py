"""Run the agent gates over candidates in dependency order, two runs at a time.

Usage:
  .venv/bin/python pipeline/agents/orchestrate.py [candidate_dir ...] [--stage review|triage|report|replay|all] [--force]

Stages (per candidate, each only if everything before it passed):
  review : G2 lanes a (codex) and b (claude), G3 lanes a (claude) and refuter (codex), G4 (codex)
  triage : G5 (claude)
  report : G7 (codex)
  replay : G8 (claude; the family that did not write the report)

A gate/lane that already has a latest record is skipped unless --force.
G1 must have passed (W2's script) before review; without a G1 record the
candidate is skipped and reported, never assumed.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
from run_gate import latest_evidence  # noqa: E402
from sievary.cli import load_projects  # noqa: E402
from sievary.files import load_candidate  # noqa: E402
from sievary.ledger import REQUIRED_LANES, candidate_status  # noqa: E402

PY = str(REPO / ".venv/bin/python")
REVIEW = [("G2", "a", "codex"), ("G2", "b", "claude"), ("G3", "a", "claude"), ("G3", "refuter", "codex"), ("G4", "a", "codex")]
TRIAGE = [("G5", "a", "claude")]
PATCH = [("G6", "review", "claude")]  # the G6 script lane is g6.py
REPORT = [("G7", "a", "codex")]
REPLAY = [("G8", "a", "claude")]


ORDER = [f"G{i}" for i in range(10)]


def blockers(cdir: Path, upto: str) -> list[str]:
    """Gates before `upto` that the ledger does not count as passed (it also checks that evidence is current)."""
    gates = candidate_status(load_candidate(cdir, REPO / "schema"), REPO / "schema", load_projects(REPO))["gates"]
    return [f"{g} {gates[g]['status']}" for g in ORDER[:ORDER.index(upto)] if gates[g]["status"] != "pass"]


def g1_state(cdir: Path) -> str:
    latest = latest_evidence(cdir)
    rec = latest.get(("G1", ""))
    return rec["verdict"] if rec else "missing"


def run(cdir: Path, gate: str, lane: str, agent: str) -> str:
    cmd = [PY, str(HERE / "run_gate.py"), str(cdir), gate, "--lane", lane, "--agent", agent]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=REPO)
    line = (proc.stdout.strip().splitlines() or [proc.stderr.strip()[-300:]])[-1]
    return f"{cdir.name} {gate}-{lane} ({agent}): {line}"


def main(argv=None):
    sys.stdout.reconfigure(line_buffering=True)  # results reach logs and monitors as each run ends
    ap = argparse.ArgumentParser()
    ap.add_argument("candidates", nargs="*", type=Path)
    ap.add_argument("--stage", default="review", choices=["review", "triage", "patch", "report", "replay", "all"])
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--ignore-g1", action="store_true", help="pilot only: run review even if G1 has not passed; recorded in the console, not hidden")
    ap.add_argument("--jobs", type=int, default=2)
    args = ap.parse_args(argv)
    cands = args.candidates or sorted(p for p in (REPO / "candidates").iterdir() if p.is_dir())
    # G6 review records only count once the ledger requires both G6 lanes; until then they would compete with the script lane.
    patch = ["patch"] if "G6" in REQUIRED_LANES else []
    stages = ["review", "triage", *patch, "report", "replay"] if args.stage == "all" else [args.stage]
    if args.stage == "patch" and not patch:
        raise SystemExit("The ledger does not require a G6 review lane yet; refusing to write G6 review records.")

    for stage in stages:
        jobs = []
        for cdir in cands:
            cdir = cdir.resolve()
            latest = latest_evidence(cdir)
            if stage == "review":
                g1 = g1_state(cdir)
                if g1 != "pass" and not args.ignore_g1:
                    print(f"skip {cdir.name}: G1 is {g1}")
                    continue
                todo = REVIEW
            else:
                upto, todo = {"triage": ("G5", TRIAGE), "patch": ("G6", PATCH), "report": ("G7", REPORT), "replay": ("G8", REPLAY)}[stage]
                waiting = blockers(cdir, upto)
                script = latest.get(("G6", "script"))
                if stage == "patch" and not (script and script["verdict"] == "pass"):
                    waiting.append("G6 script " + (script["verdict"] if script else "missing"))
                if waiting:
                    print(f"skip {cdir.name}: before {upto}, the ledger has {', '.join(waiting)}")
                    continue
            for gate, lane, agent in todo:
                if (gate, lane) in latest and not args.force:
                    continue
                jobs.append((cdir, gate, lane, agent))
        print(f"stage {stage}: {len(jobs)} runs")
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            for line in pool.map(lambda j: run(*j), jobs):
                print(line, flush=True)


if __name__ == "__main__":
    main()
