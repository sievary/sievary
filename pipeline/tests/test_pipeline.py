import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sievary.cli import load_projects
from sievary.files import ReviewError, load_candidate, load_object
from sievary.evidence import append_record
from sievary.gates import intake, parse_protocol, reproduce, run_intake
from sievary.ledger import build_ledger, candidate_status
from sievary.replay import Replay


ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "schema"
MANIFEST = {
    "schema": "sievary.candidate/v0", "id": "SV-0001", "title": "Synthetic histogram control",
    "target": {"project": "numpy", "repo": "https://github.com/numpy/numpy",
               "pinned_commit": "a" * 40, "api": "numpy.histogram"},
    "claim": {"summary": "A synthetic replay case.", "observed": "[1, 2]", "expected": "[1, 2]",
              "derivation": "Count the three values into two bins.",
              "contract": [{"url": "https://numpy.org/doc/stable/reference/generated/numpy.histogram.html",
                            "quote": "The last bin is closed."}], "supported_input": "three finite integers"},
    "reproducer": {"path": "reproduce.py", "runner_env": "sp"},
    "provenance": {"submitted_by": "fixture", "submitted_at": "2026-12-05", "found_with": "fixture"},
    "security": False,
}


class PipelineTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / "SV-0001-control"
        self.path.mkdir()
        self._write_manifest()
        (self.path / "reproduce.py").write_text("# synthetic control\n")
        self.projects = load_projects(ROOT)

    def _write_manifest(self, **values):
        (self.path / "candidate.yaml").write_text(json.dumps(MANIFEST | values))

    def _status(self):
        return candidate_status(load_candidate(self.path, SCHEMAS), SCHEMAS, self.projects)

    def _intake_receipt(self):
        return run_intake(load_candidate(self.path, SCHEMAS), SCHEMAS, self.projects,
                          ["sievary", "gate", str(self.path), "G0"])

    def test_status_discards_stale_receipts_and_keeps_history(self):
        first, _ = self._intake_receipt()
        original = first.read_bytes()
        self.assertEqual(self._status()["gates"]["G0"]["status"], "pass")
        (self.path / "reproduce.py").write_text("# changed after intake\n")
        self.assertEqual(self._status()["gates"]["G0"]["status"], "inconclusive")
        second, _ = self._intake_receipt()
        self.assertEqual(second.name, "G0-2.json")
        self.assertEqual(first.read_bytes(), original)
        evidence = self._status()["evidence"]
        self.assertEqual([(record["fresh"], record["current_attempt"]) for record in evidence],
                         [(False, False), (True, True)])

    def test_corrupt_latest_attempt_does_not_fall_back_to_pass(self):
        self._intake_receipt()
        second, _ = self._intake_receipt()
        second.write_text('{"bad": "record"}')
        self.assertEqual(self._status()["status"], "needs_work")
        self.assertEqual(self._status()["gates"]["G0"]["status"], "inconclusive")

    def test_restricted_candidate_does_not_enter_ledger(self):
        self._write_manifest(security=True)
        self.assertEqual(build_ledger(self.root, SCHEMAS, self.projects), {"candidates": [], "errors": []})

    def test_reproducer_must_be_local_regular_file(self):
        (self.root / "outside.py").write_text("# outside candidate\n")
        self._write_manifest(reproducer={"path": "../outside.py", "runner_env": "sp"})
        checks, _ = intake(load_candidate(self.path, SCHEMAS), self.projects)
        self.assertFalse(checks["reproducer_file"])
        self._write_manifest()
        (self.path / "reproduce.py").unlink()
        (self.path / "reproduce.py").symlink_to(self.root / "outside.py")
        checks, _ = intake(load_candidate(self.path, SCHEMAS), self.projects)
        self.assertFalse(checks["reproducer_file"])

    def test_restated_claim_fails_intake_but_original_passes(self):
        earlier = self.root / "SV-0000-original"
        earlier.mkdir()
        (earlier / "candidate.yaml").write_text(json.dumps(MANIFEST | {"id": "SV-0000"}))
        (earlier / "reproduce.py").write_text("# synthetic control\n")
        checks, _ = intake(load_candidate(self.path, SCHEMAS), self.projects)
        self.assertFalse(checks["no_earlier_duplicate"])
        self.assertTrue(intake(load_candidate(earlier, SCHEMAS), self.projects)[0]["no_earlier_duplicate"])
        self._write_manifest(claim=MANIFEST["claim"] | {"observed": "[1, 1]"})
        self.assertTrue(intake(load_candidate(self.path, SCHEMAS), self.projects)[0]["no_earlier_duplicate"])

    def test_new_opt_out_blocks_preexisting_intake_pass(self):
        self._intake_receipt()
        self.projects["numpy"]["opt_out"] = True
        self.assertEqual(self._status()["gates"]["G0"]["status"], "inconclusive")

    def test_strict_parser_rejects_duplicate_and_cyclic_inputs(self):
        for document in (b"id: one\nid: two\n", b"node: &anchor {child: *anchor}", b"x: .nan\n"):
            with self.subTest(document=document), self.assertRaises(ReviewError):
                load_object(document, "test", is_yaml=True)
        with self.assertRaises(ReviewError):
            load_object(b'{"id": 1, "id": 2}', "test")

    def test_reproducer_protocol_requires_final_unique_result_line(self):
        line = 'SIEVARY_RESULT {"bug_present":false,"observed":"0","expected":"0","detail":"control"}\n'
        empty_hash = hashlib.sha256(b"").hexdigest()

        def replay(text):
            return Replay({}, text, "", 0, False, empty_hash, empty_hash)

        self.assertFalse(parse_protocol(replay(line))["bug_present"])
        for text in (line * 2, line + "after\n", line.replace("false", '"false"')):
            with self.subTest(text=text), self.assertRaises(ReviewError):
                parse_protocol(replay(text))

    def test_passing_g1_requires_both_revisions_and_records_exact_main_check(self):
        self._write_manifest(claim=MANIFEST["claim"] | {"observed": "[2, 1]"})
        candidate = load_candidate(self.path, SCHEMAS)
        records = []

        def recorded_replay(revision, present):
            result = {"bug_present": present, "observed": "[2, 1]" if present else "[1, 2]",
                      "expected": "[1, 2]", "detail": "controlled outcome"}
            stdout = "SIEVARY_RESULT " + json.dumps(result) + "\n"
            environment = {"packages": {"numpy": "fixture"},
                           "runtime": {"git_revision": revision, "in_review_environment": True}}
            return Replay(environment, stdout, "", 0, False,
                          hashlib.sha256(stdout.encode()).hexdigest(), hashlib.sha256(b"").hexdigest())

        pinned = "a" * 40
        main = "b" * 40
        outcomes = (
            (recorded_replay(pinned, True), recorded_replay(pinned, True), "inconclusive"),
            (recorded_replay(pinned, True), recorded_replay(main, True), "pass"),
            (recorded_replay(pinned, True), recorded_replay(main, False), "fail"),
        )
        with patch("sievary.gates.fetch_main", return_value=(main, "2026-12-05T07:00:00Z")):
            for pinned_replay, main_replay, expected in outcomes:
                with self.subTest(expected=expected), patch("sievary.gates.run_reproducer",
                                                           side_effect=(pinned_replay, main_replay)):
                    _, record = reproduce(candidate, SCHEMAS, self.projects, self.root, ["sievary"],
                                          main_review_root=self.root / "main")
                    records.append(record)
                    self.assertEqual(record["verdict"], expected)
                    self.assertEqual(self._status()["gates"]["G1"]["status"], expected)
        self.assertIsNone(records[0]["result"]["main"]["commit"])
        self.assertEqual(records[1]["result"]["main"]["commit"], main)
        self.assertTrue(records[2]["result"]["main"]["already_fixed"])

    def test_dependency_receipt_becomes_stale_when_its_attempt_is_superseded(self):
        candidate = load_candidate(self.path, SCHEMAS)
        self._intake_receipt()
        dependency = "evidence/G0-1.json"
        append_record(candidate, SCHEMAS, gate="G4", lane="a", verdict="pass",
                      summary="Synthetic query result.", agent={"kind": "claude", "id": "reviewer"},
                      inputs={"files": candidate.hashes("candidate.yaml", dependency), "depends_on": [dependency]},
                      result={"queries": [{"where": "fixture"}], "matches": [], "fixed_on_main": False})
        self.assertEqual(self._status()["gates"]["G4"]["status"], "pass")
        self._intake_receipt()
        self.assertEqual(self._status()["gates"]["G4"]["status"], "inconclusive")

    def _review_receipt(self, gate, result, *, lane="a", kind="codex", files=(), dependencies=(), verdict="pass"):
        candidate = load_candidate(self.path, SCHEMAS)
        return append_record(
            candidate, SCHEMAS, gate=gate, lane=lane, verdict=verdict, summary="Synthetic review result.",
            agent={"kind": kind, "id": f"{kind}-reviewer", "model": "fixture"},
            inputs={"files": candidate.hashes("candidate.yaml", *files, *dependencies),
                    "depends_on": list(dependencies), "packet_sha256": "f" * 64},
            result=result,
        )[0]

    def test_g6_requires_both_lanes_and_rejects_inconsistent_script_evidence(self):
        script = {"diff_stats": {}, "test_fails_before": True, "test_passes_after": True,
                  "scope_ok": True,
                  "neighbor_tests": {"command": "pytest nearby.py", "baseline_failures": [], "patched_failures": []}}
        review = {"scope_ok": True, "hunks": [], "unrelated_changes": [], "left_unfixed": ["float16 endpoints"],
                  "minimal_alternative": "", "min_versions_ok": True}
        self._review_receipt("G6", script, lane="script", kind="script")
        self.assertEqual(self._status()["gates"]["G6"]["status"], "inconclusive")
        self._review_receipt("G6", review, lane="review")
        self.assertEqual(self._status()["gates"]["G6"]["status"], "pass")

        for changed in ({"neighbor_tests": script["neighbor_tests"] | {"patched_failures": ["nearby.py::test"]}},):
            with self.subTest(changed=changed):
                self._review_receipt("G6", script | changed, lane="script", kind="script")
                self.assertEqual(self._status()["gates"]["G6"]["status"], "inconclusive")
        self._review_receipt("G6", script, lane="script", kind="script")
        for changed in ({"min_versions_ok": None}, {"min_versions_ok": False}, {"unrelated_changes": ["renamed a helper"]}):
            with self.subTest(changed=changed):
                self._review_receipt("G6", review | changed, lane="review")
                self.assertEqual(self._status()["gates"]["G6"]["status"], "inconclusive")

        self._review_receipt("G6", script, lane="script", kind="script")
        self._review_receipt("G6", review | {"scope_ok": False}, lane="review", verdict="fail")
        self.assertEqual(self._status()["gates"]["G6"]["status"], "fail")

    def test_g9_counts_only_a_current_decision_signed_by_the_owner_key(self):
        import subprocess
        import sys
        sys.path.insert(0, str(ROOT / "pipeline" / "owner_review"))
        from decide import record_for, write_record
        from sievary import ledger

        keys = self.root / "keys"
        keys.mkdir()
        for name in ("owner", "agent"):
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", name, "-f", str(keys / name)], check=True)
        signers = keys / "allowed_signers"
        signers.write_text(f'owner namespaces="sievary-g9" {(keys / "owner.pub").read_text()}')
        self.addCleanup(patch.stopall)
        patch.object(ledger, "allowed_signers_path", lambda schemas: signers).start()

        (self.path / "report.md").write_text("Synthetic maintainer report.\n")
        review = {"scope_ok": True, "hunks": [], "unrelated_changes": [], "left_unfixed": [],
                  "minimal_alternative": "", "min_versions_ok": True}
        self._review_receipt("G6", review, lane="review")
        yes = {key: True for key in ledger.G9_CHECKLIST}

        def packet():
            candidate = load_candidate(self.path, SCHEMAS)
            current = sorted(f"evidence/{item['file']}" for item in self._status()["evidence"]
                             if item["current_attempt"] and item["gate"] != "G9")
            names = ("candidate.yaml", "reproduce.py", "report.md")
            return {"candidate": "SV-0001", "packet_sha256": "e" * 64,
                    "artifacts": {name: {"sha256": digest} for name, digest in candidate.hashes(*names).items()},
                    "evidence": [{"path": path, "file_sha256": candidate.hashes(path)[path]} for path in current]}

        def decide(checklist, decision, key="owner", edit=None):
            record = record_for(packet(), checklist, decision, "")
            if edit:
                edit(record)
            write_record(self.path, SCHEMAS, record, keys / key)
            return self._status()

        g9 = lambda status: status["gates"]["G9"]["status"]
        # Simulate a writer that skipped the pre-write check. The ledger must verify independently.
        with patch("decide._g9_signature_ok", return_value=True):
            self.assertEqual(g9(decide(yes, "approve", key="agent")), "inconclusive")
        self.assertEqual(g9(decide(yes | {"patch_minimal": False}, "approve")), "inconclusive")
        self.assertEqual(g9(decide(yes, "reject")), "fail")
        revise = decide(yes, "revise")
        self.assertEqual((g9(revise), revise["gates"]["G9"]["summary"]), ("inconclusive", "The owner asked for a revision."))
        self.assertFalse(revise["owner_review_required"])
        self.assertEqual(g9(decide(yes, "approve")), "pass")
        # A signed record that does not cover every current record does not count.
        self.assertEqual(g9(decide(yes, "approve", edit=lambda r: r["inputs"].update(depends_on=[]))), "inconclusive")
        self.assertEqual(g9(decide(yes, "approve")), "pass")
        # Later evidence in any lane, even one no gate requires, sends the decision back to the owner.
        self._review_receipt("G3", {"contract_violated": False, "citations": [], "strongest_counterargument": "x",
                                    "counterargument_defeated": False, "why": "x"}, lane="c", verdict="fail")
        self.assertEqual(g9(self._status()), "inconclusive")
        # A hand-written record with no valid signature never counts.
        record = record_for(packet(), yes, "approve", "")
        record |= {"attempt": 99, "signature": "-----BEGIN SSH SIGNATURE-----\nAAAA\n-----END SSH SIGNATURE-----\n"}
        record["record_sha256"] = ledger.record_digest(record)
        (self.path / "evidence" / "G9-99.json").write_text(json.dumps(record))
        self.assertEqual(g9(self._status()), "inconclusive")
        with self.assertRaises(ReviewError):
            append_record(load_candidate(self.path, SCHEMAS), SCHEMAS, gate="G9", verdict="pass", summary="x",
                          agent={"kind": "codex", "id": "x"}, inputs={"files": {}}, result={})

    def test_g7_enforces_lint_and_cold_replay_requires_an_independent_current_writer(self):
        report = self.path / "report.md"
        report.write_text("Synthetic maintainer report.\n")
        lint = {"word_count": 3, "lint": [{"rule": "budget", "ok": True}],
                "report_sha256": hashlib.sha256(report.read_bytes()).hexdigest()}
        replay = {"reproduced": True, "patch_verified": True, "report_self_contained": True}
        for changed in ({"word_count": 251}, {"lint": [{"rule": "budget", "ok": False}]},
                        {"report_sha256": "0" * 64}):
            with self.subTest(changed=changed):
                self._review_receipt("G7", lint | changed, files=("report.md",))
                self.assertEqual(self._status()["gates"]["G7"]["status"], "inconclusive")

        writer = self._review_receipt("G7", lint, files=("report.md",))
        writer_path = writer.relative_to(self.path).as_posix()
        for provider, dependencies in (("codex", (writer_path,)), ("claude", ())):
            with self.subTest(provider=provider, dependencies=dependencies):
                self._review_receipt("G8", replay, kind=provider, dependencies=dependencies)
                self.assertEqual(self._status()["gates"]["G8"]["status"], "inconclusive")
        self._review_receipt("G8", replay, kind="claude", dependencies=(writer_path,))
        self.assertEqual(self._status()["gates"]["G8"]["status"], "pass")
        self._review_receipt("G7", lint, files=("report.md",))
        self.assertEqual(self._status()["gates"]["G8"]["status"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
