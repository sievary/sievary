"""Exercise static output with synthetic scientific correctness cases."""

from contextlib import redirect_stderr
import hashlib
from html.parser import HTMLParser
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import urlsplit

from build import ROOT, build, update_output
from sievary.evidence import record_digest


class LocalLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name == "id":
                self.ids.add(value)
            if name in {"href", "src"} and value:
                parsed = urlsplit(value)
                if not parsed.scheme and not parsed.netloc:
                    self.urls.append(parsed)


def fixture_case(root, number, title, *, security=False, calibration=False):
    id_ = f"SV-{number:04d}"
    basename = f"{id_}-fixture"
    folder = root / basename
    folder.mkdir(parents=True)
    metadata = {
        "id": id_, "title": title, "security": security,
        "target": {"project": "fixture", "api": "averages.weighted_mean",
                   "pinned_commit": "1" * 40, "repo": "https://example.com/fixtures"},
        "claim": {"summary": "Zero-weight records alter the result.", "observed": "2", "expected": "4",
                  "derivation": "The first observation has weight zero.",
                  "contract": [{"quote": "Zero weights are ignored.", "url": "javascript:alert(1)"}]},
    }
    if calibration:
        metadata["calibration"] = {"known_outcome": "real_bug", "source": "https://example.com/fixtures/1"}
    manifest = json.dumps(metadata).encode()
    (folder / "candidate.yaml").write_bytes(manifest)
    (folder / "report.md").write_text("A proposed fix for the synthetic weighted-mean fixture.")
    evidence = folder / "evidence"
    evidence.mkdir()
    record = {
        "schema": "sievary.evidence/v0", "candidate": id_, "gate": "G1", "attempt": 1,
        "verdict": "inconclusive", "run_at": "2026-12-05T06:00:00Z", "inputs": {"files": {}},
        "summary": "Current main has no verified build.", "agent": {"kind": "script", "id": "mock"},
        "result": {"pinned": {}, "main": {}, "local": {"stdout": "SYNTHETIC RAW LOG", "stdout_sha256": "f" * 64}},
    }
    content = json.dumps(record).encode()
    (evidence / "G1-1.json").write_bytes(content)
    return {
        "id": id_, "directory": basename, "title": title, "status": "needs_work",
        "metadata_sha256": hashlib.sha256(manifest).hexdigest(),
        "gates": {"G1": {"status": "inconclusive", "summary": record["summary"]}},
        "evidence": [{"file": "G1-1.json", "fresh": True, "current_attempt": True,
                      "file_sha256": hashlib.sha256(content).hexdigest(), "record_sha256": record_digest(record)}],
    }


class PreviewTest(unittest.TestCase):
    def test_details_links_output_escaping_and_private_filter(self):
        with TemporaryDirectory() as path:
            folder = Path(path)
            candidates, output = folder / "candidates", folder / "output"
            ordinary = fixture_case(candidates, 1, 'Mean ignores weight zero <script>alert(1)</script>')
            control = fixture_case(candidates, 2, "Positive calibration", calibration=True)
            private = fixture_case(candidates, 3, "SENSITIVE TITLE", security=True)
            ledger = {"candidates": [ordinary, control, private], "errors": []}
            self.assertEqual(build(ROOT, candidates, output, ledger), 2)
            index = (output / "index.html").read_text()
            detail = (output / "candidates" / "sv-0001.html").read_text()
            self.assertIn('href="candidates/sv-0002.html"', index)
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", detail)
            self.assertIn("Needs work", detail)
            self.assertIn("stdout_sha256", detail)
            self.assertNotIn("SYNTHETIC RAW LOG", detail)
            self.assertNotIn("javascript:alert(1)", detail)
            self.assertNotIn("SENSITIVE TITLE", index)
            self.assertFalse((output / "candidates" / "sv-0003.html").exists())
            self.assertIn("1 inconclusive", (output / "process.html").read_text())
            pages = {}
            for page in output.rglob("*.html"):
                parser = LocalLinks()
                parser.feed(page.read_text())
                pages[page] = parser
            for page, parser in pages.items():
                for link in parser.urls:
                    target = (page.parent / link.path).resolve() if link.path else page
                    self.assertTrue(target.is_file(), f"{page.name}: {link.geturl()}")
                    if link.fragment:
                        self.assertIn(link.fragment, pages[target].ids, f"{page.name}: {link.geturl()}")

    def test_second_build_removes_candidate_page_without_deleting_other_files(self):
        with TemporaryDirectory() as path:
            folder = Path(path)
            candidates, output = folder / "candidates", folder / "output"
            entry = fixture_case(candidates, 1, "Mean ignores weight zero")
            for build_number, entries in enumerate(([entry], [])):
                staging = folder / f"build-{build_number}"
                build(ROOT, candidates, staging, {"candidates": entries})
                update_output(staging, output)
                if build_number == 0:
                    (output / "notes.txt").write_text("Keep this file")
            self.assertTrue((output / "notes.txt").is_file())
            self.assertFalse((output / "candidates" / "sv-0001.html").exists())
            self.assertIn("No candidates in this build", (output / "index.html").read_text())

    def test_invalid_path_does_not_generate_a_candidate(self):
        with TemporaryDirectory() as path, redirect_stderr(StringIO()) as errors:
            folder = Path(path)
            ledger = {"candidates": [{"id": "SV-0001", "directory": "../../other"}]}
            self.assertEqual(build(ROOT, folder, folder / "output", ledger), 0)
            self.assertIn("Invalid candidate name", errors.getvalue())

    def test_snapshot_does_not_render_a_replaced_receipt(self):
        with TemporaryDirectory() as path, redirect_stderr(StringIO()) as errors:
            folder = Path(path)
            candidates = folder / "candidates"
            entry = fixture_case(candidates, 1, "Mean ignores weight zero")
            evidence = candidates / entry["directory"] / "evidence" / "G1-1.json"
            evidence.write_bytes(evidence.read_bytes() + b"\n")
            ledger = {"candidates": [entry], "errors": []}
            self.assertEqual(build(ROOT, candidates, folder / "output", ledger), 0)
            self.assertIn("Evidence changed during build", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
