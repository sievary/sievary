"""Run one agent gate (G2, G3, G4, G5, G7, G8) on one candidate and record evidence.

Usage:
  .venv/bin/python pipeline/agents/run_gate.py candidates/SV-0001-x G2 --lane a --agent codex [--dry-run]

The runner builds a packet containing only what the gate may see, runs the
agent CLI inside bwrap (pipeline/agents/sandbox.py), validates the agent's JSON
against pipeline/agents/schemas/<gate>[-lane].json, derives the verdict where the
standard says the runner must (G2 comparison, G3 refuter, G5 banding, G7 lint),
and appends evidence/<gate>-<attempt>-<lane>.json.
"""

import argparse
from datetime import UTC, datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import urllib.request
import sys
import tomllib

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "pipeline"))
sys.path.insert(0, str(HERE))

from sievary.evidence import record_digest  # noqa: E402  (W2's canonical digest)
from sievary.files import load_candidate, validate_schema  # noqa: E402

import report_lint  # noqa: E402
from native_replay import stage_native_wheels  # noqa: E402  (W5's receipt-checked wheel staging)
from patch_base import patch_base  # noqa: E402
from sandbox import bwrap_prefix, tilde  # noqa: E402
from reference_values import compare_reference  # noqa: E402  (W6's exact comparator)

