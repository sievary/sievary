"""Exercise the submitted Python patches against G1's verified pinned installation."""

from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from native_g6 import (NativeUnavailable, PatchRejected, collect_pytest, digest, judge,
                       local_path, numstat, sandbox)
from pytest_config import pytest_invocation, stage_config
from sandbox import tilde
from sievary.files import ReviewError
from sievary.provenance import verify_runtime
from sievary.replay import run_reproducer


def verified_package(cand, envdir, pkg, g1):
    meta = cand.metadata
    pinned = g1["result"].get("pinned", {})
    g1_env = g1["env"].get("provenance", {}).get("pinned", {})
    build = g1_env.get("build_receipt")
    pin = verify_runtime(g1_env.get("runtime", {}), meta["target"]["pinned_commit"], build)
    if pinned.get("commit") != pin or pinned.get("bug_present") is not True:
        raise NativeUnavailable("G1 has no verified discrepancy on the candidate's pinned revision.")
    env = meta["reproducer"]["runner_env"]
    if envdir.name != env or not (envdir / "bin/python").is_file():
        raise NativeUnavailable(f"The pinned {env} review installation is unavailable.")
    replay = run_reproducer(b"pass\n", distribution=meta["target"]["project"], environment=env,
                            review_root=envdir.parent, timeout=90, verify_build=bool(build))
    if replay.returncode != 0 or replay.environment is None:
        raise NativeUnavailable("The selected Python environment did not finish its identity check.")
    runtime = replay.environment.get("runtime", {})
    revision = verify_runtime(runtime, pin, build)
    relative = Path(runtime["origin"]).relative_to("/opt/env").parent
    if relative.name != pkg or relative.parent.name not in {"site-packages", "dist-packages"}:
        raise NativeUnavailable("The authenticated package is outside the expected installation layout.")
    return relative, {"env": env, "package": pkg, "python": tilde(envdir / "bin/python"),
                      "version": runtime["version"], "commit": revision, "origin": runtime["origin"],
                      **{k: runtime[k] for k in ("wheel_sha256", "installed_record_sha256") if k in runtime}}


def run(cand, work, result, envdir, pkg, g1, strip, budgets):
    patch = cand.metadata["patch"]
    result["runner_sha256"] = {name: digest(Path(__file__).with_name(name))
                               for name in ("g6.py", "python_g6.py", "native_g6.py", "pytest_config.py")}
    try:
        relative, runtime = verified_package(cand, envdir, pkg, g1)
        result["runtime"] = runtime
        config = stage_config(cand.metadata["target"], runtime["commit"], work, sources=(envdir.parent / "source",))
        result["pytest_config"] = config
        inputs = work / "inputs"
        inputs.mkdir()
        for key in ("fix", "test"):
            (inputs / f"{key}.patch").write_bytes(cand.read(patch[key]))
        stats = {key: numstat(inputs / f"{key}.patch", strip) for key in ("fix", "test")}
        result["diff_stats"] = stats
        sizes = {f"{key}_lines": [group["added"] + group["removed"], budgets[key]] for key, group in stats.items()}
        result["scope_budget"] = sizes
        for key, group in stats.items():
            for name in group["files"]:
                parts = local_path(name).parts
                if parts[0] != pkg or ("tests" in parts[:-1]) != (key == "test"):
                    result["scope_ok"] = False
                    raise PatchRejected("The regression and fix must target their respective package paths.")
        result["scope_ok"] = all(actual <= limit for actual, limit in sizes.values())
        selector, neighbor = patch.get("test_selector"), patch.get("neighbor_selector")
        if not selector or not neighbor:
            raise NativeUnavailable("Python patch review needs regression and neighbor selectors.")
        for name in (selector if "::" in selector else neighbor, neighbor):
            if local_path(name.split("::")[0]).parts[0] != pkg:
                raise NativeUnavailable("A test selector is outside the target package.")

        site = envdir / relative.parent
        source = envdir / relative
        upstream = work / "upstream"
        for name in stats["fix"]["files"]:
            original = site / name
            if original.is_file():
                target = upstream / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(original.read_bytes())
        if upstream.is_dir():
            result["upstream_copies_dir"] = tilde(upstream)

        with TemporaryDirectory(dir=work) as tmp:
            root = Path(tmp)
            tree = root / "tree"
            shutil.copytree(source, tree / pkg, symlinks=True)
            mount_point = "/opt/env/" + relative.as_posix()
            runs = {}
            for phase, fragment, labels in (("base", None, ("neighbors-base",)), ("tests", "test", ("before",)),
                                           ("full", "fix", ("after", "neighbors-full"))):
                if fragment:
                    mounts = [("--bind", tree, "/tree"), ("--ro-bind", inputs, "/inputs")]
                    log = work / f"apply-{fragment}.log"
                    args = ["git", "-C", "/tree", "apply", f"-p{strip}", "--", f"/inputs/{fragment}.patch"]
                    if sandbox(args, mounts, log, timeout=60):
                        raise PatchRejected(f"The {fragment} patch does not apply to the pinned installation.")
                for label in labels:
                    output = root / label
                    output.mkdir()
                    mounts = [("--ro-bind", envdir, "/opt/env"), ("--ro-bind", tree / pkg, mount_point),
                              ("--bind", output, "/out")]
                    selected = label in ("before", "after")
                    target = selector if selected and "::" in selector else neighbor
                    options, config_mounts, cwd = pytest_invocation(
                        config, work, f"/opt/env/{relative.parent.as_posix()}", tree / pkg, target)
                    args = ["/opt/env/bin/python", "-I", "-B", "-m", "pytest", *options]
                    if selected and "::" not in selector:
                        args += ["-k", selector]
                    code = sandbox(args, mounts + config_mounts, work / f"{label}.log", timeout=1200, cwd=cwd)
                    runs[label] = collect_pytest(output / "results.xml", work / f"{label}.xml", code, args)
            verdict, summary, checks = judge(runs, result["scope_ok"])
            result["junit_sha256"] = {p.name: digest(p) for p in sorted(work.glob("*.xml"))}
            result.update(checks)
            return verdict, summary
    except (NativeUnavailable, PatchRejected, ReviewError, OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        return ("fail" if isinstance(exc, PatchRejected) else "inconclusive"), str(exc)[:290]
