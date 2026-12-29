"""The drops of the helpers: each has its own colour, because none of them has the mouse. One that reads a window goes over it line by line, one that searches the web drifts beside the card,
and when it is ready it turns green and leaves. Only a picture: clicks go through, and nothing here touches a window."""
from __future__ import annotations

import json
import math
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import screen as s

SKINS = (((255, 204, 160), (214, 92, 58)), ((160, 240, 226), (24, 138, 126)), ((214, 202, 255), (112, 88, 214)))


class Swarm:
    """For whoever sends helpers out; without the picture their work goes on all the same."""

    def __init__(self):
        self.lock = threading.Lock()
        try:
            self.p = s.tie(subprocess.Popen([sys.executable, *(s.SHOW("swarm") if hasattr(s, "SHOW") else [str(Path(__file__).resolve()), "show"])], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, encoding="utf-8", creationflags=0x08000000))
        except OSError:
            self.p = None

    def tell(self, i: int, say: str = "", mood: str = "work", window: int = 0) -> None:
        with self.lock:
            try:
                self.p.stdin.write(json.dumps({"i": i, "say": say, "mood": mood, "window": int(window)}) + "\n")
                self.p.stdin.flush()
            except (OSError, ValueError, AttributeError):
                pass

    def hurry(self) -> None:
        self.tell(-1)

    def close(self) -> None:
        """They say goodbye by themselves and then the process ends."""
        try:
            self.p.stdin.close()
        except (OSError, ValueError, AttributeError):
            pass
        if self.p:
            self.p.stdin = None


def seat(h: int, i: int, now: float, still: bool) -> tuple[float, float] | None:
    """Where the drop reads in that window, or None when that place is covered by another one."""
    import ctypes
    from ctypes import wintypes as w
    if not h or not s.u.IsWindow(ctypes.c_void_p(h)) or s.u.IsIconic(ctypes.c_void_p(h)):
        return None
    x1, y1, wide, tall = s.rect(h)
    if wide < 200 or tall < 160:
        return None
    line, lines = 2.6, 6
    t = 0.0 if still else now + i * 1.1
    k = (t % line) / line
    along = min(1, k / .82)
    along = along * along * (3 - 2 * along) if k < .82 else 1 - (k - .82) / .18  # quickly back to the start of the next line
    row = (int(t / line) % lines + (max(0, k - .82) / .18)) % lines
    x, y = x1 + wide * (.16 + .5 * along), y1 + tall * (.24 + .1 * row)
    top = s.u.GetAncestor(ctypes.c_void_p(s.u.WindowFromPoint(w.POINT(round(x), round(y))) or 0), 2)
    return (x, y) if top == h else None


def show() -> None:
    import ctypes
    from ctypes import wintypes as w

    import card
    import fx
    import numpy as np
    class Drop(fx.Companion):
        W, H, CX, CY = 510, 150, 74, 72
    got: queue.Queue = queue.Queue()
    threading.Thread(target=lambda: ([got.put(json.loads(x)) for x in sys.stdin], got.put(None)), daemon=True).start()
    s.u.WindowFromPoint.argtypes, s.u.WindowFromPoint.restype = [w.POINT], ctypes.c_void_p
    s.u.GetAncestor.argtypes, s.u.GetAncestor.restype = [ctypes.c_void_p, ctypes.c_uint], ctypes.c_void_p
    at = w.POINT()
    s.u.GetCursorPos(ctypes.byref(at))
    x1, y1, x2, y2 = card.work_area(at.x, at.y)
    k = max(1.0, s.u.GetDpiForSystem() / 96)
    all_, last, leave, born0 = {}, time.time(), 0.0, time.time()
    while True:
        now = time.time()
        dt, last = min(.05, now - last), now
        while not got.empty():
            x = got.get()
            if x is None:
                leave = leave or now
                continue
            if x["i"] < 0:  # the whip of the boss, heard here too
                for n, c in enumerate(all_.values()):
                    c.jumps = [now + .95 + n * .06, now + 1.75 + n * .06]
                continue
            c = all_.get(x["i"])
            if not c:
                c = all_[x["i"]] = Drop()
                c.pos, c.vel, c.wide, c.speed, c.born, c.end, c.window, c.skin = [x2 - 190 * k, y1 + 90 * k], [0.0, 0.0], 0.0, 0.0, now, 0.0, 0, [np.asarray(v, float) for v in SKINS[x["i"] % 3]]
            if x["say"] and x["say"] != c.say:
                c.old, c.say, c.changed = c.say, x["say"], now
            c.window = x["window"] or c.window
            if x["mood"] != c.mood:
                c.mood = x["mood"]
                c.clicks.append((now, *c.pos))
                if c.mood in ("done", "stop"):
                    c.end = now + 2.2
        for i, c in list(all_.items()):
            end = min(v for v in (c.end, leave and leave + .6, 9e12) if v)
            out = 1.0 if now < end else max(0.0, 1 - (now - end) / .35)
            if out <= 0:
                c.layer.close()
                del all_[i]
                continue
            t = 0 if c.still else now
            goal = (seat(c.window, i, t, c.still) if c.mood == "work" else tuple(c.pos)) or (x2 - (470 + 34 * math.sin(t * .7 + i * 2)) * k, y1 + (74 + i * 62 + 9 * math.sin(t * 1.3 + i)) * k)
            for a in (0, 1):
                if c.still:
                    c.pos[a] = goal[a]
                else:
                    c.vel[a] += ((goal[a] - c.pos[a]) * 34 - c.vel[a] * 10.5) * dt
                    c.pos[a] += c.vel[a] * dt
            while getattr(c, "jumps", None) and now > c.jumps[0]:
                c.jumps.pop(0)
                if not c.still:
                    c.vel[1] -= 620
                    c.changed, c.old = now, ""
            pull = 0 if c.still else min(.34, max(0, math.hypot(*c.vel) - 60) / 2400)
            c.lean = math.atan2(c.vel[1], c.vel[0]), c.lean[1] + (pull - c.lean[1]) * min(1, dt * 14)
            _, _, right, _ = fx.monitor(round(c.pos[0]), round(c.pos[1]))
            flip = 1 if c.window and c.pos[0] < right - 420 else -1
            want = c.text(c.say).shape[1] + 50 if c.say and now - c.born > .3 else 0
            c.speed += ((want - c.wide) * 260 - c.speed * 26) * dt
            c.wide = want if c.still else max(0, c.wide + c.speed * dt)
            for a in (0, 1):
                to = SKINS[i % 3][a] if c.mood == "work" else fx.MOOD[c.mood][a]
                c.skin[a] += (np.asarray(to) - c.skin[a]) * min(1, dt * 8)
            since = now - c.changed
            squash = 0 if c.still or since > .5 else .12 * math.exp(-since * 7) * math.cos(since * 24)
            grow = max(.01, (1.0 if c.still else fx.ease((now - c.born) / .4)) * out)
            cx, cy = c.CX if flip > 0 else c.W - c.CX, c.CY
            left, top = int(c.pos[0]) - cx, int(c.pos[1]) - cy
            rgb, alpha = c.frame(now - c.born + i * 3, (c.pos[0] - left, c.pos[1] - top), grow, c.wide, c.skin, squash, (left, top), flip)
            c.layer.put(rgb, alpha, left, top, out)
        if leave and not all_ or now - born0 > 900:
            return
        time.sleep(max(.004, .03 - (time.time() - now)))


if __name__ == "__main__" and sys.argv[1:] == ["show"]:
    show()
