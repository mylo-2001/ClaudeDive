"""What the person sees on the live screen: the companion next to the cursor and the drawn marks.

Both are see-through windows that let clicks pass and never take the keyboard. Started by screen.py:
  fx.py companion [X Y]     reads JSON lines from stdin: {"say": "...", "mood": "work|done|listen|yours|stop"}, {"click": [x, y]},
                            {"level": 0-1}, {"home": [x, y]}; X Y / home: the point it flies out of and goes back to
  fx.py marks FILE          {"marks": [...], "for": seconds}; the file is removed once the marks are visible
"""
from __future__ import annotations

import ctypes
import json
import math
import os
import sys
import tempfile
import threading
import time
from ctypes import wintypes as w
from pathlib import Path

import numpy as np

import tone
from PIL import Image, ImageDraw, ImageFont

if os.name == "nt":
    u, g = ctypes.windll.user32, ctypes.windll.gdi32
    u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
CLEAR = Path(tempfile.gettempdir()) / "screen-copilot" / "clear"
INK, WHITE = (255, 59, 48), (255, 255, 255)
FONT = "seguisb.ttf"
MOOD = {  # light and deep colour of the drop
    "work": ((255, 190, 92), (240, 78, 60)), "done": ((150, 235, 170), (22, 140, 96)),
    "listen": ((165, 240, 232), (28, 122, 168)), "yours": ((178, 205, 255), (72, 96, 214)), "stop": ((205, 208, 214), (110, 115, 128)),
}


# the colours it goes through, slowly, while it listens and while it works: light and deep; white words stay readable on every deep one
LISTEN = [((165, 240, 232), (28, 122, 168)), ((206, 190, 255), (107, 79, 208)), ((255, 186, 222), (176, 58, 134)), ((255, 205, 160), (184, 74, 30)), ((176, 240, 190), (20, 122, 82))]
WORK = [((255, 190, 92), (240, 78, 60)), ((255, 214, 120), (226, 96, 20)), ((255, 170, 200), (214, 52, 110))]


def tint(mood: str, now: float, pace: float = 6.0) -> tuple:
    """The two colours of this moment."""
    row = tone.pairs() or {"listen": LISTEN, "work": WORK}.get(mood)
    if not row:
        return MOOD[mood]
    if len(row) == 1:
        return row[0]
    at = now / pace
    k = min(1.0, (at % 1) * 2.5)  # changes in the first part, then rests
    k = k * k * (3 - 2 * k)
    a, b = row[int(at - 1) % len(row)], row[int(at) % len(row)]
    return tuple(tuple(round(x + (y - x) * k) for x, y in zip(p, q)) for p, q in zip(a, b))


def calm() -> bool:
    """True when Windows is set to show no animations."""
    on = w.BOOL(True)
    u.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)
    return not on.value


def screen() -> tuple[int, int, int, int]:
    return tuple(u.GetSystemMetrics(i) for i in (76, 77, 78, 79))


def monitor(x: float, y: float) -> tuple[int, int, int, int]:
    """The whole monitor that holds this point."""
    info = (w.DWORD * 10)(40)
    u.MonitorFromPoint.restype = ctypes.c_void_p
    u.GetMonitorInfoW(ctypes.c_void_p(u.MonitorFromPoint(w.POINT(int(x), int(y)), 2)), info)
    return tuple(ctypes.c_long(v).value for v in info[1:5])


def cursor() -> w.POINT:
    p = w.POINT()
    u.GetCursorPos(ctypes.byref(p))
    return p


TERM = sys.platform.startswith("linux") or os.environ.get("CLAUDEDIVE_MATERIAL") == "terminal"  # on Linux it is made of a terminal, see term.py
GLASS = sys.platform == "darwin"  # on a Mac what is drawn is glass: the colour behind it shows, and light runs along its edge


def rim(d: np.ndarray, across: np.ndarray, down: np.ndarray, wide: float) -> np.ndarray:
    """The light on the edge of glass, 0-1: strong at the upper left, weaker at the lower right, and a broad soft shine under the upper edge. d: distance to the edge, negative inside."""
    way = np.clip((-across - down) / 1.4, -1, 1)
    thin = np.clip(1.3 - np.abs(d + 1.1), 0, 1) * (.28 + .67 * np.clip(way, 0, 1) + .45 * np.clip(-way, 0, 1))
    return np.maximum(thin, np.exp(-np.maximum(-d, 0) / wide) * np.clip(-down, 0, 1) * .42 * (d < 0))


