"""Build a pinned scientific package and attest its local review installation."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
from build_releases import verified_release_wheel
from wheel_receipts import digest, verify_installation

ROOT = Path(__file__).resolve().parents[1]
TEST_DEPS = {
    "dask": ("numpy", "scipy", "pytest", "pytest-cov", "pytest-timeout", "pytest-mock"),
    "networkx": ("pytest", "numpy", "scipy"),
    "xarray": ("pytest", "pytest-env", "pytest-timeout", "pytest-asyncio", "pytest-mypy-plugins",
               "hypothesis", "scipy", "dask[array]", "pint"),
}


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args], text=True).strip()


def verify_source(source, commit):
    if git(source, "rev-parse", "HEAD") != commit or git(source, "status", "--porcelain", "--ignore-submodules=none"):
        raise ValueError("The source revision or working tree changed")


def build(project, commit, root, reference):
    target = json.loads((ROOT / "targets/projects.json").read_text())[project]
    if target.get("opt_out"):
        raise ValueError(f"Local intake is disabled for {project}.")
    repo = target["repo"]
    root.mkdir(parents=True, exist_ok=False)
    src, wheels = root / "source", root / "wheels"
    wheels.mkdir()
    clone = ["git", "clone", "--quiet", "--no-checkout"]
    if project in TEST_DEPS:
        clone.append("--filter=blob:none")
    if reference is not None:
        partial = subprocess.run(["git", "-C", reference, "config", "--get-regexp",
                                  r"^remote\..+\.promisor$", "true"], capture_output=True).returncode == 0
        if not partial:
            clone.extend(["--reference-if-able", reference, "--dissociate"])
    subprocess.run([*clone, repo + ".git", src], check=True)
    git(src, "switch", "--quiet", "--detach", commit)
    git(src, "submodule", "update", "--init", "--recursive")
    verify_source(src, commit)

    env = root / "sp"
    native = project == "statsmodels"
    venv_args = ["--system-site-packages"] if native else []
    subprocess.run([sys.executable, "-m", "venv", *venv_args, env], check=True)
    python = str(env / "bin/python")
    pip = [python, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check"]
    compile_args = ["-Ccompile-args=-j2"] if native else []
    command = [*pip, "wheel", "--no-cache-dir", "--no-deps", "--wheel-dir", str(wheels),
               *compile_args, str(src)]
    epoch = git(src, "show", "-s", "--format=%ct", "HEAD")
    with (root / "build.log").open("w") as log:
        subprocess.run(command, env={**os.environ, "SOURCE_DATE_EPOCH": epoch}, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    verify_source(src, commit)
    wheel, = wheels.glob(f"{project}-*.whl")
    if not native:
        dependencies = root / "dependencies"
        dependencies.mkdir()
        with (root / "install.log").open("w") as log:
            subprocess.run([*pip, "download", "--index-url", "https://pypi.org/simple", "--only-binary=:all:",
                            "--dest", dependencies, wheel, *TEST_DEPS[project]], stdout=log, stderr=log, check=True)
            archives = {}
            for path in sorted(dependencies.glob("*.whl")):
                if path.name != wheel.name:
                    archives[path.name] = verified_release_wheel(path)
                elif digest(path) != digest(wheel):
                    raise ValueError("The downloaded project wheel differs from the local source build")
            subprocess.run([*pip, "install", "--no-compile", "--no-index", "--find-links", dependencies, wheel,
                            *TEST_DEPS[project]], stdout=log, stderr=log, check=True)
            subprocess.run([*pip, "check"], stdout=log, stderr=log, check=True)
        (root / "dependency-wheels.json").write_text(json.dumps(archives, indent=2) + "\n")
    else:
        subprocess.run([*pip, "install", "--no-compile", "--no-index", "--no-deps", "--ignore-installed", wheel],
                       check=True, stdout=subprocess.DEVNULL)
    dist, = env.glob(f"lib/python*/site-packages/{project}-*.dist-info")
    receipt = {
        "schema": "sievary.wheel-build/v0", "project": project, "repo": repo,
        "commit": commit, "source_tree_clean": True, **verify_installation(wheel, dist),
        "built_at": datetime.now(timezone.utc).isoformat(),
        "build_command": f"SOURCE_DATE_EPOCH={epoch} {shlex.join(command)}",
    }
    output = root / "receipt.json"
    temp = root / ".receipt.tmp"
    temp.write_text(json.dumps(receipt, indent=2) + "\n")
    temp.replace(output)
    return output


def main(project=None):
    parser = argparse.ArgumentParser(description=__doc__)
    if project is None:
        parser.add_argument("project", choices=["statsmodels", *TEST_DEPS])
    parser.add_argument("commit", help="full 40-character upstream Git revision")
    parser.add_argument("output", type=Path, help="new directory for source, wheel, sp/ and receipt.json")
    parser.add_argument("--reference", type=Path, help="optional local Git mirror to speed up the clone")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.commit):
        parser.error("Use a full lowercase upstream commit SHA.")
    try:
        print(build(project or args.project, args.commit, args.output.resolve(), args.reference))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Build receipt unavailable: {exc}. Build output: {args.output}/build.log")


if __name__ == "__main__":
    main()
