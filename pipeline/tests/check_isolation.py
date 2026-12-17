# Run by hand: python3 pipeline/tests/check_isolation.py (needs bwrap and the run store). Lead, 2026-12-05.
# Fixture: an agent sandbox for one packet must see its own packet and nothing else from the run store or W5's cache,
# and none of the owner's global agent instructions (expect an empty list).
import json, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path.home() / "sievary/pipeline/agents"))
from sandbox import bwrap_prefix
runs = Path.home() / ".local/share/sievary/runs"
mine = Path(tempfile.mkdtemp(dir=runs, prefix="isolation-check-"))
(mine / "packet.json").write_text(json.dumps({"python": str(Path.home() / ".cache/sievary-w5-20261205/verified/statsmodels-pinned/sp/bin/python")}))
python = json.loads((mine / "packet.json").read_text())["python"]
probe = ("import os, pathlib; r=pathlib.Path.home()/'.local/share/sievary/runs'; "
         "print('runs:', sorted(p.name for p in r.iterdir())); "
         "print('w5 cache:', sorted(os.listdir(pathlib.Path.home()/'.cache/sievary-w5-20261205'))); "
         "print('own packet:', (pathlib.Path.cwd()/'packet.json').is_file()); "
         "h=pathlib.Path.home(); print('owner instructions readable:', [str(f) for f in (h/'.codex/AGENTS.md', h/'.claude/CLAUDE.md') if f.is_file() and f.stat().st_size]); "
         "import statsmodels; print('statsmodels ok', statsmodels.__version__)")
out = subprocess.run(bwrap_prefix(mine, python=python, blind=True) + [python, "-c", probe], capture_output=True, text=True)
print(out.stdout, out.stderr[-600:])
(mine / "packet.json").unlink(); mine.rmdir()