def ease(t: float) -> float:
    return 1 - (1 - min(1, max(0, t))) ** 3


def glide(t: float) -> float:
    """Soft start, long soft landing: the curve cubic-bezier(0.4, 0, 0.2, 1)."""
    t, lo, hi = min(1, max(0, t)), 0.0, 1.0
    for _ in range(14):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if 1.2 * m * (1 - m) ** 2 + 0.6 * m * m * (1 - m) + m ** 3 < t else (lo, m)
    return 1.0 if t >= 1 else 3 * lo * lo * (1 - lo) + lo ** 3


class Layer:
    clicks = False  # True: the owner reads the messages itself, or a click that comes while drawing is lost
    def __init__(self, width: int, height: int):
        self.w, self.h, self.shown = width, height, False
        u.CreateWindowExW.restype = ctypes.c_void_p
        g.CreateCompatibleDC.restype = g.CreateDIBSection.restype = g.SelectObject.restype = ctypes.c_void_p
        # layered, clicks pass through, not in the taskbar, never active, always on top
        self.win = ctypes.c_void_p(u.CreateWindowExW(0x80000 | 0x20 | 0x80 | 0x8000000 | 0x8, "STATIC", "screen-copilot",
                                                     ctypes.c_uint32(0x80000000), 0, 0, width, height,
                                                     None, None, None, None))
        self.dc = ctypes.c_void_p(g.CreateCompatibleDC(None))
        head = (ctypes.c_uint32 * 10)(40, width, (-height) & 0xFFFFFFFF, 1 | 32 << 16, 0, 0, 0, 0, 0, 0)
        self.bits = ctypes.c_void_p()
        self.map = ctypes.c_void_p(g.CreateDIBSection(self.dc, head, 0, ctypes.byref(self.bits), None, 0))
        self.first = ctypes.c_void_p(g.SelectObject(self.dc, self.map))

    def close(self) -> None:
        """The window and its picture; without this every card would keep its memory until the program ends."""
        if self.bits:
            u.DestroyWindow(self.win)
            g.SelectObject(self.dc, self.first)
            g.DeleteObject(self.map)
            g.DeleteDC(self.dc)
            self.bits, self.shown = None, False

    def put(self, rgb: np.ndarray, alpha: np.ndarray, x: int, y: int, opacity: float = 1.0) -> None:
        """rgb already multiplied by alpha, both 0-1."""
        out = np.empty((self.h, self.w, 4), np.uint8)
        out[..., :3] = np.clip(rgb[..., ::-1] * 255, 0, 255)
        out[..., 3] = np.clip(alpha * 255, 0, 255)
        self.raw(out.tobytes(), x, y, opacity)

    @staticmethod
    def small(im, wide: int, high: int) -> bytes:
        """A picture drawn at twice the size (or any whole number), for raw(). Only the part that holds something is worked on: around the creature nearly all is empty."""
        n = im.width // wide
        out, box = np.zeros((high, wide, 4), np.uint8), im.getbbox()
        if box:
            a, b, c, d = box[0] // n, box[1] // n, -(-box[2] // n), -(-box[3] // n)
            part = im.crop((a * n, b * n, c * n, d * n)).convert("RGBa").reduce(n)
            out[b:d, a:c] = np.frombuffer(part.tobytes("raw", "BGRa"), np.uint8).reshape(d - b, c - a, 4)
        return out.tobytes()

    def raw(self, out: bytes, x: int, y: int, opacity: float = 1.0) -> None:
        """A finished picture: blue, green, red, alpha, one byte each."""
        if not self.bits:
            return
        ctypes.memmove(self.bits, out, len(out))
        blend = ctypes.c_uint32(1 << 24 | int(255 * min(1, max(0, opacity))) << 16)
        u.UpdateLayeredWindow(self.win, None, ctypes.byref(w.POINT(x, y)), ctypes.byref(w.SIZE(self.w, self.h)), self.dc,
                              ctypes.byref(w.POINT(0, 0)), 0, ctypes.byref(blend), 2)
        if not self.shown:
            u.ShowWindow(self.win, 4)
            self.shown = True
        msg = w.MSG()
        while not self.clicks and u.PeekMessageW(ctypes.byref(msg), self.win, 0, 0, 1):  # only ours: a text field may live in this thread too
            u.DispatchMessageW(ctypes.byref(msg))


