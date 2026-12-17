"""Bind an explicitly trusted local build receipt to the replay installation."""

from datetime import datetime
import hashlib
import re

from .files import ReviewError, load_object, read_file


def load_build_receipt(path, target):
    raw = read_file(path)
    receipt = load_object(raw, path)
    fields = {
        "schema", "project", "repo", "commit", "source_tree_clean", "wheel_sha256",
        "installed_record_sha256", "built_at", "build_command",
    }
    if not fields <= receipt.keys():
        raise ReviewError("Build receipt is missing required fields")
    if (receipt["schema"] != "sievary.wheel-build/v0" or receipt["project"] != target["project"]
            or receipt["repo"] != target["repo"] or receipt["source_tree_clean"] is not True):
        raise ReviewError("Build receipt must describe a clean build of this target repository")
    if not re.fullmatch(r"[0-9a-f]{40}", str(receipt["commit"])):
        raise ReviewError("Build receipt has no full source revision")
    if any(not re.fullmatch(r"[0-9a-f]{64}", str(receipt[key]))
           for key in ("wheel_sha256", "installed_record_sha256")):
        raise ReviewError("Build receipt has invalid wheel or installed RECORD hashes")
    try:
        if datetime.fromisoformat(receipt["built_at"]).utcoffset() is None:
            raise ValueError("missing timezone")
    except (TypeError, ValueError) as exc:
        raise ReviewError("Build receipt requires a timezone-aware timestamp") from exc
    if not isinstance(receipt["build_command"], str) or not receipt["build_command"].strip():
        raise ReviewError("Build receipt requires the exact build command")
    return {key: receipt[key] for key in fields} | {"receipt_sha256": hashlib.sha256(raw).hexdigest()}


def verify_runtime(runtime, requested, build=None):
    if runtime.get("in_review_environment") is not True:
        raise ReviewError("The target did not import from the named review environment")
    revision = runtime.get("git_revision")
    if build is None:
        if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise ReviewError("The installed runtime has no full revision")
        if not revision.startswith(requested):
            raise ReviewError(f"Runtime revision {revision} does not match requested revision {requested}")
        return revision
    if not build["commit"].startswith(requested):
        raise ReviewError("The trusted build receipt does not match the requested revision")
    if isinstance(revision, str) and re.fullmatch(r"[0-9a-f]{7,40}", revision) and not build["commit"].startswith(revision):
        raise ReviewError("The installed runtime reports a revision inconsistent with the build receipt")
    for key in ("wheel_sha256", "installed_record_sha256"):
        if runtime.get(key) != build[key]:
            raise ReviewError(f"The installed runtime does not match the build receipt's {key}")
    if runtime.get("installed_files_verified") is not True:
        raise ReviewError("The installed distribution files do not match the installed RECORD")
    return build["commit"]


def verify_release_runtime(project, runtime, artifact):
    if not artifact.get("installed_record_sha256") or not artifact.get("sha256") or not artifact.get("version"):
        raise ReviewError(f"Missing verified release for {project}")
    if (runtime.get("in_review_environment") is not True or runtime.get("installed_files_verified") is not True
            or runtime.get("version") != artifact["version"] or runtime.get("wheel_sha256") != artifact["sha256"]
            or runtime.get("installed_record_sha256") != artifact["installed_record_sha256"]):
        raise ReviewError(f"The running {project} installation did not match its verified release receipt")
