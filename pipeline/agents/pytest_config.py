"""Stage the exact upstream pytest settings for G6's three package states."""

import hashlib
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import tomllib


CONFIGS = ("pytest.toml", ".pytest.toml", "pytest.ini", ".pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg")


def git(source, *args):
    return subprocess.check_output(["git", "-C", source, *args], stderr=subprocess.DEVNULL, timeout=180)


def upstream_config(source, revision):
    """Return the first root configuration with pytest settings, in pytest's search order."""
    names = set(git(source, "ls-tree", "-z", "--name-only", revision, "--", *CONFIGS).decode().split("\0"))
    fallback = None
    for name in CONFIGS:
        if name not in names:
            continue
        raw = git(source, "show", f"{revision}:{name}")
        if name == "pyproject.toml":
            fallback = (name, raw)
            if "pytest" not in tomllib.loads(raw.decode()).get("tool", {}):
                continue
        if name in {"tox.ini", "setup.cfg"}:
            section = b"pytest" if name == "tox.ini" else b"tool:pytest"
            if not re.search(rb"(?m)^\s*\[" + section + rb"\]\s*(?:[#;].*)?$", raw):
                continue
        return name, raw
    return fallback or (None, b"")


def stage_config(target, revision, work, *, sources=()):
    """Read committed bytes, never the working tree; fetch the verified pin if it is absent locally."""
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("A full upstream commit is required for pytest configuration.")
    remote = target["repo"].rstrip("/").removesuffix(".git")
    project = target["project"]
    root = Path(os.environ.get("SIEVARY_SOURCE_ROOT", "~/.cache/sievary-w5-20261205/source")).expanduser()
    native = Path(os.environ.get("SIEVARY_NATIVE_CACHE", "~/.cache/sievary/native")).expanduser()
    with TemporaryDirectory() as temp:
        for source in (*sources, root / project, native / "sources" / f"{project}-{revision}"):
            if not source.is_dir():
                continue
            try:
                origin = git(source, "remote", "get-url", "origin").decode().strip().rstrip("/").removesuffix(".git")
                if origin == remote and git(source, "rev-parse", "--verify", f"{revision}^{{commit}}").decode().strip() == revision:
                    break
            except subprocess.CalledProcessError:
                continue
        else:
            source = Path(temp)
            git(source, "init", "--quiet", "--bare")
            git(source, "remote", "add", "origin", remote)
            git(source, "fetch", "--no-tags", "--depth=1", "--filter=blob:none", "origin", revision)
        name, raw = upstream_config(source, revision)
        has_root_hooks = bool(git(source, "ls-tree", revision, "--", "conftest.py"))
        hooks = git(source, "show", f"{revision}:conftest.py") if has_root_hooks else None
    directory = work / "pytest-config"
    directory.mkdir()
    (directory / (name or "pytest.ini")).write_bytes(raw)
    config = {"repo": remote, "commit": revision, "path": name, "sha256": hashlib.sha256(raw).hexdigest()}
    if hooks is not None:
        (directory / "conftest.py").write_bytes(hooks)
        (directory / project).mkdir()
        config["root_conftest_sha256"] = hashlib.sha256(hooks).hexdigest()
    return config


def pytest_options(config, site):
    filename = config["path"] or "pytest.ini"
    return ["-c", f"/pytest-config/{filename}", f"--rootdir={site}", "-p", "no:cacheprovider",
            "--junitxml=/out/results.xml", "-q", "-rf"]


def pytest_invocation(config, work, installed_root, package, target):
    """Collect tests below the actual repository hooks when the upstream supplies them."""
    mounts = [("--ro-bind", work / "pytest-config", "/pytest-config")]
    root, cutoff, cwd = installed_root, f"{installed_root}/{package.name}", "/tmp"
    if "root_conftest_sha256" in config:
        root = cutoff = cwd = "/pytest-config"
        mounts.append(("--ro-bind", package, f"{root}/{package.name}"))
    args = [*pytest_options(config, root), f"--confcutdir={cutoff}", f"{root}/{target}"]
    return args, mounts, cwd