if os.name != "nt":
    from veil import FONT, Layer, calm, cursor, monitor, screen  # noqa: F811 - the same things for X11 and the Mac
if TERM:
    import term
    FONT = term.mono()
    term.dress(1 if os.name == "nt" else __import__("veil").scale())


# ---------- companion ----------
class Companion:
    W, H, CX, CY = 680, 240, 140, 80  # window size and where the cursor sits in it (70 lower when the drop hangs above it)

    FLY, REST = 0.46, 2.2  # seconds of a flight; seconds until the label folds away while it only listens

    def __init__(self, home: tuple[float, float] | None = None):
        self.home, self.lean, self.folded = home, (0.0, 0.0), False
        self.layer = Layer(self.W, self.H)
        self.yy, self.xx = np.mgrid[0:self.H, 0:self.W].astype(np.float32) + 0.5
        self.font = ImageFont.truetype(__import__("term").mono() if TERM else FONT, 17 if TERM else 19)
        self.say, self.mood, self.texts = "", "work", {}
        self.old, self.changed, self.clicks, self.over = "", 0.0, [], False
        self.still, self.level, self.seen = calm(), 0.0, 0.0

    def listen(self) -> None:
        for line in sys.stdin:
            try:
                m = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "say" in m and m["say"] != self.say:
                self.old, self.say, self.changed = "" if self.folded else self.say, m["say"], time.time()
            self.mood = m.get("mood", self.mood)
            if "home" in m:
                self.home = tuple(m["home"])
            if "level" in m:
                self.level = float(m["level"])
            if "click" in m:
                self.clicks.append((time.time(), *m["click"]))
        self.over = True

    def text(self, s: str) -> np.ndarray:
        if s not in self.texts:
            t = s
            while self.font.getlength(t) > 330:
                t = t[:-2].rstrip("… ") + "…"
            im = Image.new("L", (int(self.font.getlength(t)) + 4, 30))
            ImageDraw.Draw(im).text((1, 14), t, fill=255, font=self.font, anchor="lm") if TERM else ImageDraw.Draw(im).text((1, 1), t, fill=255, font=self.font)
            self.texts[s] = np.asarray(im, np.float32) / 255
        return self.texts[s]

    def over_(self, rgb, a, color, cover) -> None:
        c = np.clip(cover, 0, 1)
        rgb *= (1 - c)[..., None]
        rgb += c[..., None] * (np.asarray(color, np.float32) / 255)
        a *= 1 - c
        a += c

    def frame(self, t: float, drop, grow: float, width: float, mood, squash: float, cur, flip: int):
        """drop: centre of the drop in the window. grow: 0 hidden, 1 full. width: of the pill."""
        full, full_a = np.zeros((self.H, self.W, 3), np.float32), np.zeros((self.H, self.W), np.float32)

        def piece(x0, y0, x1, y1):
            """Only the part of the window that is touched, so a frame takes a few milliseconds."""
            cut = (slice(max(0, int(y0)), max(0, int(y1))), slice(max(0, int(x0)), max(0, int(x1))))
            return full[cut], full_a[cut], self.xx[cut], self.yy[cut], cut
        hh = 19 * grow
        if width > 2 and grow > 0.3:  # pill, growing out of the drop
            x1 = drop[0] + flip * 10
            mid = x1 + flip * width / 2
            rgb, a, xx, yy, cut = piece(mid - width / 2 - 26, drop[1] - 44, mid + width / 2 + 26, drop[1] + 52)
            dy = yy - drop[1]
            qx = np.abs(xx - mid) - (width / 2 - hh)
            qy = np.abs(dy)
            d = np.hypot(np.maximum(qx, 0), qy) - hh
            if TERM:  # a plate with small corners
                px, py = np.abs(xx - mid) - width / 2 + 5, qy - hh + 5
                d = np.hypot(np.maximum(px, 0), np.maximum(py, 0)) + np.minimum(np.maximum(px, py), 0) - 5
            self.over_(rgb, a, (0, 0, 0), np.exp(-np.maximum(np.hypot(np.maximum(qx, 0), dy - 5) - hh, 0)
                                                 / 7) * 0.22 * (d > -1))
            inside = np.clip(0.5 - d, 0, 1)
            self.over_(rgb, a, __import__("look").BUBBLE, inside * (0.6 if GLASS else 0.9))
            if GLASS:
                self.over_(rgb, a, WHITE, rim(d, np.where(np.abs(qx) > 0, np.sign(xx - mid) * np.clip(qx / hh, 0, 1), 0), np.clip(dy / hh, -1, 1), 7) * inside)
            if TERM:
                self.over_(rgb, a, (13, 20, 22), inside)
                self.over_(rgb, a, mood[1], np.clip(1.3 - np.abs(d + 1), 0, 1) * 0.95)
                blink = drop[0] + flip * (width - 1)  # the block at the end of the words
                if self.still or t % 1.1 < 0.6:
                    self.over_(rgb, a, (94, 214, 190), (np.abs(xx - blink) < 4) * (np.abs(dy) < 8) * inside)
            else:
                self.over_(rgb, a, WHITE, np.clip(1 - np.abs(d + 0.8), 0, 1) * 0.22 * np.clip(1 - dy / hh, 0.2, 1))
            k = 1.0 if self.still else min(1, (time.time() - self.changed) / 0.28)
            for s, o, rise in ((self.old, 1 - k * 2, -7 * k), (self.say, k * 2 - 1 if self.old else k, 7 * (1 - ease(k)))):
                if s and o > 0:
                    im = self.text(s)
                    tx = int(drop[0] + 36) if flip > 0 else int(drop[0] - 36 - im.shape[1])
                    ty = int(drop[1] - 14 + rise)
                    sl = (slice(max(0, ty), ty + im.shape[0]), slice(max(0, tx), tx + im.shape[1]))
                    if tx >= 0 and ty >= 0 and tx + im.shape[1] <= self.W and ty + im.shape[0] <= self.H:
                        cover = np.zeros_like(full_a)
                        cover[sl] = im * o
                        self.over_(rgb, a, WHITE, cover[cut] * inside)
        # the drop: a soft shape that breathes
        rgb, a, xx, yy, _ = piece(drop[0] - 62, drop[1] - 62, drop[0] + 62, drop[1] + 62)
        dx, dy = xx - drop[0], yy - drop[1]
        turn, pull = self.lean  # liquid: longer along its way, thinner across
        ca, sa = math.cos(turn), math.sin(turn)
        along, across = (dx * ca + dy * sa) / (1 + pull), (dy * ca - dx * sa) * (1 + pull * 0.6)
        ex, ey = along * ca - across * sa, along * sa + across * ca
        th, r = np.arctan2(ey, ex), np.hypot(ex / (1 + squash), ey / (1 - squash))
        s = 0.0 if self.still else t
        edge = 24 * grow * (1 + 0.055 * np.sin(3 * th + s * 1.7) + 0.04 * np.sin(5 * th - s * 2.3)
                            + 0.03 * math.sin(s * 3.1)
                            + (0.16 * self.seen if self.mood == "listen" else 0))
        d = r - edge
        self.over_(rgb, a, mood[1], np.exp(-np.maximum(d, 0) / 8) * 0.28 * grow)
        # currents: three soft pools of the light colour drift in the deep one, each on its own small loop
        mix = np.ones_like(dx)
        for i, (far, pace, size) in enumerate(((11, 2.4, 200), (9, -1.7, 130), (13, 1.1, 90))):
            px, py = far * math.cos(s * pace + i * 2.1), far * math.sin(s * pace * 0.8 + i * 2.1)
            mix *= 1 - (0.5 + 0.35 * math.sin(s * pace + i)) * np.exp(-((dx - px) ** 2 + (dy - py) ** 2) / size)
        mix = np.clip(mix * (0.8 + dy / 120), 0, 1)[..., None]
        col = np.asarray(mood[0], np.float32) * (1 - mix) + np.asarray(mood[1], np.float32) * mix
        c = np.clip(0.5 - d, 0, 1)
        if GLASS:  # clear in the middle, full of colour towards its edge, as a real drop
            c = c * (0.62 + 0.38 * np.exp(-np.maximum(-d, 0) / 9))
        rgb *= (1 - c)[..., None]
        rgb += c[..., None] * col / 255
        a *= 1 - c
        a += c
        self.over_(rgb, a, WHITE, c * np.exp(-((dx + 8) ** 2 + (dy + 10) ** 2) / 60) * 0.55)  # wet highlight
        if GLASS:
            whole = np.clip(0.5 - d, 0, 1)
            self.over_(rgb, a, WHITE, rim(d, dx / 24, dy / 24, 6) * whole)
            self.over_(rgb, a, WHITE, whole * np.exp(-((dx - 9) ** 2 + (dy - 12) ** 2) / 34) * 0.42)  # the light it gathers on the far side
        if TERM:
            __import__("term").drop(rgb, a, c, s, (np.abs(dx) < 14) & (np.abs(dy) < (13 if self.mood == "listen" else 8)))
            self.over_(rgb, a, mood[1], np.clip(1.2 - np.abs(d + 1), 0, 1) * 0.9 * (grow > 0.3))
        for i, off in enumerate((-7, 0, 7)):  # three dots; they stretch with the voice or with the work
            tall = 0.4
            if self.mood == "listen":  # the bars follow the voice
                tall += 11 * self.seen * (1 if i == 1 else 0.6 + 0.3 * math.sin(s * 9 + i))
            elif self.mood == "work" and not self.still:
                tall += 6 * max(0, math.sin(s * 6 - i * 0.9))
            q = np.hypot(dx - off, np.maximum(np.abs(dy) - tall, 0)) - 2.1
            self.over_(rgb, a, WHITE if TERM else (40, 18, 16), np.clip(0.5 - q, 0, 1) * (0.95 if TERM else 0.85) * (grow > 0.8))
        for born, x, y in list(self.clicks):  # ring where the click landed
            k = (time.time() - born) / 0.55
            if k > 1:
                self.clicks.remove((born, x, y))
                continue
            if self.still:
                k = 0.5
            rx, ry = x - cur[0], y - cur[1]
            if not (-46 < rx < self.W + 46 and -46 < ry < self.H + 46):
                continue
            rgb, a, xx, yy, _ = piece(rx - 46, ry - 46, rx + 46, ry + 46)
            rr = np.hypot(xx - rx, yy - ry)
            for lag, thick in ((0, 3.2), (0.22, 1.8)):
                kk = min(1, max(0, (k - lag) / (1 - lag)))
                if kk > 0:
                    ring = np.clip(thick * (1 - kk * 0.6) / 2 + 0.7 - np.abs(rr - (7 + 34 * ease(kk))), 0, 1)
                    self.over_(rgb, a, mood[1], ring * (1 - kk) ** 0.7)
        return full, full_a

    def loop(self) -> None:
        threading.Thread(target=self.listen, daemon=True).start()
        side, slide, up = 0, 0.0, 0.0  # side: of the label, 1 right; slide and up: the same, moving softly
        born = last = time.time()
        pos = vel = None
        width, speed, end = 0.0, 0.0, None
        start = self.home if self.home and not self.still else None
        mood = [np.asarray(c, float) for c in MOOD["work"]]
        while True:
            now = time.time()
            dt, last = min(0.05, now - last), now
            p = cursor()
            _, _, right, low = monitor(p.x, p.y)
            to = -1 if p.x > right - (400 if side < 0 else 440) - 60 * (side < 0) else 1  # it goes back later than it came, or it would tremble on the line
            above = p.y > low - (130 if up > 0.5 else 90)
            if not side:
                side, slide, up = to, float(to), float(above)
            elif side != to and (self.still or width < 8):  # first the label folds, then it opens on the other side
                side = to
            flip, soft = side, 1.0 if self.still else min(1, dt * 14)
            slide, up = slide + (to - slide) * soft, up + (above - up) * soft
            goal = (p.x + slide * 38, p.y + 44 - 88 * up)
            if pos is None:
                pos, vel = [float(p.x), float(p.y)], [0.0, 0.0]
            for i in (0, 1):  # spring that trails the cursor a little
                if self.still:
                    pos[i] = goal[i]
                else:
                    vel[i] += ((goal[i] - pos[i]) * 190 - vel[i] * 23) * dt
                    pos[i] += vel[i] * dt
                    pos[i] = min(max(pos[i], goal[i] - 60), goal[i] + 60)
            if self.over and end is None:
                end = now + (1.2 if self.home else 1.1)
            out = 1.0 if end is None else min(1, max(0, (end - now) / 0.3))
            fly = None  # out of the button at the start, back into it at the end
            if start and now - born < self.FLY:
                k = glide((now - born) / self.FLY)
                fly, a, b = k, start, goal
            elif end and self.home and not self.still and end - now < self.FLY:
                k = glide(1 - (end - now) / self.FLY)
                fly, a, b, out = k, leave, self.home, min(1, max(0, (end - now) / 0.12))
            else:
                leave = tuple(pos)
            if fly is not None:
                lift = 0.16 * math.dist(a, b) * math.sin(math.pi * fly)
                new = [a[0] + (b[0] - a[0]) * fly, a[1] + (b[1] - a[1]) * fly + lift]
                vel = [max(-900, min(900, (n - o) / max(dt, 0.005))) for n, o in zip(new, pos)]
                pos = new
            pull = 0 if self.still else min(0.34, max(0, math.hypot(*vel) - 60) / 2400)
            self.lean = (math.atan2(vel[1], vel[0]), self.lean[1] + (pull - self.lean[1]) * min(1, dt * 22))
            quiet = self.mood == "listen" and now - self.changed > self.REST
            want = (self.text(self.say).shape[1] + 50) if self.say and not quiet and fly is None and out == 1 and side == to else 0
            if born > now - 0.25:
                want = 0
            if self.still:
                width = want
            else:
                speed += ((want - width) * 260 - speed * 26) * dt
                width = max(0, width + speed * dt)
            self.folded = width < 4
            for i in (0, 1):
                mood[i] += (np.asarray((tint(self.mood, 0) if self.still else tint(self.mood, now))[i]) - mood[i]) * min(1, dt * 9)
            self.seen += (self.level - self.seen) * min(1, dt * (30 if self.level > self.seen else 8))
            since = min((now - c[0] for c in self.clicks), default=9)
            squash = 0 if self.still or since > 0.5 else 0.16 * math.exp(-since * 7) * math.cos(since * 24)
            grow = (1 if self.still else ease((now - born) / 0.35 + 0.3 * bool(start))) * out
            cx = self.CX if flip > 0 else self.W - self.CX
            cy = self.CY + round(70 * up)
            left, top = p.x - cx, p.y - cy
            if fly is not None:  # the window travels with the drop
                left, top = int(pos[0]) - cx, int(pos[1]) - cy
            rgb, a = self.frame(now - born, (pos[0] - left, pos[1] - top), max(0.01, grow), width, mood, squash,
                                (left, top), flip)
            self.layer.put(rgb, a, left, top, out)
            if end is not None and now > end:
                return
            time.sleep(max(0.001, 1 / 60 - (time.time() - now)))


