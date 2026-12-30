"""Every file loads on Windows by itself. The updater of each older version does exactly this with the whole source, and refuses the update when one fails.
python tests/release/loads.py"""
import importlib
import sys
from pathlib import Path

at = Path(__file__).resolve().parents[2] / "app" / "scripts"
sys.path.insert(0, str(at))
sys.dont_write_bytecode = True
bad = 0
for f in sorted(at.glob("*.py")):
    try:
        importlib.import_module(f.stem)
    except Exception as e:  # noqa: BLE001
        bad += 1
        print("WRONG", f.name, type(e).__name__, e)
print("wrong:", bad)
sys.exit(bool(bad))
