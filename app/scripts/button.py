"""The button in the title bar of the Claude window. It is our own small window laid over it; the Claude app is not changed.
Left click: start or stop listening. Right click: the button goes away and the helper ends."""
from __future__ import annotations

import lang
import ctypes
import math
import time
from ctypes import wintypes as w

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import fx
import monitors
import screen as s

u = ctypes.windll.user32
CLAY, DEEP = (217, 119, 87), (186, 82, 50)  # the creature and the edge; the colour that rises under the mouse
import look

ON, ON_DEEP = look.PANEL[6] if look.NOW["set"] != "night" else (92, 82, 196), look.PANEL[5] if look.NOW["set"] not in ("ocean", "night") else (62, 54, 150) if look.NOW["set"] == "night" else (16, 88, 128)  # while it listens, and under the mouse
WHITE = (255, 255, 255, 255)
HAND = 32649
GREEK = lang.GREEK


def creature(d, cx, cy, z, body, hole, on, now, warm, seen, still) -> None:
    """The Claude Code creature, from the rectangles of its SVG (24 x 24 units, z pixels each), so every part can move."""
    step = 0 if still else now * 9
    hop = 0 if still else (1.6 * warm * abs(math.sin(now * 8)) if not on else 1.5 * min(1, seen * 1.5))
    shut = not still and now % 4.3 < 0.13

    def box(x1, y1, x2, y2, fill):
        d.rectangle((cx + (x1 - 12) * z, cy + (y1 - 12.5 - hop) * z, cx + (x2 - 12) * z - 1, cy + (y2 - 12.5 - hop) * z - 1), fill=fill)
    wave = 1.6 * min(1, seen * 1.5) * math.sin(step * 1.3) if on else 0
    box(0, 10.95 - wave, 3.1, 14.05 - wave, body)
    box(20.9, 10.95 + wave, 24, 14.05 + wave, body)
    box(3, 5, 21, 17.1, body)
    for i, x in enumerate((4.5, 7.5, 15, 18)):  # legs: they walk while it listens
        up = 1.3 * max(0, math.sin(step + i * math.pi / 2 * 3)) if on and not still else 0
        box(x, 17, x + 1.5, 20 - up, body)
    for x in (6, 16.5):
        box(x - 0.2, 9.2 if shut else 7.9, x + 1.8, 9.9 if shut else 10.95, (*hole, 255))


def dots(d, x, y, z, seen, now, still, fill) -> None:
    """Three dots that stretch with the voice; z pixels for one unit."""
    q = 1.7 * z
    for i in (-1, 0, 1):
        wave = 0 if still else 0.5 + 0.5 * math.sin(now * 4 - i * 1.1)
        tall = q + q * 0.4 * wave + min(0.75, seen * 1.5) * (1 if i == 0 else 0.7) * 9 * z
        d.rounded_rectangle((x + i * q * 3.2 - q, y - tall, x + i * q * 3.2 + q, y + tall), q, fill=fill)