# ---------- marks ----------
def wrap(text: str, font) -> str:
    if "\n" in text:
        return "\n".join(wrap(t, font) for t in text.split("\n"))
    lines, line = [], ""
    for word in text.split():
        if line and font.getlength(f"{line} {word}") > 420:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return "\n".join([*lines, line])


def plan(marks: list[dict]) -> tuple[list[dict], tuple[int, int, int, int]]:
    """Adds the place of every label and returns the part of the screen that is drawn on."""
    ox, oy, sw, sh = screen()
    font, boxes = ImageFont.truetype(FONT, 22), []
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    for m in marks:
        q = m["at"]
        if m["kind"] in ("box", "circle"):
            out = 14 if m["kind"] == "box" else 34 + int(q[2] * 0.08)
            boxes.append((q[0] - out, q[1] - out, q[0] + q[2] + out, q[1] + q[3] + out))
            lx, ly = q[0] - 8, q[1] + q[3] + (16 if m["kind"] == "box" else 34)
        elif m["kind"] == "image":
            with Image.open(m["file"]) as im:
                m["size"] = (int(q[2]), max(1, round(im.height * q[2] / im.width)))
            boxes.append((q[0] - 2, q[1] - 2, q[0] + m["size"][0] + 2, q[1] + m["size"][1] + 2))
            lx, ly = q[0], q[1] + m["size"][1] + 10
        else:
            lx, ly = q[0], q[1]
            if m["kind"] == "arrow":
                boxes.append((min(q[0], q[2]) - 40, min(q[1], q[3]) - 40, max(q[0], q[2]) + 40, max(q[1], q[3]) + 40))
        if m.get("text"):
            m["text"] = wrap(m["text"], font)
            _, _, tw, th = probe.multiline_textbbox((0, 0), m["text"], font)
            tw, th = int(tw) + 28, int(th) + 20
            m["label"] = (max(ox + 4, min(lx, ox + sw - tw - 6)), max(oy + 4, min(ly, oy + sh - th - 6)), tw, th)
            x, y = m["label"][:2]
            boxes.append((x - 4, y - 4, x + tw + 4, y + th + 16))
    x1, y1 = max(ox, min(b[0] for b in boxes)), max(oy, min(b[1] for b in boxes))
    x2, y2 = min(ox + sw, max(b[2] for b in boxes)), min(oy + sh, max(b[3] for b in boxes))
    return marks, (int(x1), int(y1), max(8, int(x2 - x1)), max(8, int(y2 - y1)))


