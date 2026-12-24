"""The place to type to the helper, under the button of the Claude window. It grows out of the button, folds to a small pill
when nobody uses it, and opens again under the mouse. Started by voice.py.
  in:  {"at": [x, y, w, h, scale]}, {"level": 0-1}, {"heard": "..."}, {"busy": true}, {"ear": false}; end of input closes it
  out: {"text": "..."}, {"halt": 1}, {"off": 1}"""
from __future__ import annotations

import lang
import ctypes
import json
import math
import queue
import sys
import threading
import time
import tkinter as tk
from ctypes import wintypes as w

import numpy as np
from PIL import Image, ImageDraw

import button
import fx

u = ctypes.windll.user32
DARK, EDGE = (30, 30, 34), (28, 122, 168)
el = button.GREEK


class Box:
    W, SMALL, H, N = 350, 84, 42, 3

    def __init__(self, at: list[float]):
        self.at, self.q, self.still = at, queue.Queue(), fx.calm()
        self.k = at[4]
        self.w, self.h = round(self.W * self.k), round(self.H * self.k)
        self.layer = fx.Layer(self.w, self.h)
        self.born = self.used = self.then = time.time()
        self.open, self.out, self.level, self.seen, self.warm = 0.0, None, 0.0, 0.0, 0.0
        self.heard, self.heard_at, self.busy, self.ear, self.mouse, self.old = "", 0.0, False, True, True, []
        self.drawn = None
        r = self.root = tk.Tk()
        r.title("screen-copilot")
        r.overrideredirect(True)
        r.attributes("-topmost", True, "-alpha", 0.0)
        r.configure(bg="#1e1e22")
        self.text = tk.StringVar()
        self.entry = tk.Entry(r, textvariable=self.text, bd=0, highlightthickness=0, bg="#1e1e22", fg="white",
                              insertbackground="#d97757", selectbackground="#1c7aa8", font=("Segoe UI", -round(15 * self.k)))
        self.hint = tk.Label(r, bd=0, bg="#1e1e22", fg="#a9a9b2", anchor="w", cursor="xterm", font=("Segoe UI", -round(15 * self.k)))
        self.entry.pack(fill="both", expand=True)
        self.entry.bind("<Return>", self.enter)
        self.entry.bind("<Up>", lambda e: self.old and self.text.set(self.old[-1]))
        for x in (self.entry, self.hint):
            x.bind("<Button-1>", lambda e: self.entry.focus_force())
        self.shown = False
        threading.Thread(target=self.listen, daemon=True).start()
        r.after(1, self.tick)
        r.mainloop()

    def listen(self) -> None:
        for line in sys.stdin:
            self.q.put(line)
        self.q.put(None)

    @staticmethod
    def tell(**m) -> None:
        print(json.dumps(m), flush=True)

    def enter(self, _=None) -> None:
        if t := self.text.get().strip():
            self.old.append(t)
            self.text.set("")
            self.used = time.time()
            self.tell(text=t[:2000])

    def read(self, now: float) -> None:
        while not self.q.empty():
            line = self.q.get()
            if line is None:
                self.out = self.out or now
                continue
            m = json.loads(line)
            self.at = m.get("at", self.at)
            self.level = m.get("level", self.level)
            self.busy, self.ear = m.get("busy", self.busy), m.get("ear", self.ear)
            if "heard" in m:
                self.heard, self.heard_at = m["heard"], now

    def tick(self) -> None:
        now = time.time()
        dt, self.then = min(0.05, now - self.then), now
        self.read(now)
        k, p = self.k, w.POINT()
        u.GetCursorPos(ctypes.byref(p))
        left, top = round(self.at[0] + self.at[2] - self.w), round(self.at[1] + self.at[3] + 7 * k)
        area = w.RECT()  # near the bottom of a monitor (the creature sits there) the field opens above, over its bubble
        info = (ctypes.c_byte * 40)()
        ctypes.memmove(info, ctypes.byref(w.DWORD(40)), 4)
        u.MonitorFromPoint.restype = ctypes.c_void_p
        u.GetMonitorInfoW(ctypes.c_void_p(u.MonitorFromPoint(w.POINT(round(self.at[0]), round(self.at[1])), 2)), info)
        ctypes.memmove(ctypes.byref(area), ctypes.byref(info, 20), 16)
        if area.bottom and top + self.h > area.bottom:
            top = round(self.at[1] - self.h - 78 * k)
        if area.right:
            left = max(area.left, min(left, area.right - self.w))
        wide = self.SMALL + (self.W - self.SMALL) * fx.glide(self.open)
        x1 = left + self.w - wide * k
        over = x1 <= p.x < left + self.w and top <= p.y < top + self.h
        typing = u.GetAncestor(ctypes.c_void_p(self.root.winfo_id()), 2) == u.GetForegroundWindow()
        if over or typing or self.text.get() or now - self.heard_at < 2.5:
            self.used = now
        want = now - self.used < 3.5 and not self.out
        step = 1 if self.still else dt / 0.34
        self.open = min(1, max(0, self.open + (step if want else -step)))
        grow = 1.0 if self.still else fx.glide((now - self.born) / 0.36)
        if self.out:
            grow = 0.0 if self.still else 1 - fx.glide((now - self.out) / 0.26)
            if grow <= 0.01:
                return self.root.destroy()
        self.seen += (self.level - self.seen) * 0.35
        cross = left + self.w - 20 * k  # the round button at the right end
        near = over and abs(p.x - cross) < 14 * k
        self.warm += ((1 if near else 0) - self.warm) * (1 if self.still else min(1, dt * 14))
        state = u.GetAsyncKeyState(1)
        pressed = bool(state & 0x8000)
        if (pressed and not self.mouse or state & 1 and not pressed and not self.mouse) and near and not self.out:
            self.tell(**({"halt": 1} if self.busy else {"off": 1}))
        self.mouse = pressed
        self.paint(wide * k, grow, now, left, top)
        self.place(left, top, now)
        self.root.after(16 if self.ear or over or 0 < self.open < 1 or grow < 1 else 40, self.tick)

    def place(self, left: int, top: int, now: float) -> None:
        """The real text field lies on the drawn pill, only when the pill is fully open."""
        show = self.open > 0.98 and now - self.born > 0.36 and not self.out
        k = self.k
        if show:
            spot = f"{self.w - round(124 * k)}x{round(24 * k)}+{left + round(44 * k)}+{top + round(9 * k)}"
            if spot != getattr(self, "spot", None):
                self.spot = spot
                self.root.geometry(spot)
            empty = not self.text.get()
            t = f"«{self.heard}»" if now - self.heard_at < 2.5 and self.heard else \
                lang.say("Μίλα ή γράψε", "Talk or type") if self.ear else lang.say("Γράψε τι να κάνω", "Type what to do")
            if self.hint.cget("text") != t:
                self.hint.configure(text=t)
            if empty != bool(self.hint.winfo_manager()):
                self.hint.place(x=round(3 * k), y=0, relwidth=1, relheight=1) if empty else self.hint.place_forget()
        if show != self.shown:
            self.shown = show
            self.root.attributes("-alpha", 1.0 if show else 0.0)

    def paint(self, wide: float, grow: float, now: float, left: int, top: int) -> None:
        state = (tuple(fx.tone.chosen()), round(wide), round(grow, 2), round(self.warm, 2), self.busy, self.ear, left, top, round(now * 30) if self.ear and not self.still else round(self.seen, 2))
        if state == self.drawn:
            return
        self.drawn = state
        n, k = self.N, self.k
        W, H = self.w * n, self.h * n
        im = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(im)
        z = k * n
        tall = H * (0.35 + 0.65 * grow)
        x1, y2 = W - wide * n * (0.4 + 0.6 * grow), tall - 2 * z
        d.rounded_rectangle((x1 + z, z, W - z, y2), (y2 - z) / 2, fill=(*DARK, 255), outline=(*((fx.tint("listen", now)[1] if fx.tone.chosen() else EDGE) if self.ear else (90, 90, 98)), 255), width=round(1.4 * z))
        if grow > 0.9:
            mid = H / 2 - z / 2
            button.creature(d, x1 + 23 * z, mid, 10 * z / 12, (*(fx.tint("listen", now)[0] if fx.tone.chosen() else button.CLAY), 255), DARK, self.ear, now, 0, self.seen, self.still)
            if self.ear:
                button.dots(d, W - 49 * z, mid, z, self.seen, now, self.still, (165, 240, 232, 255)) if self.open > 0.6 else None
            cx, r = W - 20 * z, 11 * z
            base = [round(a + (b - a) * self.warm) for a, b in zip((62, 62, 70), button.DEEP)]
            d.ellipse((cx - r, mid - r, cx + r, mid + r), fill=(*base, 255))
            if self.busy:
                q = 3.4 * z
                d.rounded_rectangle((cx - q, mid - q, cx + q, mid + q), z, fill=(255, 255, 255, 255))
            else:
                q = 3.3 * z
                for s in (1, -1):
                    d.line((cx - q, mid - q * s, cx + q, mid + q * s), fill=(255, 255, 255, 255), width=round(1.6 * z))
        px = np.asarray(im.resize((self.w, self.h), Image.Resampling.LANCZOS), np.float32) / 255
        self.layer.put(px[..., :3] * px[..., 3:], px[..., 3], left, top, min(1, grow * 1.6))


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8")
    Box(json.loads(sys.argv[1]))
