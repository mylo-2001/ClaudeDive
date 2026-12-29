"""How fast and how right: ClaudeDive's own brain with the real Claude, in a small program on a hidden desktop.

    python tests/windows/measure.py [runs of each job, 5] [model, haiku]

It uses your own Claude Code and your plan. Nothing is sent but the test program's window. Your screen, mouse and keyboard are not touched;
a hidden desktop has none, so this measures buttons and fields that ClaudeDive reaches through the program, not mouse movements.
Needs pywin32 (pip install pywin32), which ClaudeDive itself does not."""
import ctypes
import json
import os
import queue
import statistics
import subprocess
import sys
import tempfile
import time
import types
from ctypes import wintypes as wt
from pathlib import Path

HERE = Path(__file__).resolve().parent
JOBS = [("two fields and a box", "put Anna Smith in Customer and Athens in City, and tick Weekly", {"Customer": "Anna Smith", "City": "Athens", "Weekly": True, "count": 0}),
        ("a button three times", "press Count three times", {"Customer": "", "City": "", "Weekly": False, "count": 3}),
        ("press, look, decide", "press Count, one press at a time, until it says counted 2, and then write done in City", {"Customer": "", "City": "done", "Weekly": False, "count": 2})]


def outside() -> None:
    import win32con
    import win32event
    import win32process
    import win32service
    keep = win32service.CreateDesktop("claudedive-measure", 0, win32con.GENERIC_ALL, None)  # it lives as long as this name does
    si = win32process.STARTUPINFO()
    si.lpDesktop = "claudedive-measure"
    out = Path(tempfile.mkdtemp()) / "out.txt"
    p = win32process.CreateProcess(None, f'cmd /c ""{sys.executable}" -X utf8 "{__file__}" inside {" ".join(sys.argv[1:])} > "{out}" 2>&1"', None, None, False, 0x08000000, dict(os.environ, CLAUDEDIVE_LANG="en"), None, si)[0]
    win32event.WaitForSingleObject(p, 900_000)
    print(out.read_text("utf-8"), "" if keep else "")


def spent(pid: int) -> tuple[float, float]:
    """(seconds of processor, MB of memory at most) of a process."""
    class Mem(ctypes.Structure):
        _fields_ = [("cb", wt.DWORD), ("faults", wt.DWORD), *((n, ctypes.c_size_t) for n in ("peak", "now", "a", "b", "c", "d", "page", "peakpage"))]
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = ctypes.c_void_p
    p = ctypes.c_void_p(k.OpenProcess(0x1000, False, pid))
    t = [wt.FILETIME() for _ in range(4)]
    k.GetProcessTimes(p, *map(ctypes.byref, t))
    m = Mem(cb=ctypes.sizeof(Mem))
    ctypes.WinDLL("psapi").GetProcessMemoryInfo(p, ctypes.byref(m), m.cb)
    k.CloseHandle(p)
    return sum((x.dwHighDateTime << 32 | x.dwLowDateTime) / 1e7 for x in t[2:]), m.peak / 1e6


