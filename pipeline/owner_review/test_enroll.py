"""Confirm a test key cannot sign on behalf of a different enrolled owner."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

from decide import write_record
from enroll import enrollment
from sievary.files import ReviewError
from sievary.ledger import allowed_signers_path


class EnrollmentTests(TestCase):
    def test_rejects_extra_key_and_invalid_public_data(self):
        for value in ("", "ssh-ed25519 malformed", "ssh-ed25519 x\nssh-ed25519 y"):
            with self.assertRaises(ValueError):
                enrollment(value)

    def test_wrong_key_leaves_no_decision(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            schemas = root / "schema"
            evidence = root / "evidence"
            evidence.mkdir()
            for name in ("owner-test", "another-test"):
                subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "omit-me",
                                "-f", str(root / name)], check=True)
            fingerprint, signer = enrollment((root / "owner-test.pub").read_text())
            self.assertTrue(fingerprint.startswith("SHA256:"))
            self.assertNotIn("omit-me", signer)
            allowed = allowed_signers_path(schemas)
            allowed.parent.mkdir()
            allowed.write_text(signer)
            with self.assertRaisesRegex(ReviewError, "enrolled owner key"):
                write_record(root, schemas, {}, root / "another-test")
            self.assertEqual(list(evidence.iterdir()), [])
