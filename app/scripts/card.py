"""An answer on the screen. A drop flies in and opens into a card, the words come one by one with the drop running ahead of them,
then it flies to the control it talks about and leaves the arrow behind it. Another colour rises through the card like water."""
from __future__ import annotations

import ctypes
import math
import os
import queue
import re
import threading
import time
from ctypes import wintypes as w

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import fx
import term

if os.name == "nt":
    u = ctypes.windll.user32
CLAY, GLOW = (217, 119, 87), (255, 196, 150)
COLORS = {"ασπρο": (250, 249, 245), "λευκο": (250, 249, 245), "white": (250, 249, 245), "μαυρο": (30, 30, 34), "black": (30, 30, 34),
          "σκουρο": (30, 30, 34), "dark": (30, 30, 34), "πρασινο": (60, 196, 106), "green": (60, 196, 106), "μπλε": (38, 110, 214),
          "blue": (38, 110, 214), "γαλαζιο": (150, 216, 250), "κοκκινο": (205, 52, 46), "red": (205, 52, 46), "κιτρινο": (255, 219, 88),
          "yellow": (255, 219, 88), "πορτοκαλι": (217, 119, 87), "orange": (217, 119, 87), "ροζ": (255, 176, 200), "pink": (255, 176, 200),
          "μωβ": (124, 92, 214), "purple": (124, 92, 214), "γκρι": (214, 214, 218), "gray": (214, 214, 218)}


def contrast(a, b) -> float:
    x, y = (sum(n * (((c / 255 + 0.055) / 1.055) ** 2.4 if c > 10 else c / 3295) for n, c in zip((0.2126, 0.7152, 0.0722), d)) + 0.05
            for d in (a, b))
    return max(x, y) / min(x, y)


def ink(bg) -> tuple[int, int, int]:
    """Black or white words, whichever reads better on this colour."""
    return max((255, 255, 255), (28, 27, 26), key=lambda c: contrast(c, bg))


def color(t: str) -> tuple[int, int, int] | None:
    """A colour named in plain() text; Greek endings (πράσινη, κόκκινα) count too."""
    for word in re.findall(r"\w+", t):
        for name, c in COLORS.items():
            if word == name or not name.isascii() and re.fullmatch(name[:-1] + r"(ο|η|α|οσ|εσ|ουσ)", word):
                return c
    return None


def work_area(x: float, y: float) -> tuple[int, int, int, int]:
    class Info(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("all", w.RECT), ("work", w.RECT), ("flags", w.DWORD)]
    i = Info(ctypes.sizeof(Info))
    u.MonitorFromPoint.restype = ctypes.c_void_p
    u.GetMonitorInfoW(ctypes.c_void_p(u.MonitorFromPoint(w.POINT(int(x), int(y)), 2)), ctypes.byref(i))
    return i.work.left, i.work.top, i.work.right, i.work.bottom


if os.name != "nt":
    from veil import work_area  # noqa: F811