class Face:
    """Call step() often; it returns True once for every click."""
    W, H, N = 102, 30, 4  # size at 100%, and how much larger it is drawn for smooth edges

    def __init__(self):
        self.layer, self.spot = None, None
        self.level, self.seen, self.quit, self.at, self.drawn = 0.0, 0.0, False, None, None
        self.down, self.look_at, self.still = 0.0, 0.0, fx.calm()
        self.flood, self.warm, self.rise, self.then = 0.0, 0.0, 0.0, time.time()
        self.claude, self.search, self.away = 0, 0.0, None
        self.build(u.GetDpiForSystem() / 96 * look.ZOOM)

    def build(self, k: float) -> None:
        """The window in the size of the monitor it is on."""
        if self.layer:
            self.layer.close()
        self.k, self.drawn = k, None
        self.font = ImageFont.truetype(fx.FONT, round(11.5 * self.k * self.N))
        words = self.font.getlength(lang.say("Ακούω", "Listening")) / self.k / self.N
        self.w, self.h = round(max(self.W, 35.5 + words + 30) * self.k), round(self.H * self.k)  # the word and the dots side by side, in every language
        self.layer = fx.Layer(self.w, self.h)
        self.layer.clicks = True
        __import__("given").ready(self.layer.win)
        self.files = []
        u.GetWindowLongW.restype = ctypes.c_long
        ex = u.GetWindowLongW(self.layer.win, -20)
        u.SetWindowLongW(self.layer.win, -20, ex & ~0x20)  # this one takes clicks, but never the keyboard
        u.SetWindowLongW(self.layer.win, -16, u.GetWindowLongW(self.layer.win, -16) | 0x100)  # SS_NOTIFY
        u.LoadCursorW.restype = ctypes.c_void_p
        self.hand = ctypes.c_void_p(u.LoadCursorW(None, ctypes.c_void_p(HAND)))

    def side(self, on: bool, risen: bool, edge: int, press: int, now: float) -> Image.Image:
        """The button, drawn large. risen: the colour it has under the mouse."""
        n = self.N
        live = fx.tint("listen", 0)[1] if self.still else fx.tint("listen", now)[1]
        fill = (tuple(round(c * 0.8) for c in live) if risen else live) if on else (DEEP if risen else (255, 255, 255))
        own = live if fx.tone.chosen() else CLAY
        line = fill if on or risen else own
        W, H = self.w * n, self.h * n
        im = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(im)
        pad = round(1.5 * self.k * n) + press
        d.rounded_rectangle((pad, pad, W - pad, H - pad), (H - 2 * pad) // 2, fill=(*fill, 255),
                            outline=(*line, 255 if on or risen else edge), width=round(1.3 * self.k * n))
        cx, cy, r = self.middle()
        bright = on or risen
        creature(d, cx, cy - press, r / 12, WHITE if bright else (*own, 255), fill, on, now, self.warm, self.seen, self.still)
        d.text((cx + r + round(6 * self.k * n) + (0 if on else (self.w - round(self.W * self.k)) * n // 2), H / 2), "ClaudeDive" if not on else lang.say("Ακούω", "Listening"),
               fill=WHITE if bright else (45, 42, 40, 255), font=self.font, anchor="lm")
        if on:
            dots(d, W - 18 * self.k * n, cy, self.k * n, self.seen, now, self.still, WHITE)
        return im

    def risen(self, on: bool, look: list, now: float) -> Image.Image:
        """Under the mouse the other colour rises from the bottom, with a soft wave on top; it sinks when the mouse leaves."""
        im = self.side(on, False, *look)
        if self.rise <= 0:
            return im
        W, H = im.size
        y = H - fx.glide(self.rise) * (H * 1.16)
        swing = H * 0.08 * math.sin(math.pi * self.rise)
        top = [(x, y + swing * math.sin(x / W * 7 + now * 6)) for x in range(0, W + 8, 8)]
        mask = Image.new("L", im.size)
        ImageDraw.Draw(mask).polygon([*top, (W, H), (0, H)], fill=255)
        im.paste(self.side(on, True, *look), (0, 0), mask)
        return im

    def middle(self) -> tuple[int, int, int]:
        n = self.N
        return self.h * n // 2 + round(4 * self.k * n), self.h * n // 2, round(10.5 * self.k * n)

    def dot(self) -> tuple[int, int] | None:
        """Where the creature is on the screen: the drop flies out of the creature and back into it."""
        cx, cy, _ = self.middle()
        return (self.at[0] + cx // self.N, self.at[1] + cy // self.N) if self.at else None

    def paint(self, on: bool, over: bool) -> None:
        n, now = self.N, time.time()
        dt, self.then = min(0.05, now - self.then), now
        self.seen += (self.level - self.seen) * 0.35
        self.level *= 0.9
        if self.still:
            self.flood, self.warm, self.rise = float(on), float(over), float(over)
        else:
            self.flood = min(1, max(0, self.flood + (dt if on else -dt) / 0.36))
            self.rise = min(1, max(0, self.rise + (dt if over else -dt) / 0.42))
            self.warm += (over - self.warm) * min(1, dt * 14)
        state = (tuple(fx.tone.chosen()), round(self.flood, 3), round(self.warm, 2), now - self.down < 0.12, round(self.seen, 2),
                 round(now * 30) if (on or over or self.rise) and not self.still else now % 4.3 < 0.13 and not self.still)
        if state == self.drawn:
            return
        self.drawn = state
        look = [round(150 + 105 * self.warm), self.N if state[2] else 0, now]
        if 0 < self.flood < 1:  # the colour runs out of the creature over the whole button, and back into it
            im, mask = self.risen(False, look, now), Image.new("L", (self.w * n, self.h * n))
            cx, cy, _ = self.middle()
            far = fx.glide(self.flood) * math.hypot(self.w * n - cx, cy)
            ImageDraw.Draw(mask).ellipse((cx - far, cy - far, cx + far, cy + far), fill=255)
            im.paste(self.risen(True, look, now), (0, 0), mask)
        else:
            im = self.risen(self.flood == 1, look, now)
        px = np.asarray(im.resize((self.w, self.h), Image.Resampling.LANCZOS), np.float32) / 255
        self.px = px[..., :3] * px[..., 3:], px[..., 3]

    def place(self, on: bool = False) -> None:
        """In the Claude window; while it listens and that window cannot be seen (a full screen film), at the top of the monitor in use."""
        self.home()
        if self.at or not on:
            self.away = None
            return
        if not self.away:
            h = u.GetForegroundWindow()
            if (k := (u.GetDpiForWindow(ctypes.c_void_p(h)) or 96) / 96 * look.ZOOM) != self.k:
                self.build(k)
            a = w.RECT()
            u.GetWindowRect(ctypes.c_void_p(h), ctypes.byref(a))
            x, y = (a.left + a.right) // 2, (a.top + a.bottom) // 2
            left, top, wide = next(((m[0], m[1], m[2] - m[0]) for m in monitors.areas() if m[0] <= x < m[2] and m[1] <= y < m[3]), (0, 0, u.GetSystemMetrics(0)))
            self.away = left + (wide - self.w) // 2, top + round(12 * self.k)
        self.at = self.away

    def home(self) -> None:
        """Left of the window's own buttons and of Share, as long as that spot of the Claude window can be seen."""
        h, self.at = u.GetForegroundWindow(), None
        front = bool(h) and s.exe(h) == "claude"
        if front and self.wide(h):
            self.claude = h
        elif not (self.claude and u.IsWindowVisible(ctypes.c_void_p(self.claude))):
            self.claude = 0
            if time.time() > self.search:
                self.search = time.time() + 2
                self.claude = next((x for x in s.windows() if s.exe(x) == "claude" and self.wide(x)), 0)
        h = self.claude
        if not h or u.IsIconic(ctypes.c_void_p(h)):
            return
        if (k := u.GetDpiForWindow(ctypes.c_void_p(h)) / 96 * look.ZOOM) != self.k:
            self.build(k)
        left, top, right, _ = self.frame(h)
        if right - left > 800 * self.k:
            x, y = right - round(300 * self.k) - self.w, top + round(7 * self.k)
            if front or not self.covered(h, x, y):
                self.at = x, y

    @staticmethod
    def frame(h: int) -> tuple[int, int, int, int]:
        r = w.RECT()
        ctypes.windll.dwmapi.DwmGetWindowAttribute(ctypes.c_void_p(h), 9, ctypes.byref(r), ctypes.sizeof(r))
        return r.left, r.top, r.right, r.bottom

    def wide(self, h: int) -> bool:
        left, _, right, _ = self.frame(h)
        return right - left > 800 * u.GetDpiForWindow(ctypes.c_void_p(h)) / 96

    def covered(self, h: int, x: int, y: int) -> bool:
        """True when another window lies over the place of the button."""
        u.GetWindow.restype = ctypes.c_void_p
        cloaked = w.DWORD()
        while h := u.GetWindow(ctypes.c_void_p(h), 3):  # every window above it
            if not u.IsWindowVisible(ctypes.c_void_p(h)) or u.GetWindowLongW(ctypes.c_void_p(h), -20) & 0x20 or s.title(h) == "screen-copilot":
                continue
            ctypes.windll.dwmapi.DwmGetWindowAttribute(ctypes.c_void_p(h), 14, ctypes.byref(cloaked), 4)
            left, top, right, bottom = self.frame(h)
            if not cloaked.value and left < x + self.w and right > x and top < y + self.h and bottom > y:
                return True
        return False

    def step(self, on: bool) -> bool:
        now, hit = time.time(), False
        if now > self.look_at:
            self.look_at = now + 0.12
            self.place(on)
        msg = w.MSG()
        while u.PeekMessageW(ctypes.byref(msg), self.layer.win, 0, 0, 1):
            if msg.message in (0x0201, 0x0203):  # the second press of a quick pair comes as a double click
                hit, self.down = True, now
            elif msg.message == 0x0205:
                self.quit = True
            elif msg.message == 0x233:  # files were dropped on it
                self.files = __import__("given").names(msg.wParam)
            u.DispatchMessageW(ctypes.byref(msg))
        if not self.at:
            if self.layer.shown:
                u.ShowWindow(self.layer.win, 0)
                self.layer.shown, self.drawn = False, None
            return hit
        p = w.POINT()
        u.GetCursorPos(ctypes.byref(p))
        over = 0 <= p.x - self.at[0] < self.w and 0 <= p.y - self.at[1] < self.h
        if over:
            u.SetCursor(self.hand)
        before, spot = self.drawn, self.spot
        self.paint(on, over)
        if self.drawn != before or spot != self.at or not self.layer.shown:
            self.layer.put(*self.px, *self.at)
            self.spot = self.at
        return hit
