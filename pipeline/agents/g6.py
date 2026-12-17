"""G6 patch gate, script lane.

Usage:
  .venv/bin/python pipeline/agents/g6.py candidates/SV-0001-x

Builds pinned native wheels or tests Python overlays of G1's authenticated pinned
package. The same selected failures must pass with the fix, original passing
neighbors must stay passing, and both diffs must fit the scope budget. Package
code runs inside an offline resource-limited sandbox. Evidence is append-only.
"""

import argparse
from datetime import UTC, datetime
from pathlib import Path
import re
import shlex
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "pipeline"))
sys.path.insert(0, str(HERE))
from sievary.evidence import append_record, read_record  # noqa: E402
from sievary.cli import load_projects  # noqa: E402
from sievary.files import ReviewError, load_candidate  # noqa: E402
from run_gate import ENV_PYTHON, RUNS, SCHEMAS, dependencies, packet_digest, pinned_python  # noqa: E402
from sandbox import tilde  # noqa: E402

IMPORT_NAME = {"numpy": "numpy", "scipy": "scipy", "pandas": "pandas", "statsmodels": "statsmodels", "scikit-learn": "sklearn",
               "networkx": "networkx", "matplotlib": "matplotlib", "xarray": "xarray", "dask": "dask", "astropy": "astropy"}
FIX_BUDGET, TEST_BUDGET = 60, 40
COMPILED_SUFFIXES = (".c", ".c.src", ".h.src", ".cpp", ".cxx", ".cc", ".h", ".hpp", ".pyx", ".pxd", ".f", ".f90")


def compiled_paths(patch, files):
    # Deletions have no destination filename. Rename-only diffs may have no hunks.
    paths = set(files)
    headers = True
    for line in patch.read_text().splitlines():
        if line.startswith(("diff --git ", "@@ ")):
            headers = line.startswith("diff --git ")
        elif line.startswith(("rename from ", "rename to ", "copy from ", "copy to ")):
            paths.add(line.split(" ", 2)[2].strip('"'))
        elif headers and line.startswith(("--- ", "+++ ")):
            name = re.sub(r"^[ab]/", "", line[4:].split("\t")[0].strip('"'))
            paths.add(name)
    return sorted(name for name in paths if name.lower().endswith(COMPILED_SUFFIXES))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("candidate_dir", type=Path)
    ap.add_argument("--review-root", type=Path, help="Python test environment root carrying the exact G1 pin")
    args = ap.parse_args(argv)
    cand = load_candidate(args.candidate_dir.resolve(), SCHEMAS)
    meta = cand.metadata
    patch = meta.get("patch") or {}
    env = meta["reproducer"]["runner_env"]
    project = meta["target"]["project"]
    pkg = IMPORT_NAME.get(project)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    work = RUNS / meta["id"] / f"G6-script-{stamp}"
    work.mkdir(parents=True)
    read = ["candidate.yaml"]
    deps = dependencies(cand.path, "G6", "script")
    snapshot = {}
    revision = meta["target"]["pinned_commit"]

    def finish(verdict, summary, result):
        if snapshot and (dependencies(cand.path, "G6", "script") != deps
                         or load_candidate(cand.path, SCHEMAS).hashes(*snapshot) != snapshot):
            raise SystemExit("Patch gate inputs changed during execution. Rerun with the current inputs.")
        result.setdefault("diff_stats", {})
        for key in ("test_fails_before", "test_passes_after", "scope_ok"):
            result.setdefault(key, None)
        result.setdefault("neighbor_tests", {})
        command = ["pipeline/agents/g6.py", str(args.candidate_dir)]
        if args.review_root:
            command += ["--review-root", str(args.review_root)]
        inputs = {"files": snapshot or cand.hashes(*read, *deps), "depends_on": deps,
                  "packet_sha256": packet_digest(work), "packet_path": tilde(work),
                  "upstream_commit": revision}
        environment = {"runner_env": env}
        if python := result.get("runtime", {}).get("python"):
            environment["python"] = python
        path, _ = append_record(cand, SCHEMAS, gate="G6", lane="script", verdict=verdict, summary=summary[:300],
                                agent={"kind": "script", "id": "sievary-agents/script", "model": "g6.py"},
                                inputs=inputs, result=result, env=environment, command=shlex.join(command),
                                independence={"blind_to": []})
        display = path.relative_to(REPO) if path.is_relative_to(REPO) else tilde(path)
        print(f"{verdict}\t{display}\t{summary}")
        return 0

    if not pkg or env not in ENV_PYTHON:
        return finish("inconclusive", f"G6 has no recipe for project {project!r} / env {env!r}.", {})
    project_config = load_projects(REPO).get(project, {})
    if project_config.get("opt_out") or project_config.get("repo") != meta["target"]["repo"]:
        return finish("inconclusive", "The target is not an enabled upstream project in the registry.", {})
    if not patch.get("fix") or not patch.get("test"):
        return finish("inconclusive", "Candidate has no fix.patch and test.patch yet.", {})
    read += [patch["fix"], patch["test"]]
    snapshot = cand.hashes(*read, *deps)
    if len(deps) != 1:
        return finish("inconclusive", "The patch gate needs an authenticated pinned G1 reproduction.", {})
    try:
        g1 = read_record(cand.path / deps[0], SCHEMAS, meta["id"])
        files = g1["inputs"]["files"]
        if cand.hashes(*files) != files:
            raise ReviewError("G1 used different candidate inputs. Refresh the reproduction first.")
        snapshot.update(files)
        pinned = g1["result"].get("pinned", {})
        resolved = pinned.get("commit") or ""
        if (not re.fullmatch(r"[0-9a-f]{40}", resolved) or not resolved.startswith(revision)
                or pinned.get("bug_present") is not True):
            raise ReviewError("G1 has no verified discrepancy on the candidate's pinned revision.")
        revision = resolved
    except (ReviewError, OSError, KeyError) as exc:
        return finish("inconclusive", str(exc), {})
    strip = int(patch.get("strip", 1))
    budgets = {"fix": FIX_BUDGET, "test": TEST_BUDGET}
    result = {"runtime": {"env": env, "package": pkg}}
    try:
        compiled = compiled_paths(cand.path / patch["fix"], [])
    except (OSError, UnicodeError) as exc:
        return finish("inconclusive", f"Could not read the implementation diff: {exc}", result)
    if compiled:
        import native_g6
        result["compiled_sources"] = compiled
        result["runtime"]["python"] = native_g6.BUILD_PYTHON
        verdict, summary = native_g6.run(cand, REPO, work, result, strip, budgets, revision=revision)
    else:
        import python_g6
        py = (args.review_root.expanduser().resolve() / env / "bin/python" if args.review_root
              else pinned_python(cand.path, env))
        if py is None:
            return finish("inconclusive", "The pinned Python environment is unavailable.", result)
        verdict, summary = python_g6.run(cand, work, result, py.parent.parent, pkg, g1, strip, budgets)
    return finish(verdict, summary, result)


if __name__ == "__main__":
    raise SystemExit(main())