class Card:

    def __init__(self, text: str, color=COLORS["ασπρο"], at: tuple | None = None, target: list | None = None,
                 start: tuple | None = None, hold: float = 6, words: tuple | None = None, size: float = 1.0):
        self.PX, self.PY, self.LINE, self.R = (round(n * size) for n in (20, 14, 30, 11))  # padding, a line, radius of the drop
        self.k, self.own = size, words  # words: the colour the person chose for the letters
        self.still, self.hold, self.start, self.target = fx.calm(), hold, start, target
        if fx.TERM and tuple(color) == COLORS["ασπρο"]:
            color = term.BACK  # its paper there is the terminal
        self.now_color, self.next_color, self.turned = color, None, 0.0
        self.gone, self.ready, self.base = threading.Event(), False, None
        self.whole = self.small = None
        self.font = ImageFont.truetype(fx.FONT, round(21 * size))
        self.words, x, y, wide = [], 0.0, 0, 0.0
        space = self.font.getlength(" ")
        for part in text.strip().split("\n"):
            for word in part.split():
                n = self.font.getlength(word)
                if x and x + n > 430 * size:
                    x, y = 0.0, y + 1
                im = Image.new("L", (int(n) + 6, self.LINE + 6))
                ImageDraw.Draw(im).text((1, round(2 * size)), word, fill=255, font=self.font)
                self.words.append((np.asarray(im, np.float32) / 255, x, y, n))
                wide = max(wide, x + n)
                x += n + space
            x, y = 0.0, y + 1
        self.rows = y
        self.cw, self.ch = int(wide) + 2 * self.PX, y * self.LINE + 2 * self.PY
        self.place(at)
        n = len(self.words)
        self.fly = 0.44 if start and not self.still else 0.0
        self.gap = min(0.06, 2.4 / max(1, n))
        self.said = 0 if self.still else self.fly + 0.18 + n * self.gap + 0.2  # when all words are there
        self.lands = self.said + (0.55 if target and not self.still else 0)

    def place(self, at) -> None:
        """Next to the control, never over it; the whole drawing stays on that monitor."""
        if self.target:
            tx, ty, tw, th = self.target
            x1, y1, x2, y2 = work_area(tx + tw / 2, ty + th / 2)
            away = 96
            spots = [(tx + tw + away, ty + th / 2 + 34), (tx - away - self.cw, ty + th / 2 + 34),
                     (tx + tw / 2 - self.cw / 2, ty + th + away), (tx + tw / 2 - self.cw / 2, ty - away - self.ch)]
            fits = [p for p in spots if x1 + 8 <= p[0] <= x2 - 8 - self.cw and y1 + 8 <= p[1] <= y2 - 8 - self.ch]
            self.x, self.y = fits[0] if fits else spots[2]
        else:
            if at is None:  # no window is open: in the middle of the main monitor
                x1, y1, x2, y2 = work_area(0, 0)
                at = (x1 + x2 - self.cw) / 2, y1 + (y2 - y1) / 4
            self.x, self.y = at
            x1, y1, x2, y2 = work_area(self.x + self.cw / 2, self.y)
        self.x = min(max(self.x, x1 + 8), max(x1 + 8, x2 - 8 - self.cw))
        self.y = min(max(self.y, y1 + 8), max(y1 + 8, y2 - 8 - self.ch))
        box = [self.x - 44, self.y - 44, self.x + self.cw + 44, self.y + self.ch + 44]
        if self.target:
            box = [min(box[0], tx - 44), min(box[1], ty - 44), max(box[2], tx + tw + 44), max(box[3], ty + th + 44)]
            self.path = self.curve()
        self.left, self.top = int(box[0]), int(box[1])
        self.w, self.h = int(box[2] - box[0]), int(box[3] - box[1])

    def curve(self) -> list[tuple[float, float]]:
        """From the edge of the card to the edge of the control, a little bent."""
        tx, ty, tw, th = self.target
        mx, my = tx + tw / 2, ty + th / 2
        a = (min(max(mx, self.x), self.x + self.cw), min(max(my, self.y + 12), self.y + self.ch - 12))
        if a[0] in (self.x, self.x + self.cw):
            a = (a[0] + (-12 if mx < a[0] else 12), a[1])
        else:
            a = (a[0], self.y - 12 if my < self.y else self.y + self.ch + 12)
        b = (min(max(a[0], tx - 9), tx + tw + 9), min(max(a[1], ty - 9), ty + th + 9))
        n = math.dist(a, b) or 1
        bend = min(40, n * 0.2)
        c = ((a[0] + b[0]) / 2 + (a[1] - b[1]) / n * bend, (a[1] + b[1]) / 2 + (b[0] - a[0]) / n * bend)
        return [((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * c[0] + t * t * b[0],
                 (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * c[1] + t * t * b[1]) for t in (i / 40 for i in range(41))]

    def ink(self, bg) -> tuple[int, int, int]:
        """The chosen colour of the letters, as long as it can be seen on this background."""
        return self.own if self.own and contrast(self.own, bg) > 2 else ink(bg)

    # --- drawing
    def blend(self, x: float, y: float, cover: np.ndarray, color) -> None:
        """Puts a colour on the picture where cover (0-1) says; x, y on the screen."""
        x, y = int(round(x - self.left)), int(round(y - self.top))
        h_, w_ = cover.shape
        x0, y0, x1, y1 = max(0, x), max(0, y), min(self.w, x + w_), min(self.h, y + h_)
        if x1 <= x0 or y1 <= y0:
            return
        c = np.clip(cover[y0 - y:y1 - y, x0 - x:x1 - x], 0, 1)[..., None]
        col = color[y0 - y:y1 - y, x0 - x:x1 - x] if isinstance(color, np.ndarray) and color.ndim == 3 else np.asarray(color, np.float32)
        self.rgb[y0:y1, x0:x1] = self.rgb[y0:y1, x0:x1] * (1 - c) + c * col / 255
        self.a[y0:y1, x0:x1] = self.a[y0:y1, x0:x1] * (1 - c[..., 0]) + c[..., 0]

    def drop(self, x: float, y: float, r: float, t: float, turn: float = 0.0, pull: float = 0.0) -> None:
        n = int(r * 2 + 16)
        fxx, fyy = x - math.floor(x), y - math.floor(y)
        yy, xx = np.mgrid[-n:n, -n:n].astype(np.float32)
        xx, yy = xx + 0.5 - fxx, yy + 0.5 - fyy
        ca, sa = math.cos(turn), math.sin(turn)
        al, ac = (xx * ca + yy * sa) / (1 + pull), (yy * ca - xx * sa) * (1 + pull * 0.6)
        th, s = np.arctan2(ac, al), 0 if self.still else t
        d = np.hypot(al, ac) - r * (1 + 0.06 * np.sin(3 * th + s * 4) + 0.04 * np.sin(5 * th - s * 5))
        self.blend(math.floor(x) - n, math.floor(y) - n, np.exp(-np.maximum(d, 0) / 6) * 0.3, CLAY)
        mix = np.exp(-((xx + r * 0.35 * math.cos(s * 3)) ** 2 + (yy + r * 0.45) ** 2) / (max(r, 0.5) ** 2 * 0.7))[..., None]
        col = np.asarray(CLAY, np.float32) * (1 - mix) + np.asarray(GLOW, np.float32) * mix
        cover = np.clip(0.5 - d, 0, 1)
        if fx.TERM:
            part = col / 255 * cover[..., None]
            term.drop(part, cover, cover, t, alone=True)
            col = part / np.maximum(cover, 1e-3)[..., None] * 255
        self.blend(math.floor(x) - n, math.floor(y) - n, cover, col)

    def body(self, w_: float, h_: float, t: float) -> None:
        """The card in its present size, with the new colour rising in it when one was asked for."""
        pad = 30
        W, H = int(w_) + 2 * pad, int(h_) + 2 * pad
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) + 0.5
        r = min(5 if fx.TERM else 18, h_ / 2)

        def edge(dy):
            qx, qy = np.abs(xx - pad - w_ / 2) - w_ / 2 + r, np.abs(yy - pad - h_ / 2 - dy) - h_ / 2 + r
            return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r
        d = edge(0)
        self.blend(self.x - pad, self.y - pad, np.exp(-np.maximum(edge(7), 0) / 9) * 0.26 * (d > -1), (0, 0, 0))
        inside = np.clip(0.5 - d, 0, 1) * (0.74 if fx.GLASS else 1)
        self.blend(self.x - pad, self.y - pad, inside, self.now_color)
        self.rise = None
        if self.next_color:
            k = 1.0 if self.still else (t - self.turned) / 0.55
            level = pad + h_ - fx.glide(k) * (h_ * 1.1 + 6) + 5 * math.sin(math.pi * min(1, max(0, k))) * np.sin(xx / 34 + t * 8)
            self.blend(self.x - pad, self.y - pad, inside * np.clip(yy - level, 0, 1), self.next_color)
            self.rise = lambda x, y: float(level[0, min(W - 1, max(0, int(x + pad)))]) - pad < y
            if k >= 1:
                self.now_color, self.next_color, self.rise = self.next_color, None, None
        self.blend(self.x - pad, self.y - pad, np.clip(1.4 - np.abs(d + 1), 0, 1) * 0.95 if fx.TERM else np.clip(1 - np.abs(d + 0.6), 0, 1) * 0.16, CLAY if fx.TERM else ink(self.now_color))
        if fx.GLASS:
            self.blend(self.x - pad, self.y - pad, fx.rim(d, (xx - pad - w_ / 2) / (w_ / 2), (yy - pad - h_ / 2) / (h_ / 2), 10) * (d < 0.5), (255, 255, 255))

    def recolor(self, color) -> None:
        self.next_color, self.turned, self.base = color, time.time() - self.born, None

    def line(self, k: float) -> None:
        """The arrow as far as the drop has come."""
        if k >= 1 and self.whole:
            return self.blend(*self.whole)
        pts, runs = fx.part(self.path, k), None
        xs, ys = [p[0] for p in self.path], [p[1] for p in self.path]
        left, top = int(min(xs)) - 24, int(min(ys)) - 24
        W, H = int(max(xs)) + 24 - left, int(max(ys)) + 24 - top
        im = Image.new("RGBA", (W * 2, H * 2))
        d = ImageDraw.Draw(im)
        runs = [pts]
        if k >= 1:
            (bx, by), (tx, ty) = self.path[-6], self.path[-1]
            a = math.atan2(ty - by, tx - bx)
            runs += [[(tx, ty), (tx - 17 * math.cos(a + s), ty - 17 * math.sin(a + s))] for s in (0.6, -0.6)]
        for col, wide in (((255, 255, 255, 255), 8), ((*CLAY, 255), 4)):
            for run in runs:
                q = [((x - left) * 2, (y - top) * 2) for x, y in run]
                d.line(q, fill=col, width=wide * 2, joint="curve")
                for x, y in (q[0], q[-1]):
                    d.ellipse((x - wide, y - wide, x + wide, y + wide), fill=col)
        px = np.asarray(im.resize((W, H), Image.Resampling.BOX), np.float32)
        got = left, top, px[..., 3] / 255, px[..., :3]
        if k >= 1:
            self.whole = got
        self.blend(*got)

    def frame(self, t: float) -> None:
        self.rgb, self.a = np.zeros((self.h, self.w, 3), np.float32), np.zeros((self.h, self.w), np.float32)
        t2 = t - self.fly
        shown = len(self.words) if self.still else max(0, min(len(self.words), int((t2 - 0.16) / self.gap) + 1))
        if shown:
            _, x, y, n = self.words[shown - 1]
            head = (x + n + 16, y)
        else:
            head = (0, 0)
        full = shown == len(self.words) and (self.still or t > self.said - 0.15)
        goal = (self.cw, self.ch) if full or head[1] else (min(self.cw, head[0] + 2 * self.PX), self.LINE + 2 * self.PY)
        if head[1] and not full:
            goal = (self.cw, (head[1] + 1) * self.LINE + 2 * self.PY)
        dt, self.t = min(0.1, t - self.t), t
        for i in (0, 1):  # a spring, so the card breathes when it grows
            if self.still:
                self.size[i] = goal[i]
            else:
                for _ in range(n := max(1, math.ceil(dt * 125))):  # small steps, so a slow picture never makes it swing
                    self.speed[i] += ((goal[i] - self.size[i]) * 420 - self.speed[i] * 34) * dt / n
                    self.size[i] += self.speed[i] * dt / n
                if abs(goal[i] - self.size[i]) < 0.4 and abs(self.speed[i]) < 4:
                    self.size[i], self.speed[i] = float(goal[i]), 0.0
        done = full and not self.next_color and t > self.said and tuple(self.size) == goal
        if done and self.base:  # nothing on the card moves any more: take the finished picture
            (ys, xs), rgb, a = self.base
            self.rgb[ys, xs], self.a[ys, xs] = rgb, a
        else:
            self.write(t, t2, shown)
            if done:
                cut = (slice(max(0, int(self.y - self.top) - 32), int(self.y - self.top + self.ch) + 32),
                       slice(max(0, int(self.x - self.left) - 32), int(self.x - self.left + self.cw) + 32))
                self.base = cut, self.rgb[cut].copy(), self.a[cut].copy()
        self.lead(t, t2, dt, full, head)

    def write(self, t: float, t2: float, shown: int) -> None:
        """The card and the words that are there by now."""
        self.body(*self.size, t)
        old, new = self.ink(self.now_color), self.ink(self.next_color or self.now_color)
        for i, (im, x, y, n) in enumerate(self.words[:shown]):
            k = 1.0 if self.still else fx.ease((t2 - 0.16 - i * self.gap) / 0.2)
            px, py = self.PX + x, self.PY + y * self.LINE + 7 * (1 - k)
            if px + n < self.size[0] - 4 and py + 24 * self.k < self.size[1]:
                self.blend(self.x + px, self.y + py, im * k, new if self.rise and self.rise(px + n / 2, py + 14) else old)

    def lead(self, t: float, t2: float, dt: float, full: bool, head: tuple[float, int]) -> None:
        """The drop: ahead of the words, then off to the control."""
        if self.still:
            if self.target:
                self.line(1)
            return
        if not full or t < self.said:  # the drop runs ahead of the words
            want = (self.x + self.PX + head[0] + 2, self.y + self.PY + head[1] * self.LINE + self.LINE / 2)
            for i in (0, 1):
                self.pos[i] += (want[i] - self.pos[i]) * min(1, dt * 26)
            self.drop(*self.pos, self.R * (0.8 if self.fly else 0.8 * fx.ease(t2 / 0.12)), t)
        elif self.target:
            k = fx.glide((t - self.said) / (self.lands - self.said))
            if k < 1:
                first = fx.part(self.path, k)
                hop = min(1, (t - self.said) / 0.12)
                at = [self.pos[i] + (first[-1][i] - self.pos[i]) * hop for i in (0, 1)]
                self.line(max(0.001, k))
                turn = math.atan2(first[-1][1] - first[-2][1], first[-1][0] - first[-2][0]) if len(first) > 1 else 0
                self.drop(*at, self.R * (1 - 0.35 * k), t, turn, 0.45 * math.sin(math.pi * k))
            else:
                self.line(1)
                ring = (t - self.lands) / 0.6  # it bursts into a ring round the control
                if ring < 1:
                    tx, ty, tw, th = self.target
                    grow = 4 + 14 * fx.ease(ring)
                    W, H = int(tw + 60), int(th + 60)
                    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) + 0.5
                    qx, qy = np.abs(xx - W / 2) - tw / 2, np.abs(yy - H / 2) - th / 2
                    d = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - grow
                    self.blend(tx + tw / 2 - W / 2, ty + th / 2 - H / 2, np.clip(2.2 - np.abs(d), 0, 1) * (1 - ring), CLAY)
        else:
            k = fx.ease((t - self.said) / 0.3)
            if k < 1:
                self.drop(self.pos[0], self.pos[1] - 10 * k, self.R * 0.8 * (1 - k), t)

    def show(self) -> None:
        """Runs until the card is gone. Meant for a thread of its own."""
        layer = fx.Layer(self.w, self.h)
        self.born, self.t = time.time(), 0.0
        self.size, self.speed = [26.0, float(self.LINE + 2 * self.PY)], [0.0, 0.0]
        self.pos = [self.x + self.PX, self.y + self.PY + self.LINE / 2]
        if self.fly:
            self.arrive()
        end = self.lands + self.hold
        done = None
        while True:
            t = time.time() - self.born
            if done is None and (t > end or self.gone.is_set() or fx.CLEAR.exists() and fx.CLEAR.stat().st_mtime > self.born):
                done = t
            fade = 0.0 if done is None else 1.0 if self.still else (t - done) / 0.22
            if fade >= 1:
                break
            moving = t < self.lands + 0.65 or self.next_color or not self.ready
            if moving:
                self.frame(t)
                self.ready = t > self.lands + 0.65
            layer.put(self.rgb, self.a, self.left, self.top - int(10 * fade * fade), 1 - fade)
            if self.small:
                self.small.close()
                self.small = None
            time.sleep(0.004 if moving or done else 0.04)
        layer.close()

    def arrive(self) -> None:
        """The flight from the typing field to the place of the card, in a small window of its own."""
        keep = self.left, self.top, self.w, self.h
        self.w = self.h = 120
        small = fx.Layer(120, 120)
        goal, last = tuple(self.pos), self.start
        while (t := time.time() - self.born) < self.fly:
            k = fx.glide(t / self.fly)
            lift = 0.14 * math.dist(self.start, goal) * math.sin(math.pi * k)
            x, y = (self.start[0] + (goal[0] - self.start[0]) * k, self.start[1] + (goal[1] - self.start[1]) * k + lift)
            self.left, self.top = int(x) - 60, int(y) - 60
            self.rgb, self.a = np.zeros((120, 120, 3), np.float32), np.zeros((120, 120), np.float32)
            turn, way = math.atan2(y - last[1], x - last[0]), math.dist((x, y), last)
            self.drop(x, y, self.R * (0.6 + 0.4 * k), t, turn, min(0.6, way / 40))
            small.put(self.rgb, self.a, self.left, self.top)
            last = (x, y)
            time.sleep(0.004)
        self.small = small  # stays until the card itself is drawn
        self.left, self.top, self.w, self.h = keep


