"""The Python patch lane must run the revision and installation verified by G1."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agents"))
from python_g6 import NativeUnavailable, verified_package
from sievary.files import ReviewError


class PythonPatchProvenanceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.envdir = Path(temp.name) / "sp"
        (self.envdir / "bin").mkdir(parents=True)
        (self.envdir / "bin/python").touch()
        self.pin = "1" * 40
        self.cand = SimpleNamespace(metadata={"target": {"project": "numpy", "pinned_commit": self.pin},
                                              "reproducer": {"runner_env": "sp"}})
        self.runtime = {"origin": "/opt/env/lib/python3.14/site-packages/numpy/__init__.py",
                        "version": "2.dev0", "git_revision": self.pin, "in_review_environment": True}
        self.g1 = {"result": {"pinned": {"bug_present": True, "commit": self.pin}},
                   "env": {"provenance": {"pinned": {"runtime": self.runtime}}}}

    def probe(self, new_runtime):
        replay = SimpleNamespace(returncode=0, environment={"runtime": new_runtime})
        with patch("python_g6.run_reproducer", return_value=replay) as run:
            result = verified_package(self.cand, self.envdir, "numpy", self.g1)
            return result, run.call_args.kwargs

    def test_recheck_selected_runtime_and_record_import(self):
        self.cand.metadata["target"]["pinned_commit"] = self.pin[:8]
        (path, runtime), args = self.probe(self.runtime)
        self.assertEqual(path.as_posix(), "lib/python3.14/site-packages/numpy")
        self.assertEqual(runtime["commit"], self.pin)
        self.assertEqual(args["review_root"], self.envdir.parent)
        self.assertEqual(args["environment"], "sp")

    def test_different_revision_or_external_import_is_inconclusive(self):
        for change in ({"git_revision": "2" * 40}, {"in_review_environment": False}):
            with self.subTest(change=change), self.assertRaises(ReviewError):
                self.probe(self.runtime | change)
        self.g1["result"]["pinned"]["bug_present"] = False
        with self.assertRaises(NativeUnavailable):
            self.probe(self.runtime)

    def test_wheel_attestations_must_match_again_inside_the_selected_runtime(self):
        sha = "3" * 64
        receipt = {"commit": self.pin, "wheel_sha256": sha, "installed_record_sha256": sha}
        trusted = self.runtime | {"git_revision": None, "wheel_sha256": sha,
                                  "installed_record_sha256": sha, "installed_files_verified": True}
        self.g1["env"]["provenance"]["pinned"] = {"runtime": trusted, "build_receipt": receipt}
        (_, runtime), args = self.probe(trusted)
        self.assertTrue(args["verify_build"])
        self.assertEqual(runtime["wheel_sha256"], sha)
        with self.assertRaises(ReviewError):
            self.probe(trusted | {"installed_record_sha256": "4" * 64})