def inside(runs: int, model: str) -> None:
    from unittest.mock import MagicMock
    os.environ["TEMP"] = os.environ["TMP"] = tempfile.tempdir = tempfile.mkdtemp()
    sys.path.insert(0, str(HERE.parents[1] / "app" / "scripts"))
    sys.argv = ["x"]
    import brain
    import direct
    import limits
    import proof
    import screen as s
    import stream
    s.NO_HANDS = s.NO_HANDS - {"powershell"}  # the test program runs in it
    s.popups = lambda h: []
    sys.modules["voice"] = types.SimpleNamespace(draw=lambda m, t: None, app=lambda x: x)
    used: list = []
    saw = limits.saw
    limits.saw = lambda m: (used.append(m["usage"]) if m.get("type") == "result" and m.get("usage") else None, saw(m))[1]

    class Live:
        turn, aim, speed, sight, by_hand, direct = 1, 0, 8.0, None, False, False

        def __init__(self, h):
            self.h, self.keep, self.said, self.adds, self.drop, self.reel, self.first = h, {"remember": []}, [], queue.Queue(), MagicMock(), MagicMock(), 0.0
        target = lambda self: self.h
        more = lambda self: ""
        private = staticmethod(lambda *a: False)
        allowed = lambda self, x: x != "memory"
        changes = lambda self, x: False
        around = opened = lambda self: [self.h]
        hidden = lambda self: []
        save = lambda self: None
        show = lambda self, *a: None
        answer = lambda self, t, *a, **k: self.said.append(t)

        def step(self, h, st):
            s.run(h, [st], self.speed, False, False)

    def watch(b):  # a hidden desktop has no screen to read: the program draws itself
        def grab():
            im = proof.picture(b.at)
            return im and im.convert("RGB")
        return stream.Flow(grab, lambda: {x: s.title(x) for x in s.windows() if s.pid_of(x) == s.pid_of(b.at)}, .2)
    brain.Brain.watch = staticmethod(watch)
    begun: list = []
    proven = brain.Brain.proven
    brain.Brain.proven = lambda b, *a, **k: (begun.append(time.time()), proven(b, *a, **k))[1]

    def state(h) -> dict:
        got = {}
        for name, kind in (("Customer", "Edit"), ("City", "Edit"), ("Weekly", "CheckBox")):
            direct.each(h, lambda c: c["name"] == name and c["type"] == kind, lambda e, c: got.update({name: direct.read(e, kind)}) or True)
        direct.each(h, lambda c: c["name"].startswith("counted"), lambda e, c: got.update(count=int(c["name"].split()[-1])) or True)
        got["Weekly"] = str(got.get("Weekly")).lower() in ("true", "1", "on")
        got["Customer"], got["City"] = got.get("Customer") or "", got.get("City") or ""
        return got
    rows, cpu0, t0 = [], spent(os.getpid())[0], time.time()
    for name, goal, want in JOBS:
        for n in range(runs):
            form = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HERE / "form.ps1")])
            try:
                h, end = 0, time.time() + 20
                while not h and time.time() < end:
                    time.sleep(.2)
                    h = next((x for x in s.windows() if s.title(x) == "ClaudeDive measure"), 0)
                time.sleep(.5)
                live = Live(h)
                b = brain.Brain(live, model)
                live.brain = b
                b.warm()
                time.sleep(4)  # ClaudeDive keeps Claude ready while it is open
                begun.clear()
                used.clear()
                t, why = time.time(), ""
                try:
                    b.ask(goal, 1)
                except s.Stop as e:
                    why = str(e)
                long, found = time.time() - t, state(h)
                b.stop()
                rows.append({"job": name, "right": found == want, "first": round(begun[0] - t, 2) if begun else None, "all": round(long, 2),
                             "read": sum(u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) for u in used), "cached": sum(u.get("cache_read_input_tokens", 0) for u in used), "written": sum(u.get("output_tokens", 0) for u in used)})
                print(json.dumps(rows[-1]), "" if rows[-1]["right"] else (found, why, live.said), flush=True)
            finally:
                form.kill()
    cpu, mem = spent(os.getpid())
    mid = lambda k, r: statistics.median([x[k] for x in r if x[k] is not None] or [0])
    print("\n| Job | Right | First action | Whole job | New tokens read | Written |\n|---|---|---|---|---|---|")
    for name, *_ in JOBS:
        r = [x for x in rows if x["job"] == name]
        print(f"| {name} | {sum(x['right'] for x in r)} of {len(r)} | {mid('first', r):.1f} s | {mid('all', r):.1f} s | {mid('read', r):,.0f} | {mid('written', r):,.0f} |")
    print(f"\nMiddle values, model {model}. ClaudeDive itself: {100 * (cpu - cpu0) / (time.time() - t0):.0f} % of one processor core on average, {mem:.0f} MB at most.")


if __name__ == "__main__":
    if sys.argv[1:2] == ["inside"]:
        inside(int((sys.argv[2:3] or ["5"])[0]), (sys.argv[3:4] or ["haiku"])[0])
    else:
        outside()
