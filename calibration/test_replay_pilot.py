"""A refreshed review environment must be paired with its own build receipt."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from replay_pilot import runtime_args


class SnapshotSelectionTests(unittest.TestCase):
    def test_later_statsmodels_case_uses_its_own_prepared_pin(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            pin = "a" * 40
            options = runtime_args(54, "statsmodels", root, root / "nightlies", pinned_commit=pin)
            original = dict(zip(options[::2], options[1::2]))
            self.assertEqual(original["--pinned-build-receipt"], root / "receipts/statsmodels-pinned.json")
            snapshot = root / "snapshots" / f"statsmodels-{pin}"
            snapshot.mkdir(parents=True)
            (snapshot / "receipt.json").touch()
            options = runtime_args(54, "statsmodels", root, root / "nightlies", pinned_commit=pin)
            captured = dict(zip(options[::2], options[1::2]))
            self.assertEqual(captured["--review-root"], snapshot)
            self.assertEqual(captured["--pinned-build-receipt"], snapshot / "receipt.json")

    def test_statsmodels_uses_receipt_from_immutable_snapshot(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            original = runtime_args(14, "statsmodels", root, root / "nightlies")
            self.assertEqual(original[-1], root / "receipts/statsmodels-main-clean.json")
            snapshot = root / "snapshots/statsmodels-revision"
            snapshot.mkdir(parents=True)
            (root / "current").mkdir()
            (root / "current/statsmodels").symlink_to(snapshot)
            options = runtime_args(14, "statsmodels", root, root / "nightlies")
            paired = dict(zip(options[::2], options[1::2]))
            self.assertEqual(paired["--main-review-root"], snapshot)
            self.assertEqual(paired["--main-build-receipt"], snapshot / "receipt.json")
            self.assertEqual(paired["--pinned-build-receipt"], original[-3])

    def test_python_wheels_use_both_snapshots_and_never_an_unverified_default(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for project in ("xarray", "networkx", "dask"):
                pin, main = "a" * 40, "b" * 40
                roots = [root / "snapshots" / f"{project}-{commit}" for commit in (pin, main)]
                for path in roots:
                    path.mkdir(parents=True)
                (root / "current").mkdir(exist_ok=True)
                (root / "current" / project).symlink_to(roots[1])
                with self.assertRaises(FileNotFoundError):
                    runtime_args(62, project, root, root / "nightlies", pinned_commit=pin)
                for path in roots:
                    (path / "receipt.json").touch()
                options = runtime_args(62, project, root, root / "nightlies", pinned_commit=pin)
                self.assertEqual(options[1::2], [*roots, *(path / "receipt.json" for path in roots)])

    def test_dangling_selected_snapshot_is_reported(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "current").mkdir()
            (root / "current/scipy").symlink_to(root / "missing")
            with self.assertRaises(FileNotFoundError):
                runtime_args(23, "scipy", root, root / "nightlies")


if __name__ == "__main__":
    unittest.main()
