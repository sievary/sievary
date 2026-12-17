"""Regression checks for distinguishing missing evidence from a negative observation."""

import shlex
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import score


class CalibrationScoreTests(unittest.TestCase):
    def test_unreviewed_cases_stay_out_of_all_decision_denominators(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            for number in (9, 10):
                source, = (score.ROOT / "candidates").glob(f"SV-{number:04d}-*")
                dest = root / source.name
                dest.mkdir()
                (dest / "candidate.yaml").write_bytes((source / "candidate.yaml").read_bytes())
            results = score.calibration_results(root)

        for case in results["cases"].values():
            self.assertIsNone(case["pinned_differs"])
            self.assertIsNone(case["main_differs"])
        self.assertEqual(results["summary"]["historical_bugs"],
                         {"total": 1, "both_revisions_verified": 0, "fixed_on_main": 0})
        self.assertEqual(results["summary"]["known_false"]["G2"], {"decided": 0, "rejected": 0, "undecided": 1})

    def test_pinned_stop_does_not_score_an_unverified_main_lane(self):
        record = {"result": {"pinned": {"bug_present": False}, "main": {"bug_present": False}}}
        self.assertEqual(score.verified_runs(record, "fail"), (False, None))

    def test_deciding_lanes_use_the_same_pinned_venv(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "pinned wheel"
            pinned = root / "sp/bin/python"
            wrong = Path(temporary) / "latest/sp/bin/python"
            for path in (pinned, wrong):
                path.parent.mkdir(parents=True)
                path.symlink_to(sys.executable)
            g1 = {"env": {"runner_env": "sp"}, "command": shlex.join(["sievary", "reproduce", "case",
                  "--review-root", str(root), "--main-review-root", str(wrong.parents[2])])}
            self.assertEqual(score.pinned_interpreter(g1), pinned)
            self.assertEqual(wrong.resolve(), pinned.resolve())
            good = {"env": {"python": str(pinned)}, "verdict": "fail"}
            bad = {"env": {"python": str(wrong)}, "verdict": "fail"}
            self.assertEqual(score.review_decision("G2", "fail", {"a": good, "b": good}, pinned),
                             ("fail", None))
            state, why = score.review_decision("G2", "fail", {"a": good, "b": bad}, pinned)
            self.assertEqual(state, "inconclusive")
            self.assertTrue(why)
            self.assertEqual(score.review_decision("G2", "fail", {"a": good, "b": good}, None)[0],
                             "inconclusive")

    def test_only_a_deciding_adjudicator_needs_the_pin(self):
        pinned = Path.home() / "sc-review/sp/bin/python"
        lane = {"env": {"python": "~/sc-review/sp/bin/python"}, "verdict": "pass"}
        opposite = {**lane, "verdict": "fail"}
        other = {"env": {"python": "/other/sp/bin/python"}, "verdict": "pass"}
        records = {"a": lane, "refuter": opposite, "adjudication": other}
        self.assertEqual(score.review_decision("G3", "pass", records, pinned)[0], "inconclusive")
        records["refuter"] = lane
        self.assertEqual(score.review_decision("G3", "pass", records, pinned), ("pass", None))

    def test_missing_and_superseded_receipts_do_not_become_current(self):
        item = {"gate": "G1", "file": "G1-1.json", "file_sha256": "unused",
                "current_attempt": False, "fresh": True}
        status = {"id": "SV-0010", "evidence": [item, {**item, "current_attempt": True, "fresh": False}]}
        self.assertEqual(score.current_records(SimpleNamespace(path=Path("/missing")), status, None), {})
        self.assertIsNone(score.pinned_interpreter(None))
        self.assertIsNone(score.pinned_interpreter({"command": "sievary reproduce case --review-root=relative",
                                                   "env": {"runner_env": "sp"}}))


if __name__ == "__main__":
    unittest.main()
