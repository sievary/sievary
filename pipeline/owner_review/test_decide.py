"""Exercise the owner's terminal workflow using a generated candidate only."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from decide import main, record_for, write_record
from prepare import REPO, candidate_path, prepare
from sievary.cli import load_projects
from sievary.evidence import record_digest
from sievary.files import ReviewError, load_candidate
from sievary.gates import run_intake
from sievary.ledger import candidate_status
from sievary.owner import CHECKLIST
from test_prepare import write_candidate


class OwnerReviewTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        for name in ("targets", "schema"):
            (self.root / name).symlink_to(REPO / name, target_is_directory=True)
        self.path = self.root / "candidates/SV-9999-fixture"
        write_candidate(self.path)
        self.schemas = self.root / "schema"
        self.projects = load_projects(self.root)
        self.candidate = load_candidate(self.path, self.schemas)
        # Use real receipts and the real ledger with just intake as the technical gate.
        self.enterContext(patch("sievary.ledger.GATES", ("G0", "G9")))
        self.intake()
        self.output = self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(redirect_stderr(StringIO()))

    def intake(self):
        run_intake(self.candidate, self.schemas, self.projects, ["sievary", "gate", "G0"])

    def status(self):
        return candidate_status(self.candidate, self.schemas, self.projects)

    def decide(self, *answers, terminal=True):
        with patch("sys.stdin.isatty", return_value=terminal), patch("sys.stdout.isatty", return_value=True), \
                patch("builtins.input", side_effect=answers):
            main(["SV-9999", "--repo-root", str(self.root)])

    def test_approval_covers_reviewed_files_policy_and_current_receipts(self):
        self.decide("y", "y", "y", "y", "y", "approve")
        self.assertEqual(self.status()["status"], "sieved")
        original = (self.path / "evidence/G9-1.json").read_bytes()
        self.assertNotIn("signature", json.loads(original))
        with self.assertRaisesRegex(ReviewError, "already has an owner decision"):
            prepare(self.root, self.path)
        self.projects["numpy"]["policy_url"] = "https://example.org/updated"
        self.assertTrue(self.status()["owner_review_required"])
        self.projects = load_projects(self.root)
        for name in ("report.md", "patch/fix.patch", "patch/test.patch"):
            with self.subTest(name=name):
                path = self.path / name
                previous = path.read_bytes()
                path.write_bytes(previous + b"changed")
                self.assertTrue(self.status()["owner_review_required"])
                path.write_bytes(previous)
        self.intake()
        self.assertTrue(self.status()["owner_review_required"])
        self.decide("n", "y", "y", "y", "y", "revise", "Clarify the report.")
        self.assertEqual(self.status()["status"], "needs_work")
        self.assertFalse(self.status()["owner_review_required"])
        self.assertEqual((self.path / "evidence/G9-1.json").read_bytes(), original)
        self.assertTrue((self.path / "evidence/G9-2.json").exists())

    def test_no_approval_if_any_answer_is_no(self):
        self.decide("y", "y", "n", "y", "y", "approve", "reject", "Patch changes unrelated code.")
        self.assertEqual(self.status()["status"], "rejected")

    def test_cancellation_incomplete_reason_and_redirected_input_do_not_write(self):
        self.decide("y", "y", "y", "y", "y", "cancel")
        with self.assertRaises(SystemExit):
            self.decide("y", "y", "y", "y", "n", "revise", " ")
        with self.assertRaises(SystemExit):
            self.decide(terminal=False)
        self.assertEqual(list((self.path / "evidence").glob("G9-*")), [])

    def test_changed_packet_before_save_does_not_write(self):
        packet = prepare(self.root, self.path)
        record = record_for(packet, dict.fromkeys(CHECKLIST, True), "approve", "")
        (self.path / "report.md").write_text("Updated after review")
        with self.assertRaisesRegex(ReviewError, "changed during review"):
            write_record(self.root, self.path, record)
        self.assertFalse((self.path / "evidence/G9-1.json").exists())

    def test_ledger_independently_rejects_incomplete_or_inconsistent_decisions(self):
        packet = prepare(self.root, self.path)
        path = self.path / "evidence/G9-1.json"
        for field, value in (
            ("agent.id", "another-human"), ("agent.kind", "script"),
            ("inputs.packet_sha256", "0" * 64), ("inputs.depends_on", []),
            ("result.checklist", {}), ("result.checklist.patch_minimal", 1),
            ("result.checklist.understood_it", False), ("result.decision", "revise"),
            ("verdict", "fail"), ("record_sha256", None), ("record_sha256", "0" * 64),
        ):
            with self.subTest(field=field):
                record = record_for(packet, dict.fromkeys(CHECKLIST, True), "approve", "")
                record["attempt"] = 1
                target = record
                *parents, key = field.split(".")
                for parent in parents:
                    target = target[parent]
                if value is not None:
                    target[key] = value
                if field != "record_sha256":
                    record["record_sha256"] = record_digest(record)
                path.write_text(json.dumps(record))
                self.assertEqual(self.status()["gates"]["G9"]["status"], "inconclusive")

    def test_short_id_must_resolve_unambiguously(self):
        self.assertEqual(candidate_path(self.root, self.path), self.path)
        with self.assertRaisesRegex(ReviewError, "found 0"):
            candidate_path(self.root, Path("SV-9998"))
        (self.path.parent / "SV-9999-duplicate").mkdir()
        with self.assertRaisesRegex(ReviewError, "found 2"):
            candidate_path(self.root, Path("SV-9999"))


if __name__ == "__main__":
    unittest.main()
