"""Opens the real window and asks the page itself what it shows. window.py FOLDER: pictures and seen.txt go there. Ends after about 90 seconds at most; the exit code says if it was right."""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

out, t0 = Path(sys.argv[1]), time.time()
sys.path.insert(0, str(Path.home() / ".local/share/claudedive/app/scripts"))
sys.argv = [sys.argv[0]]
import unix  # noqa: E402
unix.WORDS[:] = ["window"]  # with its large window from the start

WHAT = """JSON.stringify({look:document.body.className,title:(document.querySelector('h1,h2')||{}).innerText,field:!!document.getElementById('text').placeholder,
 commands:document.querySelectorAll('#dock button').length,color:getComputedStyle(document.body).backgroundColor,wide:innerWidth,high:innerHeight,side:document.documentElement.scrollWidth-innerWidth})"""
seen, apps = [], []
made = unix.App.__init__


def note(*a) -> None:
    seen.append(" ".join([f"{time.time() - t0:5.1f}", *map(str, a)]))
    print(seen[-1], flush=True)


def init(self, tell):
    made(self, tell)
    apps.append(self)
    note("effects", self.waves.on)


def picture(name: str) -> None:
    subprocess.run(["screencapture", "-x", str(out / name)] if unix.MAC else ["import", "-window", "root", str(out / name)], check=False)


def watch() -> None:
    right, good = False, []
    for i in range(32):
        time.sleep(2.5)
        try:
            x = json.loads(apps[0].win.call("Runtime.evaluate", apps[0].win.page, wait=5, expression=WHAT, returnByValue=True)["result"]["value"])
            note(x)
            right = x["look"].split()[0] == ("mac" if unix.MAC else "tux") and x["field"] and x["commands"] > 6 and x["side"] <= 0
        except Exception as e:  # noqa: BLE001 - it is what we want to know
            note(type(e).__name__, e)
        if right:
            good.append(i)
        if i % 3 == 0 or len(good) in (1, 4):
            picture(f"w{i}.png")
        if len(good) > 3:
            break
    note("RIGHT" if right else "NOT RIGHT")
    os._exit(0 if right else 5)


unix.App.__init__ = init
begin = unix.App.begin
unix.App.begin = lambda self: (note("page is ready"), begin(self), note("started"))[0]
threading.Thread(target=watch, daemon=True).start()
note("window ended", unix.window())
os._exit(6)
