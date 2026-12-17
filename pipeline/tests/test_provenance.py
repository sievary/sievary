"""Release observations must identify the exact installation that produced them."""

import unittest

from sievary.files import ReviewError
from sievary.provenance import verify_release_runtime


class ReleaseProvenanceTests(unittest.TestCase):
    def test_same_version_requires_the_verified_wheel_record_and_files(self):
        release = {"version": "3.7", "sha256": "a" * 64, "installed_record_sha256": "b" * 64}
        runtime = {"version": "3.7", "wheel_sha256": "a" * 64, "installed_record_sha256": "b" * 64,
                   "in_review_environment": True, "installed_files_verified": True}
        verify_release_runtime("networkx", runtime, release)
        for key, changed in (("wheel_sha256", "c" * 64), ("installed_record_sha256", "d" * 64),
                             ("installed_files_verified", False), ("in_review_environment", False)):
            with self.subTest(key=key), self.assertRaises(ReviewError):
                verify_release_runtime("networkx", {**runtime, key: changed}, release)
        with self.assertRaisesRegex(ReviewError, "Missing verified release"):
            verify_release_runtime("networkx", runtime, {"version": "3.7", "sha256": "a" * 64})
