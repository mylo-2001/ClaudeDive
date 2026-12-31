"""Before each release, on the computer it is made on and on the test computers: everything that needs no Claude account and no person.
The parts run side by side, each in a process of its own, and one line comes back for each.
python tests/release/all.py [FOLDER_OF_SCRIPTS]      0 when all is well"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

T = Path(__file__).resolve().parents[1]
APP = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else T.parent / "app" / "scripts"
WIN = os.name == "nt"
PARTS = [("every place that asks stops at a no", "release/asks.py"), ("no download lacks a file it asks for", "release/needs.py"),
         ("what may be pressed and what is asked", "unix/rules.py"), ("going on and doing again", "common/goon.py"),
         *([("a cut job goes on", "windows/again.py"), ("the program is whole", APP / "selfcheck.py"), ("every file loads", "release/loads.py"), ("what counts as a yes", "windows/yes.py"), ("the moment after a yes", "windows/regret.py"),
            ("a report without the person", "windows/report.py"), ("sentences for the Control Center", "windows/center_words.py")] if WIN else
           [("what counts as a yes", "unix/yes.py"), ("the moment after a yes", "unix/regret.py"), ("history and doing again", "unix/again.py")])]


def run(part):
    name, file = part
    t = time.time()
    try:
        r = subprocess.run([sys.executable, "-B", "-X", "utf8", str(T / file), str(APP)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=150, cwd=T.parent, stdin=subprocess.DEVNULL,
                           env={**os.environ, "CLAUDEDIVE_LANG": "en", "PYTHONUTF8": "1"})
        out, code = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        out, code = f"WRONG it did not end\n{e.stdout or ''}", 1
    lines = out.splitlines()
    good, bad = sum(x.startswith("ok") for x in lines), [x for x in lines if x.startswith("WRONG")]
    return name, code == 0 and not bad, good, bad or lines[-4:], time.time() - t


if __name__ == "__main__":
    fails = 0
    with ThreadPoolExecutor(4) as pool:
        for name, well, good, why, long in pool.map(run, PARTS):
            print(f"{'ok   ' if well else 'WRONG'} {name}{f': {good}' if good else ''} ({long:.0f} s)", *([] if well else ["      " + x[:220] for x in why]), sep="\n" if not well else "", flush=True)
            fails += not well
    print("wrong:", fails)
    sys.exit(bool(fails))