SCHEMAS = REPO / "schema"
RUNS = Path(os.environ.get("SIEVARY_RUNS", Path.home() / ".local/share/sievary/runs"))
# Upstream Git objects used for minimum supported versions and report patch bases.
SOURCE_ROOT = Path(os.environ.get("SIEVARY_SOURCE_ROOT", Path.home() / ".cache/sievary-w5-20261205/source"))
# Latest stable wheels, checked against PyPI's SHA-256 records (W5, calibration/patch-checks.md).
RELEASE_ROOT = Path(os.environ.get("SIEVARY_RELEASE_ROOT", Path.home() / ".cache/sievary-w5-20261205/releases-7projects-20261205"))
ENV_PYTHON = {"sp": Path.home() / "sc-review/sp/bin/python", "torch": Path.home() / "sc-review/torch/bin/python", "jax": Path.home() / "sc-review/jax/bin/python"}
CLAUDE_MODEL = os.environ.get("SIEVARY_CLAUDE_MODEL", "claude-sonnet-5-5")
TIMEOUT = {"G2": 900, "G3": 600, "G4": 900, "G5": 600, "G6": 900, "G7": 600, "G8": 900}
BLIND_NO_WEB = {"G2", "G3", "G5", "G6", "G7", "G8"}  # only G4 may read the web
# The owner edits this line before posting; the writer copies it verbatim.
DISCLOSURE = "<sub>Found with AI assistance (Sievary pipeline: Claude and Codex). Reproducer, reference values and patch were checked independently, and the report was reviewed by a person before posting.</sub>"
EXTERNAL_SOURCES = [
    "https://www.licklider.ai/engineering/",
    "https://github.com/bahumanyarg11/ulpaudit",
    "https://github.com/1337isnot1337/scientific-correctness (the owner's earlier registry; a match here is NOT prior art upstream)",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def codex_model() -> str:
    try:
        return tomllib.loads((Path.home() / ".codex/config.toml").read_text()).get("model", "codex-default")
    except (OSError, tomllib.TOMLDecodeError):
        return "codex-default"


# ---------------------------------------------------------------- packets

def pinned_python(cand_dir: Path, env: str) -> Path | None:
    """The interpreter G1 used for the pinned commit, so reviewers run the version the claim is about.

    G1 records its command line; a --review-root there (for example a historical build) holds <env>/bin/python.
    Falls back to the default review environment."""
    g1 = latest_evidence(cand_dir).get(("G1", ""))
    m = re.search(r"--review-root (\S+)", (g1 or {}).get("command", ""))
    if m:
        py = Path(m[1]).expanduser() / env / "bin" / "python"
        if py.exists():
            return py
    return ENV_PYTHON.get(env)


def api_docstring(api: str, py: Path | None) -> tuple[str, str]:
    """Return (docstring, source_root) for a dotted API from the given interpreter."""
    if not py or not py.exists():
        return ("", "")
    script = r'''
import importlib, inspect, json, sys
name = sys.argv[1]; parts = name.split("."); obj = None
for i in range(len(parts), 0, -1):
    try:
        obj = importlib.import_module(".".join(parts[:i])); rest = parts[i:]; break
    except Exception:
        continue
for attr in rest:
    obj = getattr(obj, attr)
doc = inspect.getdoc(obj) or ""
root = importlib.import_module(parts[0]).__path__[0]
print(json.dumps({"doc": doc[:16000], "root": root}))
'''
    try:
        out = subprocess.run([str(py), "-c", script, api], capture_output=True, text=True, timeout=120)
        data = json.loads(out.stdout.strip().splitlines()[-1])
        return data["doc"], data["root"]
    except Exception as exc:  # documentation is best effort; the agent can read source
        return (f"(docstring unavailable: {exc})", "")


def latest_evidence(cand_dir: Path) -> dict:
    """Latest record per (gate, lane) as {key: record}."""
    pattern = re.compile(r"(G[0-9])-([0-9]+)(?:-([a-z0-9_]+))?\.json\Z")
    best = {}
    for path in sorted((cand_dir / "evidence").glob("G*.json")):
        m = pattern.fullmatch(path.name)
        if not m:
            continue
        key = (m[1], m[3] or "")
        rec = json.loads(path.read_text())
        if key not in best or rec["attempt"] > best[key]["attempt"]:
            best[key] = rec
    return best


# Earlier gates each gate relies on. Their current records go into inputs.depends_on (with hashes), so the
# ledger marks this record stale as soon as one of them is superseded or itself goes stale.
DEPENDS = {"G2": {"G1"}, "G3": {"G1"}, "G4": {"G1"}, "G5": {"G1", "G2", "G3", "G4"}, ("G6", "script"): {"G1"},
           ("G6", "review"): {("G6", "script")}, "G7": {"G1", "G2", "G3", "G4", "G5", "G6"}, "G8": {"G6", "G7"}}


def upstream_copies(g6: dict | None) -> Path | None:
    """The unpatched source copies a G6 script record points to, or None. A missing or empty field must not become Path('.')."""
    d = ((g6 or {}).get("result") or {}).get("upstream_copies_dir")
    if not isinstance(d, str) or not d.strip():
        return None
    path = Path(d).expanduser()
    return path if path.is_absolute() and path.is_dir() else None


def dependencies(cand_dir: Path, gate: str, lane: str) -> list[str]:
    """Candidate-relative paths of the current record of every lane this gate depends on."""
    pattern = re.compile(r"(G[0-9])-([0-9]+)(?:-([a-z0-9_]+))?\.json\Z")
    best = {}
    for path in (cand_dir / "evidence").glob("G*.json"):
        m = pattern.fullmatch(path.name)
        wanted = DEPENDS.get((gate, lane), DEPENDS.get(gate, ()))
        key = (m[1], m[3] or "") if m else None
        if m and (m[1] in wanted or key in wanted) and key != (gate, lane):
            if key not in best or int(m[2]) > best[key][0]:
                best[key] = (int(m[2]), path.name)
    return sorted(f"evidence/{name}" for _, name in best.values())


def release_check(cand) -> dict:
    """Run the candidate's reproducer on the latest stable release, so reports state affected releases from a measurement."""
    from sievary.gates import parse_protocol
    from sievary.provenance import verify_release_runtime
    from sievary.replay import run_reproducer
    pkg = cand.metadata["target"]["project"]
    summary = RELEASE_ROOT / "summary.json"
    if not summary.is_file() or not (RELEASE_ROOT / "sp/bin/python").is_file():
        return {"checked": False, "why": f"No verified release environment for {pkg}."}
    try:
        artifact = json.loads(summary.read_bytes())["distributions"].get(pkg, {})
        if not artifact.get("installed_record_sha256"):
            return {"checked": False, "why": f"No verified release environment for {pkg}."}
        source = cand.read(cand.metadata["reproducer"]["path"])
        replay = run_reproducer(source, distribution=pkg, environment="sp", review_root=RELEASE_ROOT,
                                timeout=120, verify_build=True)
        runtime = (replay.environment or {}).get("runtime", {})
        verify_release_runtime(pkg, runtime, artifact)
        result = parse_protocol(replay)
        return {"checked": True, "project": pkg, "version": runtime["version"], "wheel_sha256": runtime["wheel_sha256"],
                "installed_record_sha256": runtime["installed_record_sha256"], "uploaded": artifact["uploaded"],
                "bug_present": result["bug_present"], "observed": result["observed"]}
    except Exception as exc:  # report what happened; the writer then says the release was not checked
        return {"checked": False, "why": f"{type(exc).__name__}: {exc}"[:300]}


def evidence_summaries(cand_dir: Path, gates: set[str]) -> list[dict]:
    out = []
    for (gate, lane), rec in sorted(latest_evidence(cand_dir).items()):
        if gate in gates:
            out.append({"gate": gate, "lane": lane or None, "verdict": rec["verdict"], "summary": rec["summary"], "notes": rec.get("notes", ""), "result": rec.get("result", {})})
    return out


def build_packet(cand, gate: str, lane: str, workdir: Path) -> tuple[dict, list[str]]:
    """Write packet files into workdir. Returns (packet, candidate-relative files read)."""
    meta = cand.metadata
    cdir = cand.path
    claim = meta["claim"]
    target = meta["target"]
    env = meta["reproducer"]["runner_env"]
    py = pinned_python(cdir, env)
    python = str(py or "")
    doc, source_root = api_docstring(target["api"], py)
    read = ["candidate.yaml"]
    packet = {"gate": gate, "lane": lane, "candidate": meta["id"], "project": target["project"], "api": target["api"], "python": python}

    if gate == "G2":
        if not claim.get("call"):
            raise SystemExit("G2 needs claim.call in candidate.yaml (the bare library call).")
        (workdir / "call.py").write_text(claim["call"].rstrip() + "\n")
        (workdir / "docs.txt").write_text(doc)
        packet.update({"files": ["call.py", "docs.txt"], "reference_tools": ["fractions", "decimal", "math", "mpmath", "itertools"]})
    elif gate == "G6":  # review lane: patch scope; the script lane is pipeline/agents/g6.py
        files = []
        for name in ("fix.patch", "test.patch"):
            src = cdir / "patch" / name
            if src.is_file():
                shutil.copy(src, workdir / name)
                read.append(f"patch/{name}")
                files.append(name)
        g6 = latest_evidence(cdir).get(("G6", "script"))
        upstream = upstream_copies(g6)
        if upstream:
            shutil.copytree(upstream, workdir / "upstream")
            files.append("upstream/")
        # The project's declared minimum Python and dependency versions, for the min_versions check, read at the
        # exact commit the G6 script lane tested the patch on (never the checkout's working tree, which is newer).
        revision = ((g6 or {}).get("inputs") or {}).get("upstream_commit") or target["pinned_commit"]
        shown = subprocess.run(["git", "-C", str(SOURCE_ROOT / target["project"]), "show", f"{revision}:pyproject.toml"],
                               capture_output=True, timeout=60)
        text = shown.stdout if shown.returncode == 0 else None
        if text is None and re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+", target["repo"].rstrip("/")):
            # Shallow local clones may lack the commit; the public repository has it.
            raw = target["repo"].rstrip("/").replace("https://github.com/", "https://raw.githubusercontent.com/")
            try:
                with urllib.request.urlopen(f"{raw}/{revision}/pyproject.toml", timeout=30) as response:
                    text = response.read()
            except OSError:
                text = None
        if text:
            (workdir / "pyproject.toml").write_bytes(text)
            files.append("pyproject.toml")
            packet["pyproject_revision"] = revision
        packet.update({"claim": {k: claim[k] for k in ("summary", "observed", "expected")}, "files": files})
    elif gate == "G3":
        repro = cdir / meta["reproducer"]["path"]
        shutil.copy(repro, workdir / "reproduce.py")
        read.append(meta["reproducer"]["path"])
        (workdir / "docs.txt").write_text(doc)
        packet.update({"claim": {k: claim[k] for k in ("summary", "observed", "expected", "derivation", "contract", "supported_input")}, "call": claim.get("call", ""), "source_root": source_root, "files": ["reproduce.py", "docs.txt"]})
    elif gate == "G4":
        # Every page an earlier G4 attempt matched, without its classification, so recall never drops between runs.
        leads = sorted({m["url"] for path in sorted((cdir / "evidence").glob("G4-*.json"))
                        for m in (json.loads(path.read_text()).get("result") or {}).get("matches") or [] if isinstance(m, dict) and m.get("url")})
        packet.update({"repo": target["repo"], "pinned_commit": target["pinned_commit"], "source_paths": target.get("source_paths", []), "title": meta["title"], "claim": {k: claim[k] for k in ("summary", "observed", "expected")}, "external_sources": EXTERNAL_SOURCES, "previous_leads": leads, "today": now()[:10]})
    elif gate == "G5":
        shutil.copy(REPO / "docs/severity.md", workdir / "severity.md")
        packet.update({"title": meta["title"], "claim": claim, "latest_release": release_check(cand), "evidence": evidence_summaries(cdir, {"G1", "G2", "G3", "G4"}), "files": ["severity.md"]})
    elif gate == "G7":
        shutil.copy(REPO / "docs/report-template.md", workdir / "report-template.md")
        files = ["report-template.md"]
        for key in ("fix", "test"):
            rel = meta.get("patch", {}).get(key)
            if rel and (cdir / rel).exists():
                (workdir / "patch").mkdir(exist_ok=True)
                shutil.copy(cdir / rel, workdir / "patch" / Path(rel).name)
                files.append(f"patch/{Path(rel).name}")
                read.append(rel)
        latest = latest_evidence(cdir)
        g1 = latest.get(("G1", ""), {}).get("result", {})
        g8 = latest.get(("G8", "a"))
        g7 = latest.get(("G7", "a"))
        feedback = []
        if g8 and (not g7 or g8["run_at"] >= g7["run_at"]):
            feedback = g8["result"].get("confusions", [])
        packet.update({
            "title": meta["title"], "target": target, "claim": claim,
            "patch_base": patch_base(cand, latest.get(("G6", "script")), (g1.get("main") or {}).get("commit"),
                                     SOURCE_ROOT / target["project"]),
            "latest_release": release_check(cand),
            "disclosure_line": DISCLOSURE,
            "evidence": evidence_summaries(cdir, {"G1", "G2", "G3", "G4", "G5", "G6"}),
            "previous_replay_confusions": feedback,
            "files": files,
        })
    elif gate == "G8":
        report = cdir / "report.md"
        if not report.exists():
            raise SystemExit("G8 needs report.md (run G7 first).")
        shutil.copy(report, workdir / "report.md")
        read.append("report.md")
        files = ["report.md"]
        for key in ("fix", "test"):
            rel = meta.get("patch", {}).get(key)
            if rel and (cdir / rel).exists():
                (workdir / "patch").mkdir(exist_ok=True)
                shutil.copy(cdir / rel, workdir / "patch" / Path(rel).name)
                files.append(f"patch/{Path(rel).name}")
                read.append(rel)
        g6 = latest_evidence(cdir).get(("G6", "script"))
        upstream = upstream_copies(g6) if g6 and g6["verdict"] == "pass" else None
        if upstream:  # unpatched copies of the files the fix touches, from the runtime G6 tested
            shutil.copytree(upstream, workdir / "upstream")
            files.append("upstream/")
        packet = {"gate": gate, "lane": lane, "python": python, "files": files}
        # A compiled fix cannot be rebuilt in the packet: give the replay the exact pristine and patched wheels
        # G6 built and tested (W5's native_replay checks the receipt digest and the wheel bytes).
        wheels = stage_native_wheels(g6, workdir) if g6 and g6["verdict"] == "pass" else None
        if wheels:
            packet["wheels"] = wheels
            files.append("wheels/")
    else:
        raise SystemExit(f"{gate} is not an agent gate")

    (workdir / "packet.json").write_text(json.dumps(packet, indent=2, sort_keys=True) + "\n")
    return packet, read


def packet_digest(workdir: Path) -> str:
    h = hashlib.sha256()
    for path in sorted(p for p in workdir.rglob("*") if p.is_file() and p.name not in {"out.json", "agent.log", "prompt.md"} and "scratch" not in p.parts):
        h.update(str(path.relative_to(workdir)).encode() + b"\0" + path.read_bytes() + b"\0")
    return h.hexdigest()


# ---------------------------------------------------------------- agents

def prompt_for(gate: str, lane: str) -> str:
    name = f"{gate}-{lane}.md" if (HERE / "prompts" / f"{gate}-{lane}.md").exists() else f"{gate}.md"
    return (HERE / "prompts" / "_common.md").read_text() + "\n" + (HERE / "prompts" / name).read_text()


def schema_for(gate: str, lane: str) -> Path:
    specific = HERE / "schemas" / f"{gate}-{lane}.json"
    return specific if specific.exists() else HERE / "schemas" / f"{gate}.json"


def run_agent(agent: str, gate: str, lane: str, workdir: Path) -> tuple[dict, dict]:
    prompt = prompt_for(gate, lane)
    (workdir / "prompt.md").write_text(prompt)
    schema_path = schema_for(gate, lane)
    log = workdir / "agent.log"
    if agent == "codex":
        shutil.copy(schema_path, workdir / "output-schema.json")
        # Reviewers get none of the owner's Codex setup: no config.toml (MCP servers, hook trust), no plugins, hooks
        # or memories. The sandbox also hides the owner's global AGENTS.md. Account apps stay on for G4 only: its
        # prior-art search runs through the GitHub app (issue, PR and commit search), and no blind lane may use it.
        isolation = [f"features.{name}=false" for name in ("plugins", "hooks", "memories", "multi_agent",
                                                            "browser_use", "computer_use", *(() if gate == "G4" else ("apps",)))]
        cmd = ["codex", "exec", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config", "-m", codex_model(),
               "-s", "workspace-write", "-C", str(workdir), "-c", "model_reasoning_effort=high",
               *[arg for item in isolation for arg in ("-c", item)],
               *(() if gate == "G4" else ("-c", "web_search=disabled")),  # apps off alone still leaves Codex's own search
               "--output-schema", str(workdir / "output-schema.json"), "-o", str(workdir / "out.json"), prompt]
        info = {"kind": "codex", "model": codex_model()}
    else:
        # stream-json puts every tool call in agent.log, so a run's file access can be audited afterwards.
        # No user settings (hooks, plugins, bypass-permissions default) and no MCP servers: only the tools listed here.
        cmd = ["claude", "-p", prompt, "--model", CLAUDE_MODEL, "--output-format", "stream-json", "--verbose",
               "--setting-sources", "project", "--strict-mcp-config",
               "--json-schema", schema_path.read_text(),
               "--allowedTools", "Bash", "Read", "Write", "Edit", "Glob", "Grep"]
        if gate not in BLIND_NO_WEB:
            cmd += ["WebSearch", "WebFetch"]
        cmd += ["--disallowedTools", "Agent", "Task", "ListAgents", "SendMessage", "Workflow", "RemoteTrigger", "Skill",
                *(["WebSearch", "WebFetch"] if gate in BLIND_NO_WEB else [])]
        info = {"kind": "claude", "model": CLAUDE_MODEL}
    python = json.loads((workdir / "packet.json").read_text()).get("python")
    full = bwrap_prefix(workdir, python=python, blind=True) + cmd
    try:
        proc = subprocess.run(full, capture_output=True, text=True, timeout=TIMEOUT[gate], cwd=workdir)
    except subprocess.TimeoutExpired:
        log.write_text("timeout")
        return {"_error": f"timeout after {TIMEOUT[gate]} s"}, info
    log.write_text(proc.stdout[-5_000_000:] + "\n--- stderr ---\n" + proc.stderr[-50000:])
    try:
        if agent == "codex":
            out = json.loads((workdir / "out.json").read_text())
        else:
            events = [json.loads(line) for line in proc.stdout.splitlines() if line.startswith("{")]
            wrapper = [event for event in events if event.get("type") == "result"][-1]
            out = wrapper.get("structured_output") or json.loads(wrapper.get("result", ""))
    except Exception as exc:
        return {"_error": f"no valid JSON output (exit {proc.returncode}): {exc}"}, info
    try:
        validate_schema(out, schema_path)
    except Exception as exc:
        return {"_error": f"output failed schema: {exc}", "_raw": out}, info
    (workdir / "out.json").write_text(json.dumps(out, indent=2))
    return out, info


# ---------------------------------------------------------------- verdicts

def verdict_g2(meta, out):
    tol = meta["claim"].get("tolerance", "rtol=1e-7")
    claim_ok = compare_reference(out["derived_expected"], str(meta["claim"]["expected"]), tol)
    lib_ok = compare_reference(out["derived_expected"], str(meta["claim"]["observed"]), tol)
    # An observation that is no value at all (a crash, say) does not parse even against itself. It cannot
    # match a derived value, and G1 has already shown the library differs from the claim.
    no_value = lib_ok is None and compare_reference(*[str(meta["claim"]["observed"])] * 2, "exact") is None
    if no_value and claim_ok is not None:
        lib_ok = False
    result = {"derived_expected": out["derived_expected"], "method": out["method"], "code_path": "out.json:code", "agrees_with_claim": claim_ok,
              "agrees_with_library": lib_ok, **({"library_observation": "no value (G1 verified the discrepancy)"} if no_value else {}), "tolerance": tol, "comparator": "pipeline/agents/reference_values.py", "confidence": out["confidence"], "assumptions": out["assumptions"], "called_code_under_test": out["called_code_under_test"], "code": out["code"][:20000]}
    if out["called_code_under_test"] or out["confidence"] == "low":
        return "inconclusive", result, "Reference derivation not independent or low confidence."
    if claim_ok and not lib_ok:
        return "pass", result, f"Derived {out['derived_expected'][:90]} without seeing the claim; agrees with the claim, not the library."
    if lib_ok and not claim_ok:
        return "fail", result, "Independent derivation agrees with the library: no discrepancy."
    if claim_ok is None or lib_ok is None:
        return "inconclusive", result, f"Could not compare: the derived value or a claimed value is not a numeric literal under '{tol}'."
    return "inconclusive", result, f"Derived value matches neither the claim nor the library under '{tol}'."


def verdict_g3(lane, out):
    if lane == "refuter":
        # The refuter lane passes only if it concedes (matches pipeline/sievary/ledger.py): a weak argument that is not conceded stays open.
        result = {"contract_violated": out["concede"], "citations": out["sources"], "strongest_counterargument": out["best_argument"],
                  "counterargument_defeated": out["concede"], "argument_type": out["argument_type"], "strength": out["strength"],
                  "concede": out["concede"], "why": out["why"]}
        if out["concede"] and out["strength"] != "strong":
            return "pass", result, f"Refuter conceded; best argument ({out['argument_type']}) is {out['strength']}."
        if out["strength"] == "strong":
            return "fail", result, f"Refuter found a strong cited argument: {out['argument_type']}."
        return "inconclusive", result, f"Refuter's argument ({out['argument_type']}) is {out['strength']} and not conceded; needs adjudication."
    result = {k: out[k] for k in ("contract_violated", "inputs_supported", "citations", "strongest_counterargument", "counterargument_defeated", "why")}
    v = out["verdict"]
    if v == "pass" and not (out["contract_violated"] and out["inputs_supported"] and out["counterargument_defeated"]):
        v = "inconclusive"
    return v, result, f"Contract check: violated={out['contract_violated']}, inputs supported={out['inputs_supported']}, counterargument defeated={out['counterargument_defeated']}."


def verdict_g5(out):
    total = sum(out["scores"][k]["score"] for k in ("wrongness", "silence", "reach", "consequence"))
    band = "S1" if total >= 10 else "S2" if total >= 7 else "S3" if total >= 4 else "S4"
    worth = out["worth_reporting"] and band != "S4"
    result = {"severity": band, "scores": {k: v["score"] for k, v in out["scores"].items()}, "total": total, "worth_reporting": worth, "rationale": out["scores"], "why": out["why"]}
    return ("pass" if worth else "fail"), result, f"Severity {band} (total {total}/12); worth reporting: {worth}."


def verdict_g4(repo_url, out):
    """Prior-art verdict from the agent's matches. Only the upstream project's own tracker and repository count."""
    result = {"queries": [{**q, "run_at": now()} for q in out["queries"]], "matches": out["matches"], "fixed_on_main": out["fixed_on_main"], "why": out["why"]}
    # A write-up elsewhere, including the registry a candidate was imported from, does not mean the maintainers know.
    repo = repo_url.lower().rstrip("/")
    upstream = lambda url: url.lower().split("#")[0].rstrip("/") == repo or url.lower().startswith(repo + "/")
    blocking = [m for m in out["matches"] if m["relation"] in {"exact", "same_mechanism"} and upstream(m["url"])]
    offsite = [m for m in out["matches"] if m["relation"] in {"exact", "same_mechanism"} and not upstream(m["url"])]
    # A same-mechanism report blocks outright when its fix would also fix this reproducer. If its fix misses
    # the reproducer but the earlier work discusses this very function (or coverage is unknown), maintainers
    # may already know: the owner decides. If it is only the same mistake in other code, it does not block;
    # the report cites it under Related.
    decisive = [m for m in blocking if m["relation"] == "exact" or m.get("fix_covers_claim", "yes") == "yes"]
    open_question = [m for m in blocking if m not in decisive
                     and (m.get("discusses_this_api", True) or m.get("fix_covers_claim") == "unknown")]
    cite_only = [m for m in blocking if m not in decisive and m not in open_question]
    verdict, notes = out["verdict"], ""
    if out["fixed_on_main"] or decisive:
        verdict = "fail"
    elif open_question:
        verdict = "inconclusive"
        notes = ("Upstream work with the same root cause discusses this function, but its fix does not cover this reproducer, or it has no fix. "
                 "Whether that blocks a separate report is the owner's decision: " + "; ".join(f"{m['url']} ({m.get('fix_covers_claim')})" for m in open_question))
    elif cite_only:
        verdict = "pass"
        notes = "The same mistake was reported or fixed in other code; the report may cite the closest under Related: " + "; ".join(m["url"] for m in cite_only)
    elif verdict == "fail":
        verdict = "inconclusive"
        notes = "The reviewer failed the gate, but none of its exact or same-mechanism matches is in the upstream repository: " + "; ".join(m["url"] for m in offsite)
    summary = (f"Prior art: {len(out['queries'])} queries, {len(blocking) - len(cite_only)} blocking upstream matches"
               + (f", {len(cite_only)} in other code to cite" if cite_only else "") + f", fixed on main={out['fixed_on_main']}.")
    return verdict, result, summary, notes


def verdict_g6_review(out):
    result = {"scope_ok": out["verdict"] == "pass" and not out["unrelated_changes"], "hunks": out["hunks"],
              "unrelated_changes": out["unrelated_changes"], "left_unfixed": out["left_unfixed"],
              "min_versions_ok": {"yes": True, "no": False}.get(out["min_versions"]["ok"]), "min_versions_why": out["min_versions"]["why"],
              "minimal_alternative": out["minimal_alternative"], "why": out["why"]}
    verdict = out["verdict"] if out["verdict"] != "pass" or result["scope_ok"] else "fail"
    if verdict == "pass" and result["min_versions_ok"] is not True:  # unknown stays visibly unresolved
        verdict = "fail" if result["min_versions_ok"] is False else "inconclusive"
    needed = sum(h["needed"] for h in out["hunks"])
    summary = f"Patch scope: {needed} of {len(out['hunks'])} hunks needed; {len(out['unrelated_changes'])} unrelated changes; {len(out['left_unfixed'])} inputs left wrong."
    return verdict, result, summary


def embed_patch(text, cdir, meta):
    """Put the patch files into the report's diff block byte for byte. A writer that retypes a diff can drop a
    blank context line, and the maintainer's `git apply` then fails (SV-0052's G8 caught one)."""
    blocks = list(re.finditer(r"```diff\n(.*?)```", text, re.S))
    patch = "".join((cdir / rel).read_text() for key in ("fix", "test")
                    if (rel := (meta.get("patch") or {}).get(key)) and (cdir / rel).is_file())
    if len(blocks) != 1 or not patch:
        return text
    return text[:blocks[0].start(1)] + patch + text[blocks[0].end(1):]


def verdict_g8(out):
    result = {k: out[k] for k in ("reproduced", "observed_output", "patch_verified", "patch_check", "report_self_contained", "confusions", "why")}
    verdict = out["verdict"]
    if verdict == "pass" and not (out["reproduced"] and out["patch_verified"] and out["report_self_contained"]):  # as the ledger requires
        verdict = "inconclusive"
    summary = f"Cold replay: reproduced={out['reproduced']}, patch verified={out['patch_verified']}, self-contained={out['report_self_contained']}."
    return verdict, result, summary


# ---------------------------------------------------------------- evidence

def append_record(cand, gate, lane, verdict, summary, agent_info, read_files, workdir, result, command, independence, notes="", depends_on=()):
    cdir = cand.path
    evdir = cdir / "evidence"
    evdir.mkdir(exist_ok=True)
    attempts = [int(m[1]) for p in evdir.glob(f"{gate}-*-{lane}.json") if (m := re.fullmatch(rf"{gate}-(\d+)-{lane}\.json", p.name))]
    attempt = max(attempts, default=0) + 1
    record = {
        "schema": "sievary.evidence/v0", "candidate": cand.metadata["id"], "gate": gate, "attempt": attempt, "lane": lane,
        "verdict": verdict, "summary": summary[:300], "run_at": now(),
        "agent": {"kind": agent_info["kind"], "id": f"sievary-agents/{agent_info['kind']}", "model": agent_info["model"]},
        "inputs": {"files": {rel: sha256_file(cdir / rel) for rel in [*read_files, *depends_on]}, "packet_sha256": packet_digest(workdir), "packet_path": tilde(workdir),
                   "upstream_commit": cand.metadata["target"]["pinned_commit"]},
        "env": {"runner_env": cand.metadata["reproducer"]["runner_env"], "python": tilde(pinned_python(cdir, cand.metadata["reproducer"]["runner_env"]) or "")},
        "command": command, "independence": independence, "result": result,
    }
    if depends_on:
        record["inputs"]["depends_on"] = list(depends_on)
    if notes:
        record["notes"] = notes[:2000]
    record["record_sha256"] = record_digest(record)
    validate_schema(record, SCHEMAS / "evidence.schema.json")
    path = evdir / f"{gate}-{attempt}-{lane}.json"
    with open(path, "x") as fh:  # never overwrite
        fh.write(json.dumps(record, ensure_ascii=True, allow_nan=False, sort_keys=True, indent=2) + "\n")
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("candidate_dir", type=Path)
    ap.add_argument("gate", choices=["G2", "G3", "G4", "G5", "G6", "G7", "G8"])
    ap.add_argument("--lane", default="a")
    ap.add_argument("--agent", choices=["codex", "claude"], required=True)
    ap.add_argument("--dry-run", action="store_true", help="build and print the packet; do not call a model")
    args = ap.parse_args(argv)

    cand = load_candidate(args.candidate_dir.resolve(), SCHEMAS)
    if cand.metadata.get("security"):
        raise SystemExit("security candidate: not handled by the public pipeline")
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    workdir = RUNS / cand.metadata["id"] / f"{args.gate}-{args.lane}-{args.agent}-{stamp}"
    for n in range(2, 100):  # two runs in the same second (a dry run beside a real one) must not collide
        try:
            workdir.mkdir(parents=True)
            break
        except FileExistsError:
            workdir = workdir.with_name(f"{args.gate}-{args.lane}-{args.agent}-{stamp}-{n}")
    deps = dependencies(cand.path, args.gate, args.lane)
    packet, read = build_packet(cand, args.gate, args.lane, workdir)
    command = "pipeline/agents/run_gate.py " + " ".join(shlex.quote(a) for a in [str(args.candidate_dir), args.gate, "--lane", args.lane, "--agent", args.agent])
    if args.dry_run:
        print(json.dumps(packet, indent=2))
        print(f"packet dir: {workdir}", file=sys.stderr)
        return 0

    out, info = run_agent(args.agent, args.gate, args.lane, workdir)
    revised = 0
    while args.gate == "G7" and "_error" not in out and revised < 2:
        # Up to two revision rounds: the writer sees exactly which lint rules its draft failed and,
        # for the word budget, how many words to cut.
        draft = embed_patch(out["report_markdown"].strip() + "\n", cand.path, cand.metadata)
        failed = [i for i in report_lint.lint(draft) if not i["ok"]]
        if not failed:
            break
        over = next((int(m[1]) - 250 for i in failed if i["rule"] == "budget" and (m := re.match(r"(\d+) prose words", i["detail"]))), 0)
        packet["previous_draft"] = draft
        packet["lint_failures"] = failed
        packet["revision_note"] = ("Your previous draft failed these lint rules. Return a revised report that passes all of them; cut words rather than facts."
                                   + (f" It is {over} words over the budget: cut at least {over + 10}, for example by dropping the least necessary sentence." if over > 0 else ""))
        (workdir / "packet.json").write_text(json.dumps(packet, indent=2, sort_keys=True) + "\n")
        out2, info2 = run_agent(args.agent, args.gate, args.lane, workdir)
        if "_error" in out2:
            break
        out, info, revised = out2, info2, revised + 1
    blind = ["calibration_outcome", "submitter_identity"]
    if args.gate == "G2":
        blind += ["claimed_expected", "claim_reasoning", "other_lanes"]
    if args.gate in {"G3", "G4", "G6"}:
        blind += ["other_lanes"]
    independence = {"blind_to": sorted(set(blind))}

    if "_error" in out:
        verdict, result, summary, notes = "inconclusive", {"error": out["_error"]}, f"Agent run failed: {out['_error'][:200]}", ""
        # keep required result keys present so the record validates
        req = {"G2": ["derived_expected", "method", "agrees_with_claim", "agrees_with_library"], "G3": ["contract_violated", "citations", "strongest_counterargument"],
               "G4": ["queries", "matches", "fixed_on_main"], "G6": ["scope_ok", "hunks", "unrelated_changes", "left_unfixed", "minimal_alternative", "min_versions_ok"], "G5": ["severity", "scores", "worth_reporting"], "G7": ["word_count", "lint"],
               "G8": ["reproduced", "patch_verified", "report_self_contained"]}[args.gate]
        for key in req:
            result.setdefault(key, None)
    elif args.gate == "G2":
        verdict, result, summary = verdict_g2(cand.metadata, out)
        notes = ""
    elif args.gate == "G3":
        verdict, result, summary = verdict_g3(args.lane, out)
        notes = ""
    elif args.gate == "G4":
        verdict, result, summary, notes = verdict_g4(cand.metadata["target"]["repo"], out)
    elif args.gate == "G6":
        if args.lane != "review":
            raise SystemExit("G6 agent runs use --lane review; the script lane is g6.py")
        verdict, result, summary = verdict_g6_review(out)
        notes = ""
    elif args.gate == "G5":
        verdict, result, summary = verdict_g5(out)
        result["latest_release"] = packet.get("latest_release")  # measured by the runner, not the agent
        notes = ""
    elif args.gate == "G7":
        text = embed_patch(out["report_markdown"].strip() + "\n", cand.path, cand.metadata)
        report_path = cand.path / "report.md"
        report_path.write_text(text)
        read = [*read, "report.md"]  # binds this record to the exact report; an edit makes G7 and G8 stale
        lint = report_lint.lint(text)
        words = report_lint.prose_words(text)
        verdict = "pass" if all(item["ok"] for item in lint) else "fail"
        result = {"word_count": words, "lint": lint, "report_sha256": sha256_bytes(text.encode()),
                  "patch_base": packet["patch_base"]}
        summary = f"Report written ({words} prose words); lint {'clean' if verdict == 'pass' else 'failed: ' + ', '.join(i['rule'] for i in lint if not i['ok'])}."
        notes = f"Draft {revised + 1}, revised after lint feedback on the previous one." if revised else ""
    else:  # G8
        verdict, result, summary = verdict_g8(out)
        notes = ""

    path = append_record(cand, args.gate, args.lane, verdict, summary, info, read, workdir, result, command, independence, notes, deps)
    print(f"{verdict}\t{path.relative_to(REPO)}\t{summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
