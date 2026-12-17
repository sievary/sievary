"""First-pass calibration packets must omit the historical outcome and its source."""

from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline/agents"))

import run_gate
from sievary.files import load_candidate


class CalibrationPacketTests(unittest.TestCase):
    def test_first_pass_omits_answer_key_and_provenance(self):
        with TemporaryDirectory() as tmp, patch.object(run_gate, "api_docstring", return_value=("API docs", "")):
            root = Path(tmp)
            for number in range(9, 17):
                path, = (ROOT / "candidates").glob(f"SV-{number:04}-*")
                source = load_candidate(path, ROOT / "schema")
                # A fresh intake has no previous G4 leads.
                candidate_path = root / path.name
                candidate_path.mkdir()
                for name in ("candidate.yaml", source.metadata["reproducer"]["path"]):
                    shutil.copyfile(path / name, candidate_path / name)
                candidate = load_candidate(candidate_path, ROOT / "schema")
                meta = candidate.metadata
                forbidden = ("known_outcome", meta["calibration"]["known_outcome"], meta["calibration"]["source"],
                             meta["provenance"]["origin"], path.name)
                for gate in ("G2", "G3", "G4"):
                    with self.subTest(case=meta["id"], gate=gate):
                        work = candidate_path / gate
                        work.mkdir()
                        packet, _ = run_gate.build_packet(candidate, gate, "a", work)
                        text = "\n".join(p.read_text() for p in work.iterdir())
                        for item in forbidden:
                            self.assertNotIn(item, text)
                        if gate == "G2":
                            for key in ("title", "claim", "provenance"):
                                self.assertNotIn(key, packet)
                        if gate == "G4":
                            self.assertEqual(packet["previous_leads"], [])


if __name__ == "__main__":
    unittest.main()