def outline(x: float, y: float, bw: float, bh: float, r: float = 9) -> list[tuple[float, float]]:
    pts = []
    for cx, cy, start in ((x + bw - r, y + r, -90), (x + bw - r, y + bh - r, 0), (x + r, y + bh - r, 90), (x + r, y + r, 180)):
        pts += [(cx + r * math.cos(math.radians(start + i * 15)), cy + r * math.sin(math.radians(start + i * 15)))
                for i in range(7)]
    return [*pts, pts[0]]


def loop(x: float, y: float, w: float, h: float) -> list[tuple[float, float]]:
    """A ring as a hand draws it: a little uneven, and the end passes the start."""
    a, b, pts = w / 2 + 14 + w * 0.03, h / 2 + 12, []
    for i in range(121):
        t, away = math.radians(-50 + i * 3.2), 9 * max(0, i - 60) / 60
        c, s = math.cos(t), math.sin(t)  # between an ellipse and a rounded box, so long rows fit in it
        wave = 2.5 * math.sin(2.3 * t + 1)
        pts.append((x + w / 2 + (a + wave + away) * math.copysign(abs(c) ** 0.6, c),
                    y + h / 2 + (b + wave + away) * math.copysign(abs(s) ** 0.6, s)))
    return pts


def part(pts: list[tuple[float, float]], k: float) -> list[tuple[float, float]]:
    """The first k (0-1) of a line."""
    left = k * sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        n = math.dist(a, b)
        if n >= left:
            f = left / n if n else 0
            return [*out, (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)]
        out.append(b)
        left -= n
    return out


