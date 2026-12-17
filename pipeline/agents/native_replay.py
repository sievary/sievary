"""Retain and stage G6's exact native wheels for a private cold replay."""

import hashlib
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from sievary.files import json_bytes
from native_g6 import CACHE, NativeUnavailable, digest


def wheel_path(name, sha, project):
    if (Path(name).name != name or not name.startswith(project + "-") or not name.endswith(".whl")
            or not re.fullmatch(r"[0-9a-f]{64}", sha)):
        raise NativeUnavailable("Invalid native wheel identity in the build receipt.")
    return Path(sha) / name


def copy_verified(source, target, sha):
    if source.is_symlink() or not source.is_file():
        raise NativeUnavailable(f"The recorded wheel {source.name} is unavailable.")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    if digest(target) != sha:
        raise NativeUnavailable(f"The bytes of {source.name} disagree with the recorded SHA-256.")


def retain_pair(build, directory, cache=CACHE):
    """Keep immutable copies under their digests. The input has base/ and full/ subdirectories."""
    for phase in ("base", "full"):
        info = build["phases"][phase]
        sha = info["wheel_sha256"]
        path = wheel_path(info["wheel"], sha, build["project"])
        target = cache / "artifacts" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as tmp:
            new = Path(tmp) / target.name
            copy_verified(directory / phase / target.name, new, sha)
            new.replace(target)


def stage_native_wheels(record, workdir, cache=CACHE):
    """Return reviewer-visible paths, or None for gates without a native build receipt."""
    result = (record or {}).get("result") or {}
    build = result.get("build_receipt")
    if not build:
        return None
    if (record.get("gate") != "G6" or record.get("lane") != "script" or record.get("verdict") != "pass"
            or build.get("pin") != record["inputs"]["upstream_commit"]
            or hashlib.sha256(json_bytes(build)).hexdigest() != result.get("build_receipt_sha256")):
        raise NativeUnavailable("The successful G6 script record does not bind this native build.")
    project = build["project"]
    if project not in {"numpy", "scipy"}:
        raise NativeUnavailable("There is no cold replay recipe for this native project.")
    target = workdir / "wheels"
    if target.exists():
        raise NativeUnavailable("The cold packet already has a wheel directory.")
    with TemporaryDirectory(dir=workdir) as tmp:
        staged = Path(tmp) / "wheels"
        paths = {}
        for phase, label in (("base", "pristine"), ("full", "patched")):
            info = build["phases"][phase]
            sha = info["wheel_sha256"]
            path = wheel_path(info["wheel"], sha, project)
            copy_verified(cache / "artifacts" / path, staged / phase / path.name, sha)
            paths[label] = f"wheels/{phase}/{path.name}"
        paths["dependencies"] = []
        if project == "scipy":
            deps = [(n, h) for n, h in build["wheelhouse"].items() if n.startswith("numpy-")]
            if len(deps) != 1:
                raise NativeUnavailable("The SciPy build receipt does not identify one NumPy dependency wheel.")
            name, sha = deps[0]
            wheel_path(name, sha, "numpy")
            copy_verified(cache / "wheelhouse" / name, staged / "dependencies" / name, sha)
            paths["dependencies"].append(f"wheels/dependencies/{name}")
        staged.rename(target)
    return paths
