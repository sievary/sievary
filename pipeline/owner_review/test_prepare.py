"""Packet checks with a generated, non-security correctness candidate."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from prepare import REPO, prepare
from sievary.files import ReviewError, json_bytes


def write_candidate(directory):
    manifest = {
        "schema": "sievary.candidate/v0", "id": "SV-9999",
        "title": "Weighted mean includes zero-weight readings",
        "security": False,
        "target": {"project": "numpy", "repo": "https://github.com/numpy/numpy", "api": "numpy.average",
                   "pinned_commit": "f" * 40},
        "claim": {"summary": "A generated example.", "observed": "2", "expected": "4",
                  "derivation": "Zero weights contribute nothing.", "supported_input": "Two numeric values.",
                  "call": "import numpy as np\nactual = np.average([0, 4], weights=[0, 1])",
                  "contract": [{"url": "https://numpy.org/doc/stable/reference/generated/numpy.average.html",
                                "quote": "Average with weights."}]},
        "reproducer": {"path": "reproduce.py", "runner_env": "sp"},
        "patch": {"fix": "patch/fix.patch", "test": "patch/test.patch"},
        "provenance": {"submitted_by": "fixture", "submitted_at": "2026-12-05", "found_with": "fixture"},
    }
    (directory / "patch").mkdir(parents=True)
    (directory / "candidate.yaml").write_text(json.dumps(manifest))
    (directory / "reproduce.py").write_text("# Fixture input\n")
    (directory / "patch/fix.patch").write_text("generated implementation patch\n")
    (directory / "patch/test.patch").write_text("generated regression patch\n")
    (directory / "report.md").write_text("Generated report\n")


class PacketTest(unittest.TestCase):
    def test_incomplete_ledger_cannot_emit_a_packet(self):
        with TemporaryDirectory() as dirname:
            candidate = Path(dirname) / "SV-9999-fixture"
            write_candidate(candidate)
            with self.assertRaisesRegex(ReviewError, "incomplete technical review: G0 pending"):
                prepare(REPO, candidate)

    def test_packet_binds_owner_inputs(self):
        with TemporaryDirectory() as dirname:
            candidate = Path(dirname) / "SV-9999-fixture"
            write_candidate(candidate)
            manifest = (candidate / "candidate.yaml").read_bytes()
            evidence_dir = candidate / "evidence"
            evidence_dir.mkdir()
            record = {
                "schema": "sievary.evidence/v0", "candidate": "SV-9999", "gate": "G0", "attempt": 1,
                "verdict": "pass", "summary": "Synthetic intake passed", "run_at": "2026-12-05T07:00:00Z",
                "agent": {"kind": "script", "id": "fixture"},
                "inputs": {"files": {"candidate.yaml": hashlib.sha256(manifest).hexdigest()}},
                "result": {"checks": {"schema": True}},
            }
            evidence = evidence_dir / "G0-1.json"
            evidence.write_bytes(json_bytes(record))
            digest = hashlib.sha256(evidence.read_bytes()).hexdigest()
            status = {
                "calibration": False, "owner_review_required": True,
                "gates": {f"G{i}": {"status": "pass"} for i in range(9)},
                "evidence": [{"file": evidence.name, "gate": "G0", "current_attempt": True, "fresh": True,
                              "file_sha256": digest, "record_sha256": digest, "lane": None, "verdict": "pass",
                              "summary": record["summary"], "run_at": record["run_at"]}],
            }
            with patch("prepare.candidate_status", return_value=status):
                packet = prepare(REPO, candidate)
                self.assertEqual(packet["state"], "awaiting_owner_review")
                self.assertEqual(packet["artifacts"]["report.md"]["content"], "Generated report\n")
                self.assertEqual(packet["evidence"][0]["file_sha256"], digest)
                packet_digest = packet.pop("packet_sha256")
                self.assertEqual(packet_digest, hashlib.sha256(json_bytes(packet)).hexdigest())
                evidence.write_bytes(evidence.read_bytes() + b"\n")
                with self.assertRaisesRegex(ReviewError, "Evidence changed while preparing"):
                    prepare(REPO, candidate)


if __name__ == "__main__":
    unittest.main()
