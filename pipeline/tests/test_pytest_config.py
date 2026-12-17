"""Use upstream pytest settings from the tested commit even with a dirty checkout."""

import hashlib
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agents"))
from pytest_config import pytest_invocation, pytest_options, stage_config, upstream_config


class PytestConfigTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.git("init", "-q")
        self.target = {"project": "scipy", "repo": "https://github.com/scipy/scipy"}
        self.git("remote", "add", "origin", self.target["repo"] + ".git")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.source, *args])

    def commit(self, filenames):
        for name, data in filenames.items():
            (self.source / name).write_text(data)
        self.git("add", *filenames)
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgSign=false", "commit", "-qm", "settings")
        return self.git("rev-parse", "HEAD").decode().strip()

    def test_read_committed_config_with_upstream_options(self):
        settings = "[pytest]\naddopts = --strict-markers\nfilterwarnings = error\n"
        rev = self.commit({"pytest.ini": settings, "pyproject.toml": "[tool.pytest.ini_options]\n"})
        (self.source / "pytest.ini").write_text("[pytest]\nfilterwarnings = ignore\n")
        config = stage_config(self.target, rev, self.root, sources=(self.source,))
        self.assertEqual(config["sha256"], hashlib.sha256(settings.encode()).hexdigest())
        self.assertEqual((self.root / "pytest-config/pytest.ini").read_text(), settings)
        args = pytest_options(config, "/site")
        self.assertEqual(args[args.index("-c") + 1], "/pytest-config/pytest.ini")
        self.assertNotIn("addopts=", args)

    def test_repository_hooks_are_committed_and_parent_the_collected_package(self):
        hooks = "def pytest_addoption(parser):\n    parser.addoption('--run-network-tests')\n"
        rev = self.commit({"pytest.ini": "[pytest]\n", "conftest.py": hooks})
        (self.source / "conftest.py").write_text("# Uncommitted local hook\n")
        config = stage_config(self.target, rev, self.root, sources=(self.source,))
        self.assertEqual(config["root_conftest_sha256"], hashlib.sha256(hooks.encode()).hexdigest())
        self.assertEqual((self.root / "pytest-config/conftest.py").read_text(), hooks)
        package = self.root / "wheel/scipy"
        args, mounts, cwd = pytest_invocation(config, self.root, "/site", package, "scipy/tests/test_math.py")
        self.assertEqual(cwd, "/pytest-config")
        self.assertIn(("--ro-bind", package, "/pytest-config/scipy"), mounts)
        self.assertIn("--confcutdir=/pytest-config", args)
        self.assertEqual(args[-1], "/pytest-config/scipy/tests/test_math.py")

    def test_ini_section_precedence_and_project_defaults(self):
        rev = self.commit({"pyproject.toml": "[build-system]\n", "setup.cfg": "[tool:pytest]\nfilterwarnings=error\n"})
        self.assertEqual(upstream_config(self.source, rev)[0], "setup.cfg")
        rev = self.commit({"tox.ini": "[pytest]\naddopts=-ra\n"})
        self.assertEqual(upstream_config(self.source, rev)[0], "tox.ini")
        rev = self.commit({"pyproject.toml": '[tool.pytest.ini_options]\nfilterwarnings=["error"]\n'})
        self.assertEqual(upstream_config(self.source, rev)[0], "pyproject.toml")

    def test_fresh_fetch_reads_the_requested_commit(self):
        rev = self.commit({"pytest.ini": "[pytest]\nfilterwarnings = error\n"})
        self.commit({"pytest.ini": "[pytest]\nfilterwarnings = ignore\n"})
        target = {"project": "fixture", "repo": self.source.as_uri()}
        config = stage_config(target, rev, self.root)
        self.assertEqual(config["commit"], rev)
        self.assertIn(b"filterwarnings = error", (self.root / "pytest-config/pytest.ini").read_bytes())
