"""A report must distinguish checking a diff from executing a patch on a revision."""

import hashlib
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from sievary.files import Candidate, json_bytes

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agents"))
from patch_base import patch_base


class PatchBaseTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.checkout = root / "upstream"
        self.checkout.mkdir()
        self.git("init", "-q")
        self.remote = "https://github.com/scipy/scipy"
        self.git("remote", "add", "origin", self.remote + ".git")
        data = self.checkout / "values.txt"
        data.write_text("initial\n")
        self.git("add", "values.txt")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgSign=false", "commit", "-qm", "initial")
        self.pin = self.git("rev-parse", "HEAD").decode().strip()
        submission = root / "submission"
        submission.mkdir()
        self.cand = Candidate(submission, {
            "id": "SV-0001", "target": {"project": "scipy", "repo": self.remote, "pinned_commit": self.pin[:10]},
            "patch": {"test": "test.patch", "fix": "fix.patch"}}, b"manifest")
        data.write_text("intermediate\n")
        (submission / "test.patch").write_bytes(self.git("diff"))
        self.git("add", "values.txt")
        data.write_text("final\n")
        (submission / "fix.patch").write_bytes(self.git("diff"))
        self.record = {"candidate": "SV-0001", "gate": "G6", "lane": "script", "verdict": "pass",
                       "inputs": {"files": self.cand.hashes("candidate.yaml", "test.patch", "fix.patch"),
                                  "upstream_commit": self.pin},
                       "result": {"runtime": {"package": "scipy", "commit": self.pin}}}

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.checkout, *args])

    def check(self):
        return patch_base(self.cand, self.record, self.pin, self.checkout)

    def test_joint_application_uses_pristine_tree_and_preserves_source(self):
        index = self.checkout / ".git/index"
        before = index.read_bytes(), self.git("count-objects")
        result = self.check()
        self.assertTrue(result["applies_to_checked_main"])
        self.assertEqual(result["patch_tested_commit"], self.pin)
        self.assertEqual((index.read_bytes(), self.git("count-objects")), before)
        self.assertEqual((self.checkout / "values.txt").read_text(), "final\n")

    def test_conflict_invalidates_only_what_was_checked(self):
        fix = self.cand.path / "fix.patch"
        fix.write_bytes(fix.read_bytes().replace(b"-intermediate", b"-absent"))
        result = self.check()
        self.assertIs(result["applies_to_checked_main"], False)
        self.assertEqual(result["failed_fragment"], "fix.patch")
        self.assertIsNone(result["patch_tested_commit"])

    def test_missing_tree_or_wrong_upstream_abstains(self):
        self.assertIsNone(patch_base(self.cand, self.record, "f" * 40, self.checkout)["applies_to_checked_main"])
        self.git("remote", "set-url", "origin", "https://github.com/numpy/numpy.git")
        self.assertIsNone(self.check()["applies_to_checked_main"])

    def test_legacy_claim_needs_runtime_or_bound_native_build(self):
        self.record["result"] = {"runtime": {"package": "scipy"}}
        self.assertIsNone(self.check()["patch_tested_commit"])
        build = {"project": "scipy", "pin": self.pin}
        self.record["result"].update(build_receipt=build, build_receipt_sha256=hashlib.sha256(json_bytes(build)).hexdigest())
        self.assertEqual(self.check()["patch_tested_commit"], self.pin)
        self.record["result"]["build_receipt_sha256"] = "0" * 64
        self.assertIsNone(self.check()["patch_tested_commit"])
