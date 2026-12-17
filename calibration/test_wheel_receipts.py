import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from wheel_receipts import digest, verify_installation


class InstalledWheelTests(unittest.TestCase):
    def test_same_version_with_changed_package_bytes_is_rejected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            wheel = root / "example-1.whl"
            with ZipFile(wheel, "w") as archive:
                archive.writestr("example/__init__.py", b"original")
                archive.writestr("example-1.dist-info/RECORD", b"")
            site = root / "site"
            with ZipFile(wheel) as archive:
                archive.extractall(site)
            dist = site / "example-1.dist-info"
            (dist / "direct_url.json").write_text(json.dumps({"archive_info": {"hashes": {"sha256": digest(wheel)}}}))
            self.assertEqual(verify_installation(wheel, dist)["wheel_sha256"], digest(wheel))
            (site / "example/__init__.py").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Installed file differs"):
                verify_installation(wheel, dist)
