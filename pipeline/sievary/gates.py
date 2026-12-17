"""Deterministic intake and the local wheel replay diagnostic."""

from datetime import UTC, datetime
import hashlib
import os
import re
import shlex
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from .evidence import append_script_record
from .files import ReviewError, candidate_file, load_object, read_file
from .provenance import load_build_receipt, verify_runtime
from .replay import run_reproducer


RESULT_PREFIX = "SIEVARY_RESULT "
EVIDENCE_TEXT_LIMIT = 16 * 1024


def earlier_duplicates(candidate):
    """IDs of lower-numbered sibling candidates making the same claim: the same API, observed
    value and expected value. SV-0069 restated owner-ready SV-0006 this way and passed G0 to G8."""
    def key(metadata):
        claim = metadata["claim"]
        return metadata["target"]["api"], claim["observed"].strip(), claim["expected"].strip()

    mine, found = key(candidate.metadata), []
    for path in sorted(candidate.path.parent.glob("SV-*/candidate.yaml")):
        if path.parent == candidate.path:
            continue
        try:
            other = load_object(read_file(path), path, is_yaml=True)
            if (other.get("security") is not True and other["id"] < candidate.metadata["id"]
                    and key(other) == mine):
                found.append(other["id"])
        except (ReviewError, KeyError, TypeError, AttributeError):
            continue
    return found


def intake(candidate, projects):
    metadata = candidate.metadata
    target = metadata["target"]
    project = projects.get(target["project"], {})
    if not isinstance(project, dict):
        raise ReviewError(f"Invalid registry entry for {target['project']}")
    name_ok = re.fullmatch(rf"{re.escape(metadata['id'])}-[a-z0-9]+(?:-[a-z0-9]+)*", candidate.path.name)
    api_ok = re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+", target["api"])
    path = metadata["reproducer"]["path"]
    inputs = candidate.hashes("candidate.yaml")
    try:
        if not path.endswith((".py", ".R")):
            raise ReviewError("Expected a Python or R reproducer")
        inputs.update(candidate.hashes(path))
        reproducer_ok = True
    except ReviewError:
        reproducer_ok = False
    checks = {
        "schema": True, "candidate_directory": bool(name_ok),
        "listed_target": bool(project) and target["repo"] == project.get("repo"),
        "target_review_allowed": project.get("opt_out") is False,
        "public_api_name": bool(api_ok), "contract_cited": bool(metadata["claim"]["contract"]),
        "reproducer_file": reproducer_ok, "non_security": metadata["security"] is False,
        "no_earlier_duplicate": not earlier_duplicates(candidate),
    }
    return checks, inputs


def run_intake(candidate, schemas, projects, argv):
    checks, inputs = intake(candidate, projects)
    failed = [name for name, ok in checks.items() if not ok]
    verdict = "fail" if failed else "pass"
    summary = f"Intake checks failed: {', '.join(failed)}." if failed else "Intake checks passed."
    return append_script_record(candidate, schemas, gate="G0", verdict=verdict, summary=summary,
                                inputs=inputs, result={"checks": checks}, command=shlex.join(argv))


def parse_protocol(replay):
    if replay.timed_out:
        raise ReviewError("The sandbox exceeded the wall-time limit")
    if replay.environment is None:
        raise ReviewError("The sandbox did not reach the Python runner")
    if replay.returncode:
        raise ReviewError("The reproducer or sandbox exited unsuccessfully")
    lines = replay.stdout.splitlines()
    matches = [line for line in lines if line.startswith(RESULT_PREFIX)]
    if len(matches) != 1 or lines[-1] != matches[0]:
        raise ReviewError("Expected exactly one SIEVARY_RESULT line at the end of stdout")
    if len(matches[0].encode("utf-8")) > EVIDENCE_TEXT_LIMIT:
        raise ReviewError("SIEVARY_RESULT exceeds the evidence record limit")
    result = load_object(matches[0].removeprefix(RESULT_PREFIX).encode("utf-8"), "reproducer result")
    if not isinstance(result.get("bug_present"), bool):
        raise ReviewError("SIEVARY_RESULT bug_present must be a boolean")
    if not all(isinstance(result.get(key), str) for key in ("observed", "expected", "detail")):
        raise ReviewError("SIEVARY_RESULT observed, expected and detail must be strings")
    return result


