"""Identify where a patch ran and where its exact fragments apply."""

import hashlib
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from sievary.files import json_bytes


def tested_commit(candidate, record, hashes):
    """Require the current submission and a runtime or native-build receipt."""
    if not record or (record.get("candidate"), record.get("gate"), record.get("lane"), record.get("verdict")) != (
            candidate.metadata["id"], "G6", "script", "pass"):
        return None
    inputs = record["inputs"]
    pin = inputs.get("upstream_commit")
    if not re.fullmatch(r"[0-9a-f]{40}", pin or "") or not pin.startswith(candidate.metadata["target"]["pinned_commit"]):
        return None
    expected = {**hashes, "candidate.yaml": hashlib.sha256(candidate.manifest).hexdigest()}
    if any(inputs["files"].get(name) != digest for name, digest in expected.items()):
        return None
    result = record["result"]
    runtime = result.get("runtime", {})
    if runtime.get("commit") == pin and runtime.get("package") == candidate.metadata["target"]["project"]:
        return pin
    build = result.get("build_receipt", {})
    if (build.get("pin") == pin and build.get("project") == candidate.metadata["target"]["project"]
            and hashlib.sha256(json_bytes(build)).hexdigest() == result.get("build_receipt_sha256")):
        return pin
    return None


def patch_base(candidate, script_record, main_commit, checkout):
    """Apply test then fix to a temporary Git index populated from the requested commit."""
    patch = candidate.metadata.get("patch", {})
    fragments = {patch[k]: candidate.read(patch[k]) for k in ("test", "fix") if patch.get(k)}
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in fragments.items()}
    result = {
        "pinned_commit": candidate.metadata["target"]["pinned_commit"],
        "patch_tested_commit": tested_commit(candidate, script_record, hashes) if len(fragments) == 2 else None,
        "checked_main_commit": main_commit,
        "applies_to_checked_main": None,
        "fragment_sha256": hashes,
    }
    if len(fragments) != 2 or not re.fullmatch(r"[0-9a-f]{40}", main_commit or ""):
        result["reason"] = "Two fragments and the full checked main commit are required."
        return result

    env = {"PATH": os.defpath, "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}

    def git(directory, *args, data=None):
        return subprocess.run(["git", "-C", directory, *args], input=data, env=env, timeout=30,
                              capture_output=True)

    try:
        remote = git(checkout, "remote", "get-url", "origin")
        origin = remote.stdout.decode().strip().rstrip("/").removesuffix(".git")
        if remote.returncode or origin != candidate.metadata["target"]["repo"].rstrip("/").removesuffix(".git"):
            result["reason"] = "The source checkout does not identify the target upstream."
            return result
        objects = git(checkout, "rev-parse", "--path-format=absolute", "--git-path", "objects")
        with TemporaryDirectory() as scratch:
            if objects.returncode or git(scratch, "init", "--bare", "--quiet").returncode:
                result["reason"] = "The temporary index could not be prepared."
                return result
            (Path(scratch) / "objects/info/alternates").write_bytes(objects.stdout)
            if git(scratch, "read-tree", f"{main_commit}^{{commit}}").returncode:
                result["reason"] = "The source checkout lacks the tree for the checked main commit."
                return result
            for name, data in fragments.items():
                applied = git(scratch, "apply", "--cached", "--whitespace=nowarn",
                              f"-p{patch.get('strip', 1)}", data=data)
                if applied.returncode:
                    # Missing Git objects or an I/O failure cannot establish a conflict.
                    conflicts = (b"patch does not apply", b"does not exist in index", b"already exists in index",
                                 b"does not match index", b"corrupt patch", b"No valid patches")
                    if any(message in applied.stderr for message in conflicts):
                        result.update(applies_to_checked_main=False, failed_fragment=name)
                    else:
                        result["reason"] = "Git could not check the fragment against the available objects."
                    return result
        result["applies_to_checked_main"] = True
    except (OSError, subprocess.TimeoutExpired):
        result["reason"] = "Git could not finish the local application check."
    return result
