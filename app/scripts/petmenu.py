"""What a right click on the creature offers. Drops jump out of it, land beside it and open into bubbles, one after the other. Water rises in the one under the mouse and its small creature acts out what will happen.
The chosen one bursts, the others flow back. Arrows, Enter and Esc work, a click beside it closes it, and without animations in Windows it simply appears."""
from __future__ import annotations

import ctypes
import math
import os
import random
import time
from ctypes import wintypes as w

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import crab
import fx
import lang
import term
from look import DARK, HIGH, INK, LINE, LIT, LOW

if os.name == "nt":
    from monitors import areas
else:
    from veil import areas

say = lang.say
ITEMS = (("today", say("Κρύψου για σήμερα", "Hide for today"), "sleep"), ("away", say("Κρύψου μέχρι να σε φωνάξω", "Hide until I call you"), "love"), ("quit", say("Κλείσε το ClaudeDive", "Close ClaudeDive"), "oops"))
WARM, EMBER = (178, 78, 46), (120, 46, 24)  # the water of the one that ends the program
if os.name != "nt":  # there a click on it listens, so the menu opens the window for writing
    ITEMS = (("open", say("Άνοιξε να γράψω", "Open, I want to write"), "happy"), *ITEMS)
H, GAP, EDGE = 46, 9, 26  # units of 96 dpi; EDGE: room for shadow and splash


def swing(t: float) -> float:
    """0 to 1, a little past it and back."""
    return 0.0 if t <= 0 else 1 - math.exp(-6.5 * t) * math.cos(10 * t)


