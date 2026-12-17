"""Prepare an isolated, verified stable-release environment for pilot projects."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from urllib.request import urlopen

from wheel_receipts import digest, verify_installation

PROJECTS = ("numpy", "pandas", "scipy", "statsmodels")


def pypi(project, version=None):
    path = project if version is None else f"{project}/{version}"
    with urlopen(f"https://pypi.org/pypi/{path}/json", timeout=30) as response:
        return json.load(response)


def verified_release_wheel(wheel, release=None):
    project, version, *_ = wheel.name.split("-")
    release = release or pypi(project, version)
    artifacts = [entry for entry in release["urls"] if entry["filename"] == wheel.name]
    sha = digest(wheel)
    if len(artifacts) != 1 or artifacts[0]["digests"]["sha256"] != sha or artifacts[0]["yanked"]:
        raise ValueError(f"PyPI could not confirm the selected wheel: {wheel.name}")
    artifact = artifacts[0]
    return {"version": version, "filename": wheel.name, "sha256": sha,
            "url": artifact["url"], "uploaded": artifact["upload_time_iso_8601"]}


def prepare(root, projects=PROJECTS):
    releases = {project: pypi(project) for project in projects}
    root.mkdir(parents=True, exist_ok=False)
    wheels = root / "wheels"
    wheels.mkdir()
    env = root / "sp"
    subprocess.run([sys.executable, "-m", "venv", env], check=True)
    pip = [env / "bin/python", "-m", "pip", "--isolated", "--disable-pip-version-check"]
    requirements = [f"{project}=={release['info']['version']}" for project, release in releases.items()]
    with (root / "install.log").open("w") as log:
        subprocess.run([*pip, "download", "--index-url", "https://pypi.org/simple", "--only-binary=:all:",
                        "--dest", wheels, *requirements], stdout=log, stderr=subprocess.STDOUT, check=True)
        files = sorted(wheels.glob("*.whl"))
        distributions = {}
        for wheel in files:
            project = wheel.name.split("-", 1)[0]
            distributions[project] = verified_release_wheel(wheel, releases.get(project))
        subprocess.run([*pip, "install", "--no-compile", "--no-index", "--no-deps", *files],
                       stdout=log, stderr=subprocess.STDOUT, check=True)
        subprocess.run([*pip, "check"], stdout=log, stderr=subprocess.STDOUT, check=True)

    for project in releases:
        info = distributions[project]
        dist, = env.glob(f"lib/python*/site-packages/{project}-{info['version']}.dist-info")
        receipt = verify_installation(wheels / info["filename"], dist)
        info["installed_record_sha256"] = receipt["installed_record_sha256"]
    summary = {"as_of": datetime.now(timezone.utc).isoformat(), "distributions": distributions}
    (root / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return root / "summary.json"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="fresh directory for sp/, wheels and the release manifest")
    parser.add_argument("--projects", nargs="+", choices=(*PROJECTS, "dask", "networkx", "xarray"),
                        default=PROJECTS, help="projects to authenticate (default: the original four)")
    args = parser.parse_args()
    try:
        print(prepare(args.output.resolve(), args.projects))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Release environment unavailable: {exc}")
