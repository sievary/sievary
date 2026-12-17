"""Check that file, context and repeated-hunk identity qualify an overlap."""

from collections import Counter
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_submissions import Submission, changed_hunks, origin_key, overlap


class SubmissionTests(unittest.TestCase):
    def test_diff_prefixes_inside_hunks_and_deletions(self):
        h = changed_hunks(b"--- a/lib.py\n+++ b/lib.py\n@@ -1 +1 @@ f\n--- old\n+++ new\n"
                          b"--- a/gone.py\n+++ /dev/null\n@@ -3 +2,0 @@ g\n-old\n")
        self.assertEqual(sorted((k[0], k[1], k[3]) for k in h), [(b"gone.py", b"g", 1), (b"lib.py", b"f", 2)])
        with self.assertRaises(ValueError):
            changed_hunks(b"--- a/f\n+++ b/f\n@@ -1,2 +1,2 @@\n only one line\n")

    def test_overlap_does_not_conflate_separate_origins_or_projects(self):
        a = Submission("A", "numpy", "src-a", "id-a", Counter({(b"api.py", b"fn", b"digest", 3): 2}))
        b = Submission("B", "numpy", "src-b", "id-b", Counter({(b"api.py", b"fn", b"digest", 3): 1}))
        m = overlap(a, b)
        self.assertEqual(m["shared_changed_lines"], 3)
        self.assertFalse(m["same_origin"])
        self.assertFalse(m["same_git_patch_id"])
        b.project = "scipy"
        self.assertIsNone(overlap(a, b))

    def test_registry_revision_is_not_an_identity(self):
        a = "SCIPY-001 at https://github.com/example/scientific-correctness/tree/deabcd1/findings/scipy/a"
        self.assertEqual(origin_key(a), origin_key(a.replace("deabcd1", "a123456")))
        self.assertNotEqual(origin_key(a), origin_key(a.replace("/scipy/a", "/scipy/b")))


if __name__ == "__main__":
    unittest.main()