class Petals:
    """Open while .layer is there. step() draws one frame and returns what was chosen, 'none' when it was closed, '' while it is open."""

    def __init__(self, mouth: tuple[float, float], k: float, still: bool, skin: tuple, screenless: bool = False):
        self.k, self.still, self.skin, self.mouth = k, still, skin, mouth
        try:
            self.font = ImageFont.truetype("seguisb.ttf", round(15 * k))
        except OSError:
            self.font = ImageFont.truetype(fx.FONT, round(15 * k)) if os.name != "nt" else ImageFont.load_default(round(15 * k))
        self.W = round(max(self.font.getlength(t) for _, t, _ in ITEMS) / k) + 74
        self.wide, self.high = round((self.W + 2 * EDGE) * k), round((len(ITEMS) * (H + GAP) + 2 * EDGE + 26) * k)
        x, y = mouth
        a = min([(0, 0, 9999, 9999)] if screenless else areas(), key=lambda r: max(r[0] - x, 0, x - r[2]) + max(r[1] - y, 0, y - r[3]))
        self.x = round(min(max(x - self.wide / 2, a[0] - EDGE * k / 2), a[2] - self.wide + EDGE * k / 2))
        self.up = y - self.high - 26 * k > a[1]  # over it, or under it when there is no room
        self.y = round(y - self.high - 14 * k if self.up else y + 14 * k)
        self.born, self.end, self.got, self.at, self.point, self.was = time.time(), 0.0, "", -1, None, True
        self.kept: dict = {}
        self.fill = [0.0] * len(ITEMS)
        self.then = self.born
        self.drops = [(random.uniform(-1, 1), random.uniform(60, 210), random.uniform(1.5, 4.5), random.random()) for _ in range(26)]
        self.layer = None if screenless else self.open()

    def open(self):
        if os.name != "nt":
            self.far = 0.0
            return fx.Layer(self.wide, self.high, (0, 0, self.wide, self.high))
        u = ctypes.windll.user32
        layer = fx.Layer(self.wide, self.high)
        layer.clicks = True
        style = u.GetWindowLongW(layer.win, -20)
        u.SetWindowLongW(layer.win, -20, style & ~0x20 & ~0x8000000)  # it takes clicks and keys while it is open
        u.SetWindowLongW(layer.win, -16, u.GetWindowLongW(layer.win, -16) | 0x100)
        self.before = u.GetForegroundWindow()
        self.front = False
        return layer

    def spot(self, i: int) -> tuple[float, float]:
        """Upper left corner of a bubble in the window; the first is the farthest from the creature."""
        n = len(ITEMS)
        row = i if self.up else i
        return EDGE * self.k, (EDGE + (0 if self.up else 26) + row * (H + GAP)) * self.k if n else 0

    def over(self, x: float, y: float) -> int:
        for i in range(len(ITEMS)):
            a, b = self.spot(i)
            if a <= x - self.x < a + self.W * self.k and b <= y - self.y < b + H * self.k:
                return i
        return -1

    def choose(self, what: str) -> None:
        if not self.end:
            self.got, self.end = what, time.time()

    def there(self) -> str:
        """Linux and Mac: step() with the mouse alone. It closes when the mouse goes away from it."""
        now, p = time.time(), fx.cursor()
        self.layer.pump()
        if (p.x, p.y) != self.point and self.point:
            self.at = self.over(p.x, p.y)
        self.point = p.x, p.y
        for kind, x, y in self.layer.events:
            if kind == "down" and not self.end:
                hit = self.over(self.x + x, self.y + y)
                self.choose(ITEMS[hit][0] if hit >= 0 else "none")
        self.layer.events.clear()
        near = self.x - 40 * self.k < p.x < self.x + self.wide + 40 * self.k and self.y - 60 * self.k < p.y < self.y + self.high + 90 * self.k
        self.far = 0.0 if near else self.far or now
        if self.far and now - self.far > .7:
            self.choose("none")
        im = self.frame(now)
        r, g, b, a = (term.lines(im) if fx.TERM else im).split()
        self.layer.raw(Image.merge("RGBA", (b, g, r, a)).tobytes(), self.x, self.y, .92 if fx.GLASS else 1.0)
        if self.end and now - self.end > (0 if self.still else .42):
            self.layer.close()
            self.layer = None
            return self.got
        return ""

    def step(self) -> str:
        if os.name != "nt":
            return self.there()
        u, now, p, msg = ctypes.windll.user32, time.time(), w.POINT(), w.MSG()
        u.GetCursorPos(ctypes.byref(p))
        while u.PeekMessageW(ctypes.byref(msg), self.layer.win, 0, 0, 1):
            if msg.message == 0x100 and not self.end:
                if msg.wParam in (0x26, 0x28, 0x09):
                    self.at = (self.at + (-1 if msg.wParam == 0x26 else 1)) % len(ITEMS) if self.at >= 0 else len(ITEMS) - 1 if msg.wParam == 0x26 else 0
                elif msg.wParam in (0x0D, 0x20) and self.at >= 0:
                    self.choose(ITEMS[self.at][0])
                elif msg.wParam == 0x1B:
                    self.choose("none")
            u.DispatchMessageW(ctypes.byref(msg))
        if (p.x, p.y) != self.point and self.point:
            self.at = self.over(p.x, p.y)
        self.point = p.x, p.y
        down = bool(u.GetAsyncKeyState(1) & 0x8000 or u.GetAsyncKeyState(2) & 0x8000)
        if down and not self.was and now - self.born > .15:
            hit = self.over(p.x, p.y)
            self.choose(ITEMS[hit][0] if hit >= 0 else "none")
        self.was = down
        if self.front and not self.end and u.GetForegroundWindow() not in (self.layer.win.value, None, 0):
            self.choose("none")  # they went on in another window
        if not self.end and u.GetCursorPos(ctypes.byref(p)) and self.at >= 0:
            u.LoadCursorW.restype = ctypes.c_void_p
            u.SetCursor(ctypes.c_void_p(u.LoadCursorW(None, ctypes.c_void_p(32649))))
        im = self.frame(now)
        r, g, b, a = im.split()
        self.layer.raw(Image.merge("RGBA", (b, g, r, a)).tobytes(), self.x, self.y)
        if not self.front:
            self.front = bool(u.SetForegroundWindow(self.layer.win)) or now - self.born > .5
        if self.end and now - self.end > (0 if self.still else .42):
            self.layer.close()
            self.layer = None
            if self.got != "quit" and self.before and u.IsWindow(ctypes.c_void_p(self.before)):
                u.SetForegroundWindow(ctypes.c_void_p(self.before))
            return self.got
        return ""

    def frame(self, now: float) -> Image.Image:
        """One picture, colours already multiplied by alpha. It is drawn at the size of the screen; edges come from masks of twice the size."""
        k, dt, self.then = self.k, min(.05, now - self.then), now
        out = Image.new("RGBA", (self.wide, self.high))
        sx, sy = self.mouth[0] - self.x, self.mouth[1] - self.y
        for i, (name, text, face) in enumerate(ITEMS):
            self.fill[i] += ((i == self.at or name == self.got) - self.fill[i]) * (1 if self.still else min(1, dt * 11))
            order = len(ITEMS) - 1 - i if self.up else i  # the nearest one jumps first
            t = 9.0 if self.still else (now - self.born - order * .055) / .5
            gone = 0.0
            if self.end and not self.still:
                gone = min(1, (now - self.end) / .26) if name == self.got else min(1, max(0, (now - self.end - (len(ITEMS) - 1 - order) * .03) / .3))
            if t <= 0 or gone >= 1 and name != self.got:
                continue
            x, y = self.spot(i)
            fly, wide_ = fx.glide(min(1, t / .55)), max(0.0, swing((t - .42) * 1.5))
            if self.end and name != self.got:  # flows back the way it came
                fly, wide_ = 1 - fx.glide(gone), max(0.0, 1 - gone * 2.2)
            tall = H * k * (.42 + .58 * min(1.06, wide_ if t < 9 else 1)) if wide_ < 1 or t < 3 else H * k
            wide = tall + (self.W * k - tall) * min(1.03, wide_)
            cx, cy = x + self.W * k / 2, y + H * k / 2
            px, py = sx + (cx - sx) * fly, sy + (cy - sy) * fly - math.sin(math.pi * fly) * 16 * k * (1 if self.up else -1)
            if name == self.got and gone:
                if name != "none":
                    self.burst(out, cx, cy, gone if self.end else 0, WARM if name == "quit" else HIGH)
                if gone >= 1:
                    continue
                wide, tall = wide * (1 + .05 * gone), tall * (1 + .16 * gone)
            self.bubble(out, i, px, py, wide, tall, now, min(1, max(0, (t - .8) / .4)) * (1 - min(1, gone * 1.6)), (1 - gone) if name == self.got else 1.0, face, name == "quit")
        return out

    def shape(self, size, ww, hh, pad, n) -> tuple:
        k, big, line = self.k, Image.new("L", (size[0] * n, size[1] * n)), Image.new("L", (size[0] * n, size[1] * n))
        box = (pad * n, pad * n, (pad + ww) * n - 1, (pad + hh) * n - 1)
        r = min(hh, ww) * n / 2 if hh < 40 * k else min(hh * n / 2, 17 * k * n)
        ImageDraw.Draw(big).rounded_rectangle(box, r, fill=255)
        ImageDraw.Draw(line).rounded_rectangle(box, r, outline=255, width=max(2, round(1.2 * k * n)))
        mask, ring = big.resize(size, Image.Resampling.BOX), line.resize(size, Image.Resampling.BOX)
        small = mask.resize((max(1, size[0] // 4), max(1, size[1] // 4)), Image.Resampling.BOX).filter(ImageFilter.GaussianBlur(4.2 * k / 2)).resize(size, Image.Resampling.BILINEAR)
        return mask, ring, ImageChops.lighter(mask, small.point(lambda v: round(v * .36)))

    def bubble(self, out, i, cx, cy, wide, tall, now, words, seen, face, last) -> None:
        k, n = self.k, 2
        ww, hh, pad = max(4, round(wide)), max(4, round(tall)), round(14 * k)
        size = (ww + 2 * pad, hh + 2 * pad)
        if size not in self.kept:
            self.kept = {} if len(self.kept) > 40 else self.kept
            self.kept[size] = self.shape(size, ww, hh, pad, n)
        mask, ring, shade = self.kept[size]
        body, d = Image.new("RGB", size, DARK), None
        d = ImageDraw.Draw(body)
        f = self.fill[i]
        if f > .01:  # the water in it: two waves that run against each other
            low, high = (EMBER, WARM) if last else (LOW, HIGH)
            level = pad + hh * (1.12 - fx.glide(f) * .86)
            calm = 0 if self.still else (1.6 + 5 * abs(math.sin(math.pi * f))) * k
            line = lambda ph, up: [(x, level - up + calm * math.sin(x / (24 * k) + now * 3 + ph) + calm * .5 * math.sin(x / (10 * k) - now * 4)) for x in range(0, size[0] + 5, 5)]
            d.polygon([(0, size[1]), *line(1.8, 4 * k), (size[0], size[1])], fill=low)
            d.polygon([(0, size[1]), *line(0, 0), (size[0], size[1])], fill=high)
        if words > 0:
            x = pad + 52 * k + (1 - fx.ease(words)) * 10 * k
            mix = tuple(round(a + (b - a) * f) for a, b in zip(INK, LIT))
            d.text((x, pad + hh / 2), ITEMS[i][1], font=self.font, fill=tuple(round(DARK[j] + (mix[j] - DARK[j]) * words) if f < .3 else mix[j] for j in range(3)), anchor="lm")
            z = 1.05 * k * (.6 + .4 * swing(words * 1.4))
            c = Image.new("RGBA", (round(44 * k) * 2, round(44 * k) * 2))
            sunk = 0.0 if self.still or i != self.at else math.sin(now * 5) * 1.6 * k * 2
            crab.figure(ImageDraw.Draw(c), c.width / 2, c.height / 2 + 3 * k * 2 + sunk, z * 2, tuple(round(a + (b - a) * f) for a, b in zip(self.skin, (255, 214, 192, 255))) if last else self.skin, face if f > .35 else "", f > .35 and ITEMS[i][0] == "away", now, self.still)
            c = c.resize((c.width // 2, c.height // 2), Image.Resampling.BOX)
            body.paste(c, (round(pad + 4 * k), round(pad + hh / 2 - c.height / 2)), c.getchannel("A").point(lambda v: round(v * words)))
        body.paste(HIGH if not last else WARM, (0, 0), ring.point(lambda v: round(v * (.5 + .5 * f))))
        body.paste(LINE, (0, 0), ring.point(lambda v: round(v * .3 * (1 - f))))
        alpha = shade if seen >= 1 else shade.point(lambda v: round(v * seen))
        flat = ImageChops.multiply(ImageChops.multiply(body, Image.merge("RGB", (mask,) * 3)), Image.new("RGB", size, (round(255 * seen),) * 3))
        piece = Image.merge("RGBA", (*flat.split(), alpha))
        self.lay(out, piece, round(cx - size[0] / 2), round(cy - size[1] / 2))

    @staticmethod
    def lay(out, piece, x: int, y: int) -> None:
        """Puts a picture whose colours are multiplied by alpha over the others."""
        a, b, c, d = max(0, x), max(0, y), min(out.width, x + piece.width), min(out.height, y + piece.height)
        if a >= c or b >= d:
            return
        piece = piece.crop((a - x, b - y, c - x, d - y))
        rest = ImageChops.invert(piece.getchannel("A"))
        out.paste(ImageChops.add(piece, ImageChops.multiply(out.crop((a, b, c, d)), Image.merge("RGBA", (rest,) * 4))), (a, b))

    def burst(self, out, cx: float, cy: float, t: float, color: tuple) -> None:
        """The chosen bubble is gone: drops fly from its edge and fall."""
        k, q = self.k, t * .42
        c = Image.new("RGBA", (out.width * 2, out.height * 2))
        d = ImageDraw.Draw(c)
        for way, up, size, lucky in self.drops:
            x, y = (cx + way * (self.W / 2 * k + 60 * k * t)) * 2, (cy - (up * q - 420 * q * q) * k) * 2
            r = size * k * 2 * (1 - t * .75)
            a = round(255 * min(1, (1 - t) * 1.8))
            col = tuple(round((v + (255 - v) * lucky * .5) * a / 255) for v in color)
            (d.rectangle if fx.TERM else d.ellipse)((x - r, y - r, x + r, y + r), fill=(*col, a))
        self.lay(out, c.resize(out.size, Image.Resampling.BOX), 0, 0)
