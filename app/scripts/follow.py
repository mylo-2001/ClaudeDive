"""Windows: a circle or a frame stays on the thing it shows, when the window is moved, the page is scrolled or something else comes over it.
It asks Windows for the place of that one element again and again; no picture is taken and nothing leaves the computer."""
from __future__ import annotations

import ctypes
import threading
import time
from ctypes import byref, c_int, c_void_p
from ctypes import wintypes as w

u = ctypes.windll.user32
u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [w.POINT], c_void_p
u.GetAncestor.argtypes, u.GetAncestor.restype = [c_void_p, ctypes.c_uint], c_void_p


def root(x: float, y: float) -> int:
    """The window the person sees at this point. Our own drawings let the mouse through, so they do not count."""
    return u.GetAncestor(u.WindowFromPoint(w.POINT(round(x), round(y))), 2) or 0


def rect(h: int) -> tuple:
    r = w.RECT()
    return (r.left, r.top, r.right - r.left, r.bottom - r.top) if u.GetWindowRect(c_void_p(h), byref(r)) else ()


def aim(marks: list[dict]) -> tuple | None:
    """What the drawing is about: the thing inside the first circle or frame, or the tip of the first arrow."""
    for m in marks:
        if m["kind"] in ("box", "circle"):
            x, y, a, b = m["at"]
            return x, y, a, b
    for m in marks:
        if m["kind"] == "arrow":
            return m["at"][2], m["at"][3], 0, 0
    return None


class Follow:
    def __init__(self, marks: list[dict]):
        self.at, self.off = aim(marks), threading.Event()
        self.h, self.box, self.first, self.live, self.lost, self.over = 0, (), None, None, False, 0.0
        if not self.at:
            return
        x, y, a, b = self.at
        self.mid = x + a / 2, y + b / 2
        self.h = root(*self.mid)
        self.box = rect(self.h) if self.h else ()
        if self.h:
            threading.Thread(target=self.watch, daemon=True).start()  # a program that hangs must not stop the drawing

    def watch(self) -> None:
        """The element itself: self.first is where it was, self.live where it is, () while it is scrolled away."""
        import uia
        uia.ole.CoInitializeEx(None, 0)
        api, e = c_void_p(), c_void_p()
        try:
            if uia.ole.CoCreateInstance(byref(uia.GUID("{ff48dba4-60ef-4201-aa87-54103eef594e}")), None, 1, byref(uia.GUID("{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}")), byref(api)):
                return
            there = lambda x, y, to: uia.call(api, 7, c_void_p((round(y) & 0xFFFFFFFF) << 32 | round(x) & 0xFFFFFFFF), byref(to))
            there(*self.mid, e)

            def where() -> tuple:
                r, gone = w.RECT(), c_int()
                uia.call(e, 38, byref(gone))
                uia.call(e, 43, byref(r))
                return () if gone.value or r.right <= r.left or r.bottom <= r.top else (r.left, r.top, r.right - r.left, r.bottom - r.top)
            it = where()
            _, _, a, b = self.at
            if not it or a and (it[2] > a * 1.6 + 12 or it[3] > b * 1.6 + 12) or not a and it[2] * it[3] > 90000:
                return  # not the thing in the circle but a large part around it: then only the window is followed
            self.first = self.live = it
            while not self.off.is_set():
                now = where()
                if now:  # many programs do not say that something is scrolled out of sight: what is seen at its place now?
                    top, same = c_void_p(), c_int(1)
                    try:
                        there(now[0] + now[2] / 2, now[1] + now[3] / 2, top)
                        uia.call(api, 3, e, top, byref(same))
                    except OSError:
                        same.value = 0
                    finally:
                        uia.release(top)
                    now = now if same.value else ()
                self.live = now
                self.off.wait(.04)
        except OSError:
            self.lost = self.first is not None  # the element is gone, for example its page was closed
        finally:
            for o in (e, api):
                uia.release(o)

    def step(self) -> tuple | None:
        """(right, down, visible) since the beginning, or None when the drawing has nothing to show any more."""
        if not self.h:
            return 0, 0, True
        now = rect(self.h)
        if not now or self.lost:
            return None
        if u.IsIconic(c_void_p(self.h)) or not u.IsWindowVisible(c_void_p(self.h)):
            return None
        if self.first:
            if not self.live:
                return 0, 0, False
            dx, dy = self.live[0] + self.live[2] / 2 - self.first[0] - self.first[2] / 2, self.live[1] + self.live[3] / 2 - self.first[1] - self.first[3] / 2
        elif now[2:] != self.box[2:]:
            return None  # another size puts everything elsewhere, and nobody says where
        else:
            dx, dy = now[0] - self.box[0], now[1] - self.box[1]
        top = root(self.mid[0] + dx, self.mid[1] + dy)
        if top == self.h or not top:
            self.over = 0.0
        else:
            self.over = self.over or time.time()
        return round(dx), round(dy), not (self.over and time.time() - self.over > .15)

    def stop(self) -> None:
        self.off.set()
