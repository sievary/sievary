"""Generate the Astro preview's ledger and calibration snapshot."""

import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / "site/web/src/data/ledger.json"
sys.path[:0] = [str(ROOT), str(ROOT / "pipeline")]

from calibration.score import calibration_results  # noqa: E402
from sievary.cli import load_projects  # noqa: E402
from sievary.files import ReviewError  # noqa: E402
from sievary.ledger import build_ledger  # noqa: E402


def main():
    collection = ROOT / "candidates"
    ledger = build_ledger(collection, ROOT / "schema", load_projects(ROOT))
    controls = {case["id"]: case for case in ledger["candidates"] if case["calibration"]}
    results = calibration_results(collection) if controls else None
    if results:
        cases = results["cases"]
        if cases.keys() != controls.keys() or any(
            case["status"] != controls[key]["status"]
            or any(state != controls[key]["gates"][gate]["status"] for gate, state in case["gates"].items())
            for key, case in cases.items()
        ):
            raise ReviewError("Calibration cases changed while building the preview. Retry the build.")
    ledger["calibration"] = results

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=OUTPUT.parent, delete_on_close=False) as file:
        json.dump(ledger, file, indent=2, ensure_ascii=True, allow_nan=False, sort_keys=True)
        file.write("\n")
        file.close()
        Path(file.name).replace(OUTPUT)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ReviewError) as error:
        sys.exit(f"Preview data: {error}")