def paint(marks: list[dict], area, k: float) -> Image.Image:
    """k: 0 nothing, 1 complete. Twice the size, then reduced, for smooth edges."""
    ax, ay, aw, ah = area
    im = Image.new("RGBA", (aw * 2, ah * 2))
    d = ImageDraw.Draw(im)
    z = lambda pts: [((x - ax) * 2, (y - ay) * 2) for x, y in pts]

    def stroke(pts, col, width):
        pts = z(pts)
        d.line(pts, fill=(*col, 255), width=width * 2, joint="curve")
        for x, y in (pts[0], pts[-1]):
            d.ellipse((x - width, y - width, x + width, y + width), fill=(*col, 255))
    line, label = ease(k / 0.75), ease((k - 0.35) / 0.65)
    for m in marks:
        q = m["at"]
        if m["kind"] == "image":
            with Image.open(m["file"]) as src:
                pic = src.convert("RGBA").resize((m["size"][0] * 2, m["size"][1] * 2))
            pic.putalpha(pic.getchannel("A").point(lambda v, o=line * m.get("opacity", 1): int(v * o)))
            im.alpha_composite(pic, (int(q[0] - ax) * 2, int(q[1] - ay) * 2))
        elif m["kind"] in ("box", "circle") and line > 0:
            pts = part(loop(*q) if m["kind"] == "circle" else outline(q[0] - 7, q[1] - 7, q[2] + 14, q[3] + 14), line)
            stroke(pts, WHITE, 8)
            stroke(pts, INK, 4)
        elif m["kind"] == "arrow" and line > 0.02:
            (x1, y1), (x2, y2) = q[:2], q[2:]
            n = math.dist((x1, y1), (x2, y2)) or 1
            nx, ny = (y1 - y2) / n, (x2 - x1) / n
            bend = min(46, n * 0.14)
            c = ((x1 + x2) / 2 + nx * bend, (y1 + y2) / 2 + ny * bend)
            curve = [((1 - t) ** 2 * x1 + 2 * t * (1 - t) * c[0] + t * t * x2,
                      (1 - t) ** 2 * y1 + 2 * t * (1 - t) * c[1] + t * t * y2) for t in (i / 40 for i in range(41))]
            pts = part(curve, line)
            tx, ty = pts[-1]
            bx, by = pts[-2] if math.dist(pts[-2], pts[-1]) > 1 else pts[-3] if len(pts) > 2 else (x1, y1)
            a = math.atan2(ty - by, tx - bx)
            head = [[(tx, ty), (tx - 24 * math.cos(a + s), ty - 24 * math.sin(a + s))] for s in (0.55, -0.55)]
            for col, width in ((WHITE, 9), (INK, 5)):
                stroke(pts, col, width)
                for h in head:
                    stroke(h, col, width)
        if m.get("label") and label > 0:
            x, y, tw, th = m["label"]
            y += 10 * (1 - label)
            (x1, y1), (x2, y2) = z([(x, y), (x + tw, y + th)])
            o = int(255 * label)
            d.rounded_rectangle((x1, y1, x2, y2), 24, fill=(30, 30, 34, int(o * 0.95)), outline=(255, 255, 255, o // 3),
                                width=2)
            d.multiline_text((x1 + 28, y1 + 14), m["text"], fill=(255, 255, 255, o), font=ImageFont.truetype(FONT, 44))
    return im.resize((aw, ah), Image.Resampling.BOX)


def show_marks(file: str) -> None:
    data = json.loads(Path(file).read_text(encoding="utf-8"))
    marks, area = plan(data["marks"])
    track = __import__("follow").Follow(marks)
    layer, still = Layer(area[2], area[3]), calm()

    def put(k: float, opacity: float = 1) -> None:
        px = np.asarray(paint(marks, area, k), np.float32) / 255
        layer.put(px[..., :3] * px[..., 3:], px[..., 3], area[0], area[1], opacity)
    put(1 if still else 0.01)
    Path(file).unlink(missing_ok=True)
    born = time.time()
    while not still and (k := (time.time() - born) / 0.7) < 1:
        put(k)
        time.sleep(0.004)
    px = np.asarray(paint(marks, area, 1), np.float32) / 255
    rgb, a = px[..., :3] * px[..., 3:], px[..., 3]
    layer.put(rgb, a, area[0], area[1])
    at, seen = (0, 0), 1.0
    while time.time() - born < data["for"] and not (CLEAR.exists() and CLEAR.stat().st_mtime > born):
        new = track.step()
        if not new:
            break
        moved, at = new[:2] != at, new[:2]
        want = 1.0 if new[2] else 0.0
        turn = want != seen
        seen = want if still else max(want, seen - .2) if want < seen else min(want, seen + .2)
        time.sleep(0.008 if moved or turn else 0.03)
        layer.put(rgb, a, area[0] + at[0], area[1] + at[1], seen)
    track.stop()
    for i in range(0 if still or not seen else 12):
        layer.put(rgb, a, area[0] + at[0], area[1] + at[1], seen * (1 - (i + 1) / 12))
        time.sleep(0.014)
    layer.close()


if __name__ == "__main__":
    if sys.argv[1] == "companion":
        sys.stdin.reconfigure(encoding="utf-8")
        Companion(tuple(map(float, sys.argv[2:4])) if len(sys.argv) > 3 else None).loop()
    else:
        show_marks(sys.argv[2])
