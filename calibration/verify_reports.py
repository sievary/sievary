"""Check the review queue on a disposable, editable upstream checkout. Never writes gate evidence."""

from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import yaml


ROOT = Path(__file__).resolve().parents[1]
QUEUE = {"numpy": [1, 22, 34], "scipy": [6, 43, 44, 61, 67, 68], "pandas": [52]}


def check(project, src):
    def apply(patch):
        subprocess.run(["git", "apply", patch], cwd=src, check=True)

    if subprocess.check_output(["git", "status", "--porcelain", "-uno"], cwd=src):
        raise SystemExit("Use a disposable checkout without tracked modifications.")
    paths = {}
    targets = {}
    for number in QUEUE[project]:
        case, = (ROOT / "candidates").glob(f"SV-{number:04}-*")
        patch = yaml.safe_load((case / "candidate.yaml").read_text())["patch"]
        paths[number] = case / patch["fix"]
        targets[number] = patch["neighbor_selector"], patch["test_selector"]
        apply(case / patch["test"])

    with tempfile.TemporaryDirectory() as scratch:
        def run(label, *args):
            xml = Path(scratch) / f"{label}.xml"
            cmd = [sys.executable, "-m", "pytest", "--import-mode=importlib", "-q",
                   "--tb=short", "-o", "addopts=", f"--junitxml={xml}", *args]
            result = subprocess.run(cmd, cwd=src)
            if result.returncode not in (0, 1) or not xml.is_file():
                raise SystemExit(f"Test runner failed during {label}")
            tests = list(ET.parse(xml).iter("testcase"))
            if not tests or any(t.find("error") is not None for t in tests):
                raise SystemExit(f"Missing tests or setup errors during {label}")
            return tests, result.returncode

        failures = set()
        for number, (scope, selector) in targets.items():
            cases, code = run(f"before-{number}", scope, "-k", selector)
            failed = {(t.attrib["classname"], t.attrib["name"]) for t in cases if t.find("failure") is not None}
            if not failed or code != 1:
                raise SystemExit(f"SV-{number:04} did not reproduce against this revision")
            failures.update(failed)
            print(f"SV-{number:04}: {len(failed)} failures before the fix", flush=True)

        for number, path in paths.items():
            if number == 6:
                apply(ROOT / "calibration/integration/randint.patch")
            elif number != 61:
                apply(path)
        scopes = list(dict.fromkeys(scope for scope, selector in targets.values()))
        cases, code = run("after", *scopes)
        passed = {(t.attrib["classname"], t.attrib["name"]) for t in cases
                  if t.find("skipped") is None and t.find("failure") is None}
        if code or failures - passed:
            raise SystemExit(f"Patched suite failed or lost regressions: {sorted(failures - passed)}")
        print(f"{project}: {len(failures)} regressions repaired, {len(passed)} passing cases in affected suites")


if __name__ == "__main__":
    check(sys.argv[1], Path(sys.argv[2]).resolve())