def fetch_main(repo):
    url = urlsplit(repo)
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ReviewError("Checking main requires a canonical HTTPS upstream repository")
    with TemporaryDirectory(prefix="sievary-main-") as directory:
        environment = {"PATH": os.defpath, "HOME": directory, "GIT_CONFIG_NOSYSTEM": "1",
                       "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0"}
        try:
            result = subprocess.run(
                ["git", "-c", "http.followRedirects=false", "-c", "protocol.allow=never",
                 "-c", "protocol.https.allow=always", "ls-remote", "--exit-code", "--",
                 repo, "refs/heads/main"],
                cwd=directory, env=environment, stdin=subprocess.DEVNULL, capture_output=True,
                text=True, timeout=25, check=True,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise ReviewError("Unable to resolve upstream refs/heads/main") from exc
    match = re.fullmatch(r"([0-9a-f]{40})\trefs/heads/main\s*", result.stdout)
    if not match:
        raise ReviewError("Upstream main returned no unambiguous commit")
    checked_at = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    return match[1], checked_at


def _replay_lane(source, metadata, review_root, requested, build_receipt=None):
    target, spec = metadata["target"], metadata["reproducer"]
    env = {"runner_env": spec["runner_env"]}
    lane = {"commit": None, "requested_commit": requested, "protocol_valid": False}
    try:
        build = load_build_receipt(build_receipt, target) if build_receipt is not None else None
        replay = run_reproducer(source, distribution=target["project"], environment=spec["runner_env"],
                                review_root=review_root, timeout=spec.get("timeout_s", 120),
                                verify_build=build is not None)
        env.update(replay.environment or {})
        lane.update({"returncode": replay.returncode, "stdout": replay.stdout[:EVIDENCE_TEXT_LIMIT],
                     "stderr": replay.stderr[:EVIDENCE_TEXT_LIMIT],
                     "transcript_excerpt": max(len(replay.stdout), len(replay.stderr)) > EVIDENCE_TEXT_LIMIT,
                     "stdout_sha256": replay.stdout_sha256, "stderr_sha256": replay.stderr_sha256})
        parsed = parse_protocol(replay)
        lane.update({key: parsed[key] for key in ("bug_present", "observed", "expected", "detail")})
        if target["project"] not in env.get("packages", {}):
            raise ReviewError("The target distribution was missing from the replay environment")
        if lane["expected"] != metadata["claim"]["expected"]:
            raise ReviewError("The reproducer expected value differs from the candidate metadata")
        if lane["bug_present"] and lane["observed"] != metadata["claim"]["observed"]:
            raise ReviewError("The reproducer described a different discrepancy from the candidate")
        lane["protocol_valid"] = True
        lane["commit"] = verify_runtime(env.get("runtime", {}), requested, build)
        if build is not None:
            env["build_receipt"] = build
    except (ReviewError, OSError) as exc:
        lane["error"] = str(exc)
    return lane, env


def reproduce(candidate, schemas, projects, review_root, argv, *, main_review_root=None,
              pinned_build_receipt=None, main_build_receipt=None):
    checks, inputs = intake(candidate, projects)
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise ReviewError(f"Run G0 before replay. Failed checks: {', '.join(failed)}")
    metadata = candidate.metadata
    target, spec = metadata["target"], metadata["reproducer"]
    pinned = {"commit": None, "requested_commit": target["pinned_commit"]}
    main = {"commit": None}
    environments = {}
    verdict = "inconclusive"
    if candidate_file(candidate.path, spec["path"]).suffix != ".py":
        summary = "The local runner has no R environment backend."
    else:
        source = candidate.read(spec["path"])
        inputs[spec["path"]] = hashlib.sha256(source).hexdigest()
        pinned, environments["pinned"] = _replay_lane(source, metadata, review_root, target["pinned_commit"],
                                                      pinned_build_receipt)
        if main_review_root is not None:
            try:
                revision, checked_at = fetch_main(target["repo"])
                main, environments["main"] = _replay_lane(source, metadata, main_review_root, revision, main_build_receipt)
                main["head_checked_at"] = checked_at
            except ReviewError as exc:
                main["error"] = str(exc)
        if pinned.get("commit") and pinned["bug_present"] is False:
            verdict, summary = "fail", "The sandbox replay agreed with the reference at the pinned revision."
        elif pinned.get("commit") and main.get("commit"):
            if main["bug_present"]:
                verdict, summary = "pass", "Both verified runtime revisions reproduced the claimed discrepancy."
            else:
                verdict, summary = "fail", "The discrepancy reproduced at the pinned revision and was absent at checked main."
                main["already_fixed"] = True
        elif pinned.get("commit"):
            summary = "The pinned runtime reproduced the discrepancy. Current main remains unverified."
        elif pinned.get("protocol_valid"):
            description = "showed the discrepancy" if pinned["bug_present"] else "agreed with the reference"
            summary = f"The local replay {description}. The pinned runtime revision remains unverified."
        else:
            summary = f"Pinned replay incomplete. {pinned['error']}"[:300]
    kind = "review_installations" if pinned_build_receipt or main_build_receipt else "runtime_git_metadata"
    env = {"runner_env": spec["runner_env"], "provenance": {"kind": kind, **environments}}
    if "pinned" in environments:
        env.update(environments["pinned"])
    return append_script_record(candidate, schemas, gate="G1", verdict=verdict, summary=summary,
                                inputs=inputs, result={"pinned": pinned, "main": main}, env=env,
                                command=shlex.join(argv))
