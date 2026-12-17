"""Build and test pinned NumPy/SciPy wheels for the G6 script lane."""

from collections import Counter
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import signal
import subprocess
import tempfile
import tomllib
import xml.etree.ElementTree as ET
from zipfile import ZipFile


CACHE = Path(os.environ.get("SIEVARY_NATIVE_CACHE", "~/.cache/sievary/native")).expanduser().resolve()
PYTHON = "/usr/bin/python3"
BUILD_PYTHON = "/job/env/bin/python"
BUILD_OPTIONS = ["-Cbuild-dir=/job/build", "-Ccompile-args=-j2", "-Csetup-args=-Dblas=blas", "-Csetup-args=-Dlapack=lapack"]


class NativeUnavailable(Exception):
    """The native gate could not establish a scientific result."""


class PatchRejected(Exception):
    """The candidate's diff did not apply to the pinned upstream source."""


def git(source, *args):
    return subprocess.check_output(["git", "-C", str(source), *args], text=True, stderr=subprocess.STDOUT, timeout=600)


@contextmanager
def pinned_source(project, remote, pin):
    if project not in {"numpy", "scipy"} or not re.fullmatch(r"[0-9a-f]{40}", pin):
        raise NativeUnavailable("A native recipe and a full upstream commit are required.")
    parent = CACHE / "sources"
    parent.mkdir(parents=True, exist_ok=True)
    dest = parent / f"{project}-{pin}"
    with (parent / f".{project}-{pin}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not dest.exists():
            with tempfile.TemporaryDirectory(dir=parent) as tmp:
                source = Path(tmp) / "src"
                source.mkdir()
                git(source, "init", "-q")
                git(source, "remote", "add", "origin", remote)
                git(source, "fetch", "--depth=1", "--no-tags", "origin", pin)
                git(source, "checkout", "--detach", pin)
                git(source, "submodule", "update", "--init", "--recursive", "--depth=1", "--jobs", "2")
                source.rename(dest)
        submodules = git(dest, "submodule", "status", "--recursive").splitlines()
        if (git(dest, "remote", "get-url", "origin").strip().removesuffix(".git") != remote.removesuffix(".git")
                or git(dest, "rev-parse", "HEAD").strip() != pin
                or git(dest, "status", "--porcelain", "--ignored", "--ignore-submodules=none").strip()
                or any(not line.startswith(" ") for line in submodules)):
            raise NativeUnavailable("The cached checkout does not match the clean upstream pin and submodules.")
    yield dest, {line.split()[1]: line.split()[0] for line in submodules}


def sandbox(args, mounts, log, *, timeout, fortran=None, source_date_epoch=None, cwd="/tmp"):
    cmd = ["systemd-run", "--user", "--wait", "--quiet", "--pipe", "--collect",
           "-p", "MemoryMax=5G", "-p", "TasksMax=128", "-p", "CPUQuota=200%", "-p", "Nice=12",
           "-p", f"RuntimeMaxSec={timeout}s", "bwrap", "--unshare-all", "--unshare-user", "--disable-userns",
           "--die-with-parent", "--new-session", "--clearenv", "--ro-bind", "/usr", "/usr",
           "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib", "/lib64",
           "--proc", "/proc", "--dev", "/dev", "--size", "536870912", "--tmpfs", "/tmp", "--chdir", cwd]
    for mode, source, target in mounts:
        cmd += [mode, str(source), target]
    if fortran:
        cmd += ["--ro-bind", str(fortran), "/toolchain", "--setenv", "FC", "/toolchain/gfortran-local"]
    env = {"HOME": "/tmp", "PATH": "/job/env/bin:/usr/bin", "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
           "PIP_NO_INDEX": "1", "PIP_FIND_LINKS": "/wheelhouse",
           "PIP_DISABLE_PIP_VERSION_CHECK": "1"}
    if source_date_epoch is not None:
        env["SOURCE_DATE_EPOCH"] = source_date_epoch
    for key, val in env.items():
        cmd += ["--setenv", key, val]
    with log.open("wb") as out:
        return subprocess.run(cmd + ["--remount-ro", "/", "--", *args], stdout=out, stderr=subprocess.STDOUT, timeout=timeout + 30).returncode


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def native_members(wheel):
    """Fingerprint the loadable native modules inside the wheel."""
    hashes = {}
    with ZipFile(wheel) as archive:
        for name in sorted(archive.namelist()):
            if name.endswith((".so", ".pyd", ".dylib")):
                with archive.open(name) as stream:
                    hashes[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return hashes


def numstat(patch, strip):
    output = subprocess.check_output(["git", "apply", "--numstat", "-z", f"-p{strip}", "--", patch.resolve()],
                                     cwd="/", stderr=subprocess.STDOUT)
    files, added, removed = [], 0, 0
    for entry in output.split(b"\0"):
        if entry:
            ins, dels, name = entry.split(b"\t", 2)
            files.append(str(local_path(os.fsdecode(name))))
            added += int(ins)
            removed += int(dels)
    if not files:
        raise NativeUnavailable("The patch has no source files to measure.")
    return {"files": sorted(files), "added": added, "removed": removed}


def local_path(name):
    path = PurePosixPath(name)
    if not path.parts or path.is_absolute() or ".." in path.parts or path.parts[0].startswith("-"):
        raise NativeUnavailable(f"Invalid upstream path {name!r}.")
    return path


def pytest_exit(code):
    if code < 0:
        try:
            return f"signal {signal.Signals(-code).name}, return code {code}"
        except ValueError:
            pass
    return f"exit {code}"


def pytest_result(path, code, args):
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError) as exc:
        raise NativeUnavailable(f"Pytest produced no readable JUnit result ({pytest_exit(code)}).") from exc
    cases = {}
    for case in root.iter("testcase"):
        name = case.get("classname", "") + "::" + case.get("name", "")
        if name in cases:
            raise NativeUnavailable(f"Duplicate JUnit testcase {name!r}.")
        cases[name] = next((label for tag, label in (("error", "error"), ("failure", "failed"), ("skipped", "skipped"))
                            if case.find(tag) is not None), "passed")
    counts = dict(Counter(cases.values()))
    if not cases or code not in (0, 1) or counts.get("error") or (code == 1) != bool(counts.get("failed")):
        raise NativeUnavailable(f"Pytest did not finish cleanly ({pytest_exit(code)}, {counts}).")
    return {"exit": code, "counts": counts, "failed": sorted(k for k, v in cases.items() if v == "failed"),
            "command": shlex.join(args)}, cases


def collect_pytest(xml, retained, code, args):
    if xml.is_symlink() or not xml.is_file() or xml.stat().st_size > 32 * 1024 * 1024:
        raise NativeUnavailable(f"Missing or invalid {retained.name} artifact ({pytest_exit(code)}). "
                                "The runner could not attribute an outcome to a test.")
    shutil.copyfile(xml, retained)
    return pytest_result(retained, code, args)


def judge(runs, scope_ok):
    before, b = runs["before"]
    after, a = runs["after"]
    base, original = runs["neighbors-base"]
    patched, changed = runs["neighbors-full"]
    new = sorted(set(patched["failed"]) - set(base["failed"]))
    lost = sorted(k for k, v in original.items() if k not in changed or (v == "passed" and changed[k] != "passed"))
    preserved = set(b) == set(a) and all(a[k] == "passed" for k, v in b.items() if v in {"failed", "passed"})
    result = {"test_fails_before": bool(before["failed"]), "test_passes_after": bool(after["counts"].get("passed")) and
              after["exit"] == 0 and preserved, "regression_test": {"before": before, "after": after},
              "neighbor_tests": {"command": patched["command"], "baseline_counts": base["counts"],
                                 "patched_counts": patched["counts"], "baseline_failures": base["failed"],
                                 "patched_failures": patched["failed"], "new_failures": new, "lost_tests": lost}}
    if not original or not base["counts"].get("passed"):
        return "inconclusive", "No passing baseline neighbor test was exercised.", result
    if not scope_ok or not result["test_fails_before"] or not result["test_passes_after"] or new or lost:
        return "fail", "The patch did not satisfy the regression, neighbor, or scope check.", result
    return "pass", (f"{len(before['failed'])} selected regression cases failed before and passed after. "
                    f"All {base['counts']['passed']} passing baseline neighbors still pass."), result


def run(cand, repo, work, result, strip, budgets, *, revision=None):
    from native_replay import retain_pair
    from pytest_config import pytest_invocation, stage_config
    from sievary.cli import load_projects
    from sievary.files import json_bytes
    from sandbox import tilde

    target = cand.metadata["target"]
    project, pin = target["project"], revision or target["pinned_commit"]
    policy = load_projects(repo).get(project, {})
    remote = policy.get("repo")
    patch = cand.metadata["patch"]
    receipt = {"project": project, "pin": pin, "remote": remote, "phases": {}, "commands": {},
               "runner_sha256": {name: digest(Path(__file__).with_name(name))
                                 for name in ("native_g6.py", "g6.py", "native_replay.py", "pytest_config.py")}}
    try:
        if not remote or policy.get("opt_out") or remote != target["repo"]:
            raise NativeUnavailable("Target does not match an enabled project in the upstream registry.")
        neighbor = patch.get("neighbor_selector", "")
        selector = patch.get("test_selector", "")
        if not neighbor or not selector:
            raise NativeUnavailable("Native review needs both a regression selector and neighboring tests.")
        for name in (neighbor, selector if "::" in selector else neighbor):
            if local_path(name.split("::")[0]).parts[0] != project:
                raise NativeUnavailable("The test path must be inside the upstream package.")
        inputs = work / "inputs"
        inputs.mkdir()
        for key in ("fix", "test"):
            (inputs / f"{key}.patch").write_bytes(cand.read(patch[key]))
        receipt["patches"] = {key: digest(inputs / f"{key}.patch") for key in ("fix", "test")}
        stats = {key: numstat(inputs / f"{key}.patch", strip) for key in ("fix", "test")}
        result["diff_stats"] = stats
        sizes = {key: [group["added"] + group["removed"], budgets[key]] for key, group in stats.items()}
        result["scope_budget"] = {f"{key}_lines": limits for key, limits in sizes.items()}
        test_only = all("tests" in PurePosixPath(name).parts[:-1] for name in stats["test"]["files"])
        implementation = all("tests" not in PurePosixPath(name).parts[:-1] and not name.startswith("doc")
                             for name in stats["fix"]["files"])
        result["scope_ok"] = test_only and implementation and all(actual <= limit for actual, limit in sizes.values())
        if not (test_only and implementation):
            raise PatchRejected("The test-only and implementation diffs must target their respective paths.")
        wheels = CACHE / "wheelhouse"
        if not wheels.is_dir():
            raise NativeUnavailable("The offline binary wheelhouse is missing. See pipeline/agents/native-builds.md.")
        receipt["wheelhouse"] = {p.name: digest(p) for p in sorted(wheels.glob("*.whl"))}
        with pinned_source(project, remote, pin) as (source, submodules), tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            config = stage_config(target, pin, work, sources=(source,))
            receipt["pytest_config"] = result["pytest_config"] = config
            receipt["submodules"] = submodules
            source_date_epoch = git(source, "show", "-s", "--format=%ct", pin).strip()
            receipt["source_date_epoch"] = source_date_epoch
            requirements = tomllib.loads((source / "pyproject.toml").read_text())["build-system"]["requires"]
            upstream = work / "upstream"
            for name in result["diff_stats"]["fix"]["files"]:
                dest = upstream / local_path(name)
                if git(source, "ls-files", "--", name).strip() == name:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(subprocess.check_output(["git", "-C", str(source), "show", f"{pin}:{name}"]))
            result["upstream_copies_dir"] = tilde(upstream)
            job = Path(tmp) / "job"
            job.mkdir()
            fortran = (CACHE / "fortran").resolve() if (CACHE / "fortran/gfortran-local").is_file() else None
            mounts = [("--bind", job, "/job"), ("--ro-bind", source, "/upstream"), ("--ro-bind", inputs, "/inputs"),
                      ("--ro-bind", wheels, "/wheelhouse")]

            def execute(label, args, mounts=mounts, *, timeout=1200, patching=False):
                log = work / f"{label}.log"
                receipt["commands"][label] = args
                code = sandbox(args, mounts, log, timeout=timeout, fortran=fortran, source_date_epoch=source_date_epoch)
                if code:
                    why = PatchRejected if patching else NativeUnavailable
                    raise why(f"{label} exited {code}. See {log.name}.")
                return log

            execute("copy", ["cp", "-a", "/upstream", "/job/source"])
            execute("venv", [PYTHON, "-m", "venv", "/job/env"])
            execute("requirements", [BUILD_PYTHON, "-m", "pip", "install", "--only-binary=:all:", *requirements,
                                     "ninja", "patchelf", "pytest", "hypothesis", "mpmath", "pytest-timeout"])
            execute("environment", [BUILD_PYTHON, "-m", "pip", "freeze", "--all"])
            runs = {}
            baseline_binaries = {}
            for phase, patch_name in (("base", None), ("tests", "test"), ("full", "fix")):
                if patch_name:
                    apply = ["git", "-C", "/job/source", "apply", f"-p{strip}"]
                    execute(f"check-{patch_name}", apply + ["--check", f"/inputs/{patch_name}.patch"], patching=True)
                    execute(f"apply-{patch_name}", apply + [f"/inputs/{patch_name}.patch"], patching=True)
                out = Path(tmp) / phase
                out.mkdir()
                build_mounts = mounts + [("--bind", out, "/out")]
                execute(f"build-{phase}", [BUILD_PYTHON, "-m", "pip", "wheel", "--no-build-isolation", "--no-deps",
                                           "--wheel-dir=/out", *BUILD_OPTIONS, "/job/source"], build_mounts, timeout=5400)
                outputs = list(out.glob(f"{project}-*.whl"))
                if len(outputs) != 1 or outputs[0].is_symlink() or not outputs[0].is_file():
                    raise NativeUnavailable(f"Build {phase} produced no unique regular wheel.")
                wheel = outputs[0]
                site = Path(tmp) / f"site-{phase}"
                site.mkdir()
                install = [("--ro-bind", job / "env", "/job/env"), ("--ro-bind", out, "/wheels"), ("--bind", site, "/site")]
                execute(f"install-{phase}", [BUILD_PYTHON, "-m", "pip", "install", "--no-index", "--no-deps",
                                             "--target=/site", f"/wheels/{wheel.name}"], install)
                test_mounts = [("--ro-bind", job / "env", "/job/env"), ("--ro-bind", site, "/site")]
                prefix = [BUILD_PYTHON, "-I", "-B", "-c"]
                # /site is the only package overlay, and the interpreter starts outside the source tree.
                probe = ("import importlib,json,sys; from pathlib import Path; sys.path.insert(0,'/site'); "
                         "p=importlib.import_module(sys.argv[1]); v=importlib.import_module(sys.argv[1]+'.version'); "
                         "print(json.dumps(dict(version=p.__version__,revision=v.git_revision,origin=p.__file__,python=sys.version)))")
                log = execute(f"import-{phase}", prefix + [probe, project], test_mounts)
                runtime = json.loads(log.read_text().strip())
                if runtime["revision"] != pin or not PurePosixPath(runtime["origin"]).is_relative_to(f"/site/{project}"):
                    raise NativeUnavailable(f"{phase} imported a distribution outside the pinned wheel.")
                binaries = native_members(wheel)
                if not binaries:
                    raise NativeUnavailable(f"The {phase} wheel contains no compiled extension.")
                if phase == "base":
                    baseline_binaries = binaries
                changed = sorted(name for name in binaries.keys() | baseline_binaries.keys()
                                 if binaries.get(name) != baseline_binaries.get(name))
                receipt["phases"][phase] = {"wheel": wheel.name, "wheel_sha256": digest(wheel), "runtime": runtime,
                                            "native_member_count": len(binaries), "changed_native_members": changed,
                                            "native_members_sha256": hashlib.sha256(json_bytes(binaries)).hexdigest()}
                result["runtime"]["version"] = runtime["version"]
                for label in {"base": ["neighbors-base"], "tests": ["before"], "full": ["after", "neighbors-full"]}[phase]:
                    xml_dir = Path(tmp) / f"xml-{label}"
                    xml_dir.mkdir()
                    selected = label in ("before", "after")
                    test_target = selector if selected and "::" in selector else neighbor
                    options, config_mounts, cwd = pytest_invocation(config, work, "/site", site / project, test_target)
                    args = prefix + ["import sys; sys.path.insert(0,'/site'); import pytest; sys.exit(pytest.main(sys.argv[1:]))",
                                     *options]
                    if selected and "::" not in selector:
                        args += ["-k", selector]
                    receipt["commands"][label] = args
                    pytest_mounts = test_mounts + [("--bind", xml_dir, "/out"), *config_mounts]
                    code = sandbox(args, pytest_mounts, work / f"{label}.log", timeout=1200, cwd=cwd)
                    runs[label] = collect_pytest(xml_dir / "results.xml", work / f"{label}.xml", code, args)
            verdict, summary, checks = judge(runs, result["scope_ok"])
            result.update(checks)
            if verdict == "pass":
                retain_pair(receipt, Path(tmp), CACHE)
    except (NativeUnavailable, PatchRejected, OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        verdict = "fail" if isinstance(exc, PatchRejected) else "inconclusive"
        summary = str(exc)[:290]
    receipt["log_sha256"] = {p.name: digest(p) for p in sorted(work.glob("*.log"))}
    receipt["junit_sha256"] = {p.name: digest(p) for p in sorted(work.glob("*.xml"))}
    data = json_bytes(receipt)
    (work / "build-receipt.json").write_bytes(data)
    result["build_receipt_sha256"] = hashlib.sha256(data).hexdigest()
    result["build_receipt"] = receipt
    return verdict, summary