class Deck:
    """One card after the other: each stays long enough to be read, then makes room for the next."""

    def __init__(self):
        self.q, self.now, self.last = queue.Queue(), None, 0.0
        self.look, self.old = {}, None  # what the person chose: color, words, size
        threading.Thread(target=self.work, daemon=True).start()

    def add(self, text: str, **more) -> None:
        self.q.put((text, more))

    def clear(self) -> None:
        while not self.q.empty():
            self.q.get()
        if self.now:
            self.now.gone.set()

    def fresh(self) -> bool:
        return bool(self.now) or self.old is not None and time.time() - self.last < 25

    def change(self, **look) -> None:
        """Another background rises in the card; for other letters the card folds and the drop writes it again."""
        self.look |= look
        if self.now and set(look) == {"color"}:
            self.now.recolor(look["color"])
            self.now.hold += 3
        elif self.fresh():
            text, more = self.old
            rest = [self.q.get() for _ in range(self.q.qsize())]  # the cards after this one stay in line
            self.clear()
            for t, m in [(text, {**more, "start": None}), *rest]:
                self.add(t, **m)

    def work(self) -> None:
        while True:
            self.old = text, more = self.q.get()
            try:
                read = more.get("hold") or min(16, 3 + len(text) / 13)
                c = self.now = Card(text, **{"hold": read, **more, **self.look})
                go = threading.Thread(target=c.show, daemon=True)
                go.start()
                while go.is_alive():
                    if not self.q.empty() and c.ready and time.time() - c.born > c.lands + min(read, 1.5 + len(text) / 22):
                        c.gone.set()
                    time.sleep(0.03)
            except Exception as e:  # a drawing must never end the conversation
                print("card:", type(e).__name__, e, flush=True)
            self.now, self.last = None, time.time()
