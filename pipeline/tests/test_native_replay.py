"""Cold replay gets exactly the two verified wheels and any declared NumPy dependency."""

import hashlib
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from sievary.files import json_bytes

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agents"))
from native_g6 import NativeUnavailable, digest
from native_replay import retain_pair, stage_native_wheels


class NativeReplayTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.packet = self.root / "packet"
        self.packet.mkdir()
        phases = {}
        for phase in ("base", "tests", "full"):
            path = self.root / phase / "scipy-1.whl"
            path.parent.mkdir()
            path.write_bytes(phase.encode())
            phases[phase] = {"wheel": path.name, "wheel_sha256": digest(path)}
        dep = self.root / "wheelhouse/numpy-1.whl"
        dep.parent.mkdir()
        dep.write_bytes(b"dependency")
        self.build = {"project": "scipy", "pin": "1" * 40, "phases": phases,
                      "wheelhouse": {dep.name: digest(dep)}}
        self.record = {"gate": "G6", "lane": "script", "verdict": "pass",
                       "inputs": {"upstream_commit": self.build["pin"]},
                       "result": {"build_receipt": self.build,
                                  "build_receipt_sha256": hashlib.sha256(json_bytes(self.build)).hexdigest()}}
        retain_pair(self.build, self.root, self.root)

    def test_exact_pair_and_one_dependency_without_other_lanes(self):
        paths = stage_native_wheels(self.record, self.packet, self.root)
        self.assertEqual((self.packet / paths["pristine"]).read_bytes(), b"base")
        self.assertEqual((self.packet / paths["patched"]).read_bytes(), b"full")
        self.assertEqual((self.packet / paths["dependencies"][0]).read_bytes(), b"dependency")
        self.assertEqual(len(list(self.packet.rglob("*.whl"))), 3)
        self.assertFalse((self.packet / "wheels/tests").exists())

    def test_corrupt_cached_wheel_cannot_create_partial_packet(self):
        sha = self.build["phases"]["full"]["wheel_sha256"]
        (self.root / "artifacts" / sha / "scipy-1.whl").write_bytes(b"changed")
        with self.assertRaisesRegex(NativeUnavailable, "SHA-256"):
            stage_native_wheels(self.record, self.packet, self.root)
        self.assertEqual(list(self.packet.iterdir()), [])

    def test_wrong_receipt_or_revision_is_rejected_before_staging(self):
        self.record["inputs"]["upstream_commit"] = "2" * 40
        with self.assertRaises(NativeUnavailable):
            stage_native_wheels(self.record, self.packet, self.root)
        self.record["inputs"]["upstream_commit"] = self.build["pin"]
        self.build["pin"] = "2" * 40
        self.record["inputs"]["upstream_commit"] = self.build["pin"]
        with self.assertRaises(NativeUnavailable):
            stage_native_wheels(self.record, self.packet, self.root)
        self.assertIsNone(stage_native_wheels({"result": {}}, self.packet, self.root))


if __name__ == "__main__":
    unittest.main()
