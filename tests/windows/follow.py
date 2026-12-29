"""A circle stays on its button: the window moves, the page scrolls, another window comes over it. Uses real windows, so run it on a desktop where nobody works.
python tests/windows/follow.py [app/scripts]"""
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else str(HERE.parents[1] / "app" / "scripts"))
import follow  # noqa: E402
import fx  # noqa: E402

bad = 0
tmp = Path(tempfile.mkdtemp())
order = tmp / "order"
order.write_text("")
p = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HERE / "follow.ps1")], env={**os.environ, "F_ORDER": str(order)})
u = ctypes.windll.user32
u.FindWindowW.restype = u.FindWindowExW.restype = ctypes.c_void_p


def ok(what: str, good: bool, more="") -> None:
    global bad
    bad += not good
    print("ok   " if good else "WRONG", what, "" if good else more, flush=True)


n = 0


def do(*words, rest: float = .7) -> None:
    global n
    n += 1
    order.write_text(" ".join(map(str, (n, *words))))
    time.sleep(rest)


try:
    form = 0
    for _ in range(80):
        if form := u.FindWindowW(None, "Follow test"):
            break
        time.sleep(.25)
    time.sleep(.6)
    pane = u.FindWindowExW(ctypes.c_void_p(form), None, None, None)
    button = u.FindWindowExW(ctypes.c_void_p(pane), None, None, "Here")
    layers, real, seen = [], fx.Layer, []

    class Layer(real):
        def __init__(self, *a):
            super().__init__(*a)
            layers.append(self)

        def put(self, rgb, alpha, x, y, opacity=1.0):
            seen.append((x, y, opacity))
            super().put(rgb, alpha, x, y, opacity)
    fx.Layer = Layer

    def start(long: float = 30):
        at = follow.rect(button)
        f = tmp / f"m{time.time_ns()}.json"
        f.write_text(json.dumps({"marks": [{"kind": "circle", "at": list(at), "text": "Press here"}], "for": long}))
        t = threading.Thread(target=fx.show_marks, args=(str(f),), daemon=True)
        t.start()
        time.sleep(1.4)
        b = follow.rect(button)
        return t, (seen[-1][0] - b[0], seen[-1][1] - b[1])

    def near(gap) -> bool:
        b = follow.rect(button)
        return abs(seen[-1][0] - b[0] - gap[0]) <= 2 and abs(seen[-1][1] - b[1] - gap[1]) <= 2 and seen[-1][2] > .95
    t, gap = start()
    ok("the circle is there", t.is_alive() and near(gap))
    do("move", 320, 200)
    ok("it goes with the window", near(gap), (seen[-1], follow.rect(button), gap))
    do("scroll", 60)
    ok("it goes with the page", near(gap), (seen[-1], follow.rect(button), gap))
    do("scroll", 700)
    ok("scrolled away it is not shown", seen[-1][2] == 0, seen[-1])
    do("scroll", 0)
    ok("and comes back", near(gap), seen[-1])
    do("cover", rest=1.0)
    ok("under another window it is not shown", seen[-1][2] == 0, seen[-1])
    do("uncover", rest=1.0)
    ok("and comes back after it", near(gap), seen[-1])
    do("min", rest=1.0)
    ok("it ends when the window is put away", not t.is_alive())
    ok("nothing stays on the screen", all(not x.bits for x in layers))
finally:
    p.kill()
print("wrong:", bad)
sys.exit(bool(bad))
