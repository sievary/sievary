"""Check the fail-closed decisions of the native G6 build and test lane."""

from pathlib import Path
import signal
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agents"))
from native_g6 import NativeUnavailable, collect_pytest, judge, numstat, pytest_result  # noqa: E402


class NativeTests(unittest.TestCase):
    def report(self, cases, code=None):
        from xml.etree.ElementTree import Element, ElementTree, SubElement
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "junit.xml"
            suite = Element("testsuite")
            for name, tag in cases:
                case = SubElement(suite, "testcase", classname="upstream.Tests", name=name)
                if tag:
                    SubElement(case, tag)
            ElementTree(suite).write(path)
            if code is None:
                code = int(any(tag == "failure" for _, tag in cases))
            return pytest_result(path, code, ["pytest", "sample"])

    def run_fixture(self, *, before=None, after=None, base=None, full=None, scope_ok=True):
        return judge({
            "before": self.report([("numerical", "failure")] if before is None else before),
            "after": self.report([("numerical", None)] if after is None else after),
            "neighbors-base": self.report([("existing", None)] if base is None else base),
            "neighbors-full": self.report([("existing", None), ("numerical", None)] if full is None else full),
        }, scope_ok)

    def test_deleted_compiled_files_select_the_native_lane(self):
        from g6 import compiled_paths
        with TemporaryDirectory() as tmp:
            patch = Path(tmp) / "fix.patch"
            patch.write_text("diff --git a/calc.c b/calc.c\ndeleted file mode 100644\n"
                             "--- a/calc.c\n+++ /dev/null\n@@ -1 +0,0 @@\n-int old;\n")
            self.assertEqual(compiled_paths(patch, []), ["calc.c"])
            self.assertEqual(numstat(patch, 1), {"files": ["calc.c"], "added": 0, "removed": 1})
            patch.write_text("diff --git a/old kernel.hpp b/new name.txt\nsimilarity index 100%\n"
                             "rename from old kernel.hpp\nrename to new name.txt\n")
            self.assertEqual(compiled_paths(patch, []), ["old kernel.hpp"])

    def test_same_regression_case_discriminates(self):
        verdict, _, data = self.run_fixture()
        self.assertEqual(verdict, "pass")
        self.assertTrue(data["test_fails_before"])
        self.assertTrue(data["test_passes_after"])
        self.assertEqual(data["neighbor_tests"]["baseline_counts"], {"passed": 1})

    def test_different_or_skipped_regression_id_rejects(self):
        for after in ([("unrelated", None)], [("numerical", "skipped")], [("numerical", "failure")]):
            with self.subTest(after=after):
                self.assertEqual(self.run_fixture(after=after)[0], "fail")
        self.assertEqual(self.run_fixture(before=[("numerical", None)])[0], "fail")

    def test_neighbor_compares_cases_and_status(self):
        for full in ([("existing", "skipped")], [("replacement", None)], [("existing", None), ("new", "failure")]):
            with self.subTest(full=full):
                self.assertEqual(self.run_fixture(full=full)[0], "fail")
        self.assertEqual(self.run_fixture(base=[("existing", "skipped")])[0], "inconclusive")
        self.assertEqual(self.run_fixture(scope_ok=False)[0], "fail")

    def test_collection_and_duplicate_ids_are_inconclusive(self):
        for cases, code in (([], 5), ([("x", "error")], 1), ([("x", None), ("x", None)], 0),
                            ([("x", None)], 1), ([("x", "failure")], 0)):
            with self.subTest(cases=cases, code=code), self.assertRaises(NativeUnavailable):
                self.report(cases, code)

    def test_signaled_process_does_not_establish_a_test_outcome(self):
        with TemporaryDirectory() as tmp, self.assertRaisesRegex(NativeUnavailable, "signal SIGTERM.*attribute"):
            path = Path(tmp)
            collect_pytest(path / "missing.xml", path / "before.xml", -signal.SIGTERM, ["pytest"])
        with self.assertRaisesRegex(NativeUnavailable, "signal SIGTERM"):
            self.report([("numerical", "failure")], -signal.SIGTERM)


if __name__ == "__main__":
    unittest.main()
