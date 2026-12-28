"""The window of /replay: the picture of the work, a ring where something changed, the steps as a line that fills, and the creature that swims along the time."""
from __future__ import annotations

import base64
import io
import json
import math
import sys
import threading
import time
from pathlib import Path

import lang

say = lang.say
E, M, TOP, LOW_H, SIDE, ROW = 26, 20, 58, 92, 262, 42


def plain(wrong: str) -> str:
    if "no control called" in wrong:
        return say("Δεν υπάρχει κάτι με αυτό το όνομα", "Nothing here has this name")
    return wrong


class Player:
    """Draws one moment. It knows nothing of the window, so a test can ask for any moment."""

    def __init__(self, o: dict, k: float, still: bool, room: tuple[float, float]):
        import look
        from menu import CLAY
        from PIL import Image, ImageChops, ImageFont
        self.k, self.still, self.o = k, still, o
        self.DARK, self.HIGH, self.INK, self.LOW, self.SOFT, self.LINE, self.CLAY = (tuple(c[:3]) for c in (look.DARK, look.HIGH, look.INK, look.LOW, look.SOFT, look.LINE, CLAY))
        self.RED = (255, 138, 117) if sum(self.DARK) < 380 else (179, 38, 30)
        self.raw = [(t, Image.open(io.BytesIO(base64.b64decode(b))).convert("RGB")) for t, b in o["frames"]]
        self.steps = o["steps"]
        w, h = max(p.width for _, p in self.raw), max(p.height for _, p in self.raw)
        big = min(min(780, room[0] - SIDE - 2 * M - 90) / w, min(500, room[1] - TOP - LOW_H - 120) / h)
        self.pw, self.ph = max(460, round(w * big)), max(270, round(h * big))
        self.W, self.H = self.pw + SIDE + 2 * M + 18, TOP + self.ph + LOW_H
        self.end = max(self.raw[-1][0], *(t for t, *_ in self.steps or [[0]])) + 1.2
        n = lambda v: round(v * k)
        self.pics, self.rings = [], []
        for i, (_, p) in enumerate(self.raw):
            f = min(n(self.pw) / p.width, n(self.ph) / p.height)
            page = Image.new("RGB", (n(self.pw), n(self.ph)), tuple(round(c * .72) for c in self.DARK))
            q = p.resize((max(1, round(p.width * f)), max(1, round(p.height * f))), Image.Resampling.LANCZOS)
            page.paste(q, ((page.width - q.width) // 2, (page.height - q.height) // 2))
            box = None
            if self.pics:
                box = ImageChops.difference(page.convert("L"), self.pics[-1].convert("L")).point(lambda v: 255 if v > 26 else 0).getbbox()
                if box and (box[2] - box[0]) * (box[3] - box[1]) > .55 * page.width * page.height:
                    box = None  # all of it changed: nothing to point at
            self.pics.append(page)
            self.rings.append(box)
        self.fonts = {a: ImageFont.truetype("seguisb.ttf" if b else "segoeui.ttf", round(c * 2 * k)) for a, b, c in (("title", 1, 17), ("small", 0, 12), ("step", 1, 13.5), ("time", 0, 11.5), ("button", 1, 13))}
        self.at, self.playing, self.last, self.over, self.press = 0.0, True, None, "", {}
        self.pill = self.scroll = self.morph = None
        self.shown, self.changed, self.step, self.since = 0, -9.0, -1, -9.0
        self.saved, self.kept = "", (None, None)
        self.base, self.corner = None, None

    # ---- time

    def play(self, on: bool | None = None) -> None:
        self.playing = not self.playing if on is None else on
        if self.playing and self.at >= self.end - .05:
            self.at = 0.0

    def seek(self, t: float) -> None:
        self.at, self.playing = min(self.end, max(0.0, t)), False

    def hop(self, way: int) -> None:
        times = [t for t, *_ in self.steps] or [t for t, _ in self.raw]
        some = [t for t in times if (t > self.at + .02 if way > 0 else t < self.at - .02)]
        self.seek((min(some) if way > 0 else max(some)) if some else self.end if way > 0 else 0.0)

    # ---- places

    def boxes(self) -> dict[str, tuple]:
        y = TOP + self.ph + 46
        out = {"play": (M, y - 24, M + 48, y + 24), "back": (M + 58, y - 17, M + 92, y + 17), "next": (M + 94, y - 17, M + 128, y + 17),
               "save": (self.W - M - 156, y - 18, self.W - M, y + 18), "close": (self.W - 48, 14, self.W - 18, 44), "time": (M + 146, y - 30, self.W - M - 176, y + 20)}
        x, top = self.W - M - SIDE, TOP - (self.scroll or 0)
        for i in range(len(self.steps)):
            a, b = max(TOP, top + ROW * i), min(TOP + self.ph, top + ROW * (i + 1))
            if b > a:
                out[f"step{i}"] = (x, a, x + SIDE, b)
        return out

    def hit(self, x: float, y: float) -> str:
        return next((n for n, (a, b, c, d) in self.boxes().items() if a <= x <= c and b <= y <= d), "")

    def click(self, name: str, x: float) -> None:
        if name == "play":
            self.play()
        elif name in ("back", "next"):
            self.hop(1 if name == "next" else -1)
        elif name == "time":
            a, _, c, _ = self.boxes()["time"]
            self.seek((x - a) / (c - a) * self.end)
        elif name.startswith("step"):
            self.seek(self.steps[int(name[4:])][0])

    # ---- drawing

    def mix(self, a, b, t: float) -> tuple:
        return tuple(round(p + (q - p) * t) for p, q in zip(a, b))

    def ink(self, back) -> tuple:
        lum = lambda c: .299 * c[0] + .587 * c[1] + .114 * c[2]
        return max((self.DARK, self.INK), key=lambda c: abs(lum(c) - lum(back)))

    def cut(self, t: str, f, wide: float) -> str:
        if f.getlength(t) <= wide * 2 * self.k:
            return t
        while t and f.getlength(t + "…") > wide * 2 * self.k:
            t = t[:-1]
        return t.rstrip() + "…"

    def tile(self, w: float, h: float):
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (round(w * self.k * 2), round(h * self.k * 2)), self.DARK)
        return im, ImageDraw.Draw(im)

    def put(self, page, im, x: float, y: float) -> None:
        from PIL import Image
        page.paste(im.resize((im.width // 2, im.height // 2), Image.Resampling.BOX), (round(x * self.k), round(y * self.k)))

    def frame(self, now: float, born: float):
        import button
        from PIL import Image, ImageDraw
        dt = min(.1, now - (self.last or now))
        self.last = now
        if self.playing and now - born > .7:
            self.at = min(self.end, self.at + dt)
            if self.at >= self.end:
                self.playing = False
        near = lambda a, b, pace: b if a is None or self.still else a + (b - a) * (1 - math.exp(-dt * pace))
        for n in ("play", "back", "next", "save", "close"):
            self.press[n] = near(self.press.get(n, 0.0), 1.0 if self.over == n else 0.0, 18)
        self.morph = near(self.morph, 1.0 if self.playing else 0.0, 16)
        i = max((n for n, (t, _) in enumerate(self.raw) if t <= self.at + .01), default=0)
        if i != self.shown:
            self.before, self.shown, self.changed = self.shown, i, now
        j = max((n for n, (t, *_) in enumerate(self.steps) if t <= self.at + .01), default=-1)
        if j != self.step:
            self.step, self.since = j, now
        if self.base is None:
            z = self.k * 2
            im, d = self.tile(self.W, TOP)
            d.text((64 * z, 23 * z), say("Τι έκανα", "What I did"), font=self.fonts["title"], fill=self.INK, anchor="lm")
            d.text((64 * z, 42 * z), say("Τα τελευταία δευτερόλεπτα, βήμα βήμα", "The last seconds, step by step"), font=self.fonts["small"], fill=self.SOFT, anchor="lm")
            self.base = Image.new("RGB", (round(self.W * self.k), round(self.H * self.k)), self.DARK)
            self.put(self.base, im, 0, 0)
            c = Image.new("L", (self.pics[0].width * 2, self.pics[0].height * 2))
            ImageDraw.Draw(c).rounded_rectangle((0, 0, c.width - 1, c.height - 1), 12 * z, fill=255)
            self.corner = c.resize(self.pics[0].size, Image.Resampling.BOX)
        page = self.base.copy()
        z = self.k * 2
        im, d = self.tile(42, 40)
        glad = self.at >= self.end - .05 and not self.still
        button.creature(d, 21 * z, (22 - (abs(math.sin(now * 5)) * 4 if glad else 0)) * z, 1.0 * z, self.CLAY, self.DARK, self.playing, now, 0, .3, self.still)
        self.put(page, im, M - 2, 10)
        im, d = self.tile(30, 30)
        if (h := self.press["close"]) > .02:
            d.ellipse((z, z, 29 * z, 29 * z), fill=self.mix(self.DARK, self.HIGH, h))
        for a, b in (((10.5, 10.5), (19.5, 19.5)), ((19.5, 10.5), (10.5, 19.5))):
            d.line([(a[0] * z, a[1] * z), (b[0] * z, b[1] * z)], fill=self.mix(self.SOFT, self.INK, h), width=round(1.7 * z))
        self.put(page, im, self.W - 48, 14)
        self.picture(page, now)
        self.side(page, now, born, near)
        self.water(page, now)
        return page

    def picture(self, page, now: float) -> None:
        import fx
        from PIL import Image, ImageDraw
        at = round(M * self.k), round(TOP * self.k)
        p, age = self.pics[self.shown], now - self.changed
        if age < .24 and not self.still:
            p = Image.blend(self.pics[self.before], p, fx.glide(age / .24))
        box = self.rings[self.shown]
        if box and age < 1.3 and self.shown > self.before:  # a ring draws itself around what changed and goes out like a ripple
            p = p.copy() if p is self.pics[self.shown] else p
            come, go = (1.0, 0.0) if self.still else (fx.ease(age / .4), max(0.0, (age - .75) / .55))
            pad = (22 - 14 * come + 12 * go) * self.k
            b = [box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad]
            x, y = max(0, math.floor(b[0] - 4)), max(0, math.floor(b[1] - 4))
            x2, y2 = min(p.width, math.ceil(b[2] + 4)), min(p.height, math.ceil(b[3] + 4))
            m = Image.new("L", ((x2 - x) * 2, (y2 - y) * 2))
            ImageDraw.Draw(m).rounded_rectangle([(v - o) * 2 for v, o in zip(b, (x, y, x, y))], 11 * self.k * 2, outline=round(255 * come * (1 - go)), width=round(3 * self.k * 2))
            p.paste(self.CLAY, (x, y), m.resize((x2 - x, y2 - y), Image.Resampling.BOX))
        if self.step >= 0 and (wrong := self.steps[self.step][2]):  # what went wrong stands on the picture
            p = p.copy() if p is self.pics[self.shown] else p
            z, f = self.k * 2, self.fonts["button"]
            t = self.cut(plain(wrong), f, self.pw - 90)
            w = f.getlength(t) / z + 50
            c = Image.new("RGB", (round(w * z), round(36 * z)), self.DARK)
            d = ImageDraw.Draw(c)
            d.ellipse((13 * z, 10 * z, 29 * z, 26 * z), fill=self.RED)
            for a, b in (((18, 15), (24, 21)), ((24, 15), (18, 21))):
                d.line([(a[0] * z, a[1] * z), (b[0] * z, b[1] * z)], fill=self.ink(self.RED), width=round(1.8 * z))
            d.text((37 * z, 18 * z), t, font=f, fill=self.INK, anchor="lm")
            m = Image.new("L", c.size)
            ImageDraw.Draw(m).rounded_rectangle((0, 0, c.width - 1, c.height - 1), 18 * z, fill=255)
            size = c.width // 2, c.height // 2
            up = 1.0 if self.still else fx.ease((now - self.since) / .35)
            m = m.resize(size, Image.Resampling.BOX).point(lambda v: round(v * up))
            p.paste(c.resize(size, Image.Resampling.BOX), ((p.width - size[0]) // 2, round(p.height - (52 - 14 * (1 - up)) * self.k)), m)
        page.paste(p, at, self.corner)

    def side(self, page, now: float, born: float, near) -> None:
        import fx
        z, n, j = self.k * 2, len(self.steps), self.step
        room, tall = self.ph, ROW * n
        want = min(max(0, tall - room), max(0, ROW * (max(0, j) + .5) - room / 2))
        self.scroll = near(self.scroll, want, 9)
        self.pill = near(self.pill, float(max(0, j)), 15)
        fresh = not self.still and (now - born < 1.6 or now - self.since < .7)
        gap = self.steps[j + 1][0] - self.steps[j][0] if 0 <= j < n - 1 else 0
        to = j + (min(1, (self.at - self.steps[j][0]) / gap) if gap > 0 else 0)
        key = None if fresh else (round(self.pill, 2), round(self.scroll), round(to * ROW * self.k), self.over if self.over.startswith("step") else "")
        if key and key == self.kept[0]:
            page.paste(self.kept[1], (round((self.W - M - SIDE) * self.k), round(TOP * self.k)))
            return
        im, d = self.tile(SIDE, room)
        mid = lambda i: ROW * (i + .5) - self.scroll
        come = lambda i: 1.0 if self.still else fx.ease((now - born - .3 - .05 * min(i, 9)) / .45)
        if j >= 0:
            y = mid(self.pill)
            d.rounded_rectangle((0, (y - ROW / 2 + 2) * z, SIDE * z - 1, (y + ROW / 2 - 2) * z), 11 * z, fill=self.mix(self.DARK, self.LOW, come(j)))
        if n > 1:
            d.line((20 * z, mid(0) * z, 20 * z, mid(n - 1) * z), fill=self.LINE, width=round(2 * z))
        if j >= 0:
            d.line((20 * z, mid(0) * z, 20 * z, mid(to) * z), fill=self.CLAY, width=round(2 * z))
        for i, (t, what, wrong) in enumerate(self.steps):
            y, c = mid(i), come(i)
            if not -ROW < y < room + ROW or c <= 0:
                continue
            here, x = i == j, 20.0
            if here and wrong and not self.still and now - self.since < .45:
                x += math.sin((now - self.since) * 44) * 4 * (1 - (now - self.since) / .45)
            skin = self.RED if wrong else self.CLAY
            r = (5 + (2 * (1 if self.still else fx.ease((now - self.since) / .3)) if here else 0)) * c
            back = self.LOW if here else self.DARK
            d.ellipse(((x - r - 3) * z, (y - r - 3) * z, (x + r + 3) * z, (y + r + 3) * z), fill=back)
            d.ellipse(((x - r) * z, (y - r) * z, (x + r) * z, (y + r) * z), fill=skin if i <= j else self.DARK, outline=skin if i <= j or wrong else self.SOFT, width=round(1.6 * z))
            if here and not self.still and (a := (now - self.since) / .6) < 1:
                q = r + 9 * a
                d.ellipse(((x - q) * z, (y - q) * z, (x + q) * z, (y + q) * z), outline=self.mix(skin, back, a), width=round(1.4 * z))
            word = self.RED if wrong else self.INK if here or self.over == f"step{i}" else self.SOFT
            f = self.fonts["step"]
            d.text(((38 + 10 * (1 - c)) * z, y * z), self.cut(what[:1].upper() + what[1:], f, SIDE - 88), font=f, fill=self.mix(self.DARK, word, c), anchor="lm")
            d.text(((SIDE - 12) * z, y * z), f"{t:.1f}″", font=self.fonts["time"], fill=self.mix(self.DARK, self.SOFT, c), anchor="rm")
        self.put(page, im, self.W - M - SIDE, TOP)
        x, y = round((self.W - M - SIDE) * self.k), round(TOP * self.k)
        self.kept = key, page.crop((x, y, x + im.width // 2, y + im.height // 2))

    def water(self, page, now: float) -> None:
        import button
        from PIL import Image, ImageDraw
        z, y0 = self.k * 2, TOP + self.ph
        im, d = self.tile(self.W, LOW_H)
        box = {n: (a, b - y0, c, e - y0) for n, (a, b, c, e) in self.boxes().items() if n in ("play", "back", "next", "save", "time")}
        # play and pause are the same two shapes
        a, b, c, e = box["play"]
        x, y, g = (a + c) / 2, (b + e) / 2, self.press["play"]
        r, m = 22 + 1.6 * g, self.morph
        d.ellipse(((x - r) * z, (y - r) * z, (x + r) * z, (y + r) * z), fill=self.CLAY)
        on, go = self.ink(self.CLAY), 1 - m
        left = [(x - 7 + go, y - 8 - go), (x - 2 + 3 * go, y - 8 + 3.5 * go), (x - 2 + 3 * go, y + 8 - 3.5 * go), (x - 7 + go, y + 8 + go)]
        right = [(x + 2 - go, y - 8 + 3.5 * go), (x + 7 + 2.5 * go, y - 8 + 8 * go), (x + 7 + 2.5 * go, y + 8 - 8 * go), (x + 2 - go, y + 8 - 3.5 * go)]
        for pts in (left, right):
            d.polygon([(p * z, q * z) for p, q in pts], fill=on)
        for n, way in (("back", -1), ("next", 1)):
            a, b, c, e = box[n]
            x, g = (a + c) / 2, self.press[n]
            if g > .02:
                d.ellipse(((x - 17) * z, (y - 17) * z, (x + 17) * z, (y + 17) * z), fill=self.mix(self.DARK, self.LOW, g))
            x += way * g * 1.5
            d.line([((x - 3 * way) * z, (y - 6) * z), ((x + 3 * way) * z, y * z), ((x - 3 * way) * z, (y + 6) * z)], fill=self.mix(self.SOFT, self.INK, g), width=round(2.2 * z), joint="curve")
        a, b, c, e = box["save"]
        g = self.press["save"]
        back = self.mix(self.LOW, self.HIGH, g)
        d.rounded_rectangle((a * z, b * z, c * z, e * z), 18 * z, fill=back)
        text = say("Αποθηκεύτηκε", "Saved") if self.saved else say("Αποθήκευσε GIF", "Save GIF")
        f, x = self.fonts["button"], (a + c) / 2 + (9 if self.saved else 0)
        t = self.cut(text, f, c - a - 34)
        d.text((x * z, y * z), t, font=f, fill=self.ink(back), anchor="mm")
        if self.saved:
            x -= f.getlength(t) / z / 2 + 16
            d.line([(x * z, y * z), ((x + 4) * z, (y + 4) * z), ((x + 11) * z, (y - 5) * z)], fill=self.ink(back), width=round(2 * z), joint="curve")
        # the time is a channel of water; the creature swims where the film is
        a, _, c, _ = box["time"]
        up, down, head = y - 9, y + 13, a + (c - a) * self.at / self.end
        w, h = round((c - a) * z), round((down - up) * z)
        sea = Image.new("RGB", (w, h), self.LOW)
        q = ImageDraw.Draw(sea)
        wave = 0 if self.still else 1.5 if self.playing else .7
        surface = lambda x, s=0.0: (5 + wave * (math.sin(x / (15 * z) + now * 3 + s) + .5 * math.sin(x / (7 * z) - now * 2.2))) * z
        to = max(1, round((head - a) * z))
        if to > 4:
            xs = [*range(0, to, 6), to]
            q.polygon([(0, h), *((x, surface(x, 1.8) - 2 * z) for x in xs), (to, h)], fill=self.mix(self.LOW, self.CLAY, .4))
            q.polygon([(0, h), *((x, surface(x)) for x in xs), (to, h)], fill=self.CLAY)
        for t, _, wrong in self.steps:
            x, past = t / self.end * w, t <= self.at
            r = (3.6 if wrong else 2.6) * z
            q.ellipse((x - r, 14 * z - r, x + r, 14 * z + r), fill=self.RED if wrong else self.ink(self.CLAY) if past else self.SOFT, outline=self.DARK if wrong else None, width=round(.8 * z))
        mask = Image.new("L", (w, h))
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), 11 * z, fill=255)
        im.paste(sea, (round(a * z), round(up * z)), mask)
        bob = 0 if self.still else math.sin(now * 3) * 1.2
        button.creature(d, min(max(head, a + 13), c - 13) * z, (up - 6 + bob) * z, .82 * z, self.CLAY, self.DARK, self.playing, now, 0, .3, self.still)
        d.text(((a + 2) * z, (down + 11) * z), f"{self.at:.1f}″", font=self.fonts["time"], fill=self.INK, anchor="lm")
        d.text(((c - 2) * z, (down + 11) * z), f"{self.end:.1f}″", font=self.fonts["time"], fill=self.SOFT, anchor="rm")
        self.put(page, im, 0, y0)

    saving = False

    def save(self) -> None:
        try:
            self.write()
        except OSError:
            pass  # the button stays, so they can try again
        finally:
            self.saving = False

    def write(self) -> None:
        """Only this makes a file."""
        from PIL import Image
        d = Path(self.o["to"])
        d.mkdir(parents=True, exist_ok=True)
        some, size = [], (max(p.width for _, p in self.raw), max(p.height for _, p in self.raw))
        for _, p in self.raw:
            page = Image.new("RGB", size)
            page.paste(p, ((size[0] - p.width) // 2, (size[1] - p.height) // 2))
            some.append(page.quantize(128))
        gaps = [max(60, round((b[0] - a[0]) * 1000)) for a, b in zip(self.raw, self.raw[1:])] + [1500]
        some[0].save(d / time.strftime("%Y-%m-%d %H%M%S.gif"), save_all=True, append_images=some[1:], duration=gaps, loop=0)
        self.saved = str(d)


def show() -> None:
    import ctypes
    import os
    from ctypes import wintypes as w

    import card
    import fx
    import screen as s
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    o, u = json.load(sys.stdin), s.u
    at = w.POINT()
    u.GetCursorPos(ctypes.byref(at))
    x1, y1, x2, y2 = card.work_area(at.x, at.y)
    k = min(s.scale(at.x, at.y), (x2 - x1) / (780 + 2 * E), (y2 - y1) / (420 + 2 * E))  # a small screen with big letters: all of it a little smaller
    p = Player(o, k, fx.calm(), ((x2 - x1) / k, (y2 - y1) / k))
    layer = fx.Layer(round((p.W + 2 * E) * k), round((p.H + 2 * E) * k))
    layer.clicks, win = True, layer.win
    # a window like any other: it takes keys, stands in the taskbar and goes behind others
    u.SetWindowLongW(win, -20, u.GetWindowLongW(win, -20) & ~(0x20 | 0x80 | 0x8000000) | 0x40000)
    u.SetWindowLongW(win, -16, u.GetWindowLongW(win, -16) | 0x100)
    u.SetWindowPos(win, ctypes.c_void_p(-2), 0, 0, 0, 0, 0x13)
    u.SetWindowTextW(win, say("Τι έκανα τα τελευταία 30 δευτερόλεπτα", "What I did in the last 30 seconds"))
    big = Image.new("L", (layer.w * 2, layer.h * 2))
    ImageDraw.Draw(big).rounded_rectangle([v * k * 2 for v in (E, E, E + p.W, E + p.H)], 20 * k * 2, fill=255)
    m = big.resize((layer.w, layer.h), Image.Resampling.BOX)
    shape = Image.merge("RGB", (m,) * 3), ImageChops.lighter(m, m.filter(ImageFilter.GaussianBlur(9 * k)).point(lambda v: round(v * .5)))
    X, Y = round((x1 + x2 - layer.w) / 2), round((y1 + y2 - layer.h) / 2)
    born, left, held, grab, front = time.time(), 0.0, "", (0, 0), False
    while u.IsWindow(win):
        now, msg = time.time(), w.MSG()
        u.GetCursorPos(ctypes.byref(at))
        mx, my = (at.x - X) / k - E, (at.y - Y) / k - E
        p.over = held or (p.hit(mx, my) if u.WindowFromPoint(at) == win.value else "")
        while u.PeekMessageW(ctypes.byref(msg), win, 0, 0, 1):
            if msg.message == 0x201 and now - born > .4:
                px, py = ctypes.c_short(msg.lParam & 0xFFFF).value / k - E, ctypes.c_short(msg.lParam >> 16 & 0xFFFF).value / k - E
                hit = p.hit(px, py)
                u.SetForegroundWindow(win)
                if hit == "close":
                    left = left or now
                elif hit == "save":
                    if p.saved:
                        os.startfile(p.saved)
                    elif not p.saving:
                        p.saving = True
                        threading.Thread(target=p.save).start()  # it ends its file also when the window closes meanwhile
                elif hit:
                    p.click(hit, px)
                    held = "time" if hit == "time" else ""
                elif py < TOP:
                    held, grab = "move", (at.x - X, at.y - Y)
                u.SetCapture(win)
            elif msg.message == 0x202:
                held = ""
                u.ReleaseCapture()
            elif msg.message == 0x100:
                if msg.wParam == 0x20:
                    p.play()
                elif msg.wParam in (0x25, 0x27):
                    p.hop(1 if msg.wParam == 0x27 else -1)
                elif msg.wParam == 0x1B:
                    left = left or now
            u.DispatchMessageW(ctypes.byref(msg))
        if held and not u.GetAsyncKeyState(0x02 if u.GetSystemMetrics(23) else 0x01) & 0x8000:
            held = ""
        if held == "time":
            p.click("time", mx)
        elif held == "move":
            X, Y = at.x - grab[0], at.y - grab[1]
        come = 1.0 if p.still else fx.ease((now - born) / .5)
        out = 0.0 if not left else 1.0 if p.still else min(1.0, (now - left) / .2)
        if out >= 1:
            break
        im = Image.new("RGB", (layer.w, layer.h), p.DARK)
        im.paste(p.frame(now, born), (round(E * k), round(E * k)))
        r, g, b = ImageChops.multiply(im, shape[0]).split()
        layer.raw(Image.merge("RGBA", (b, g, r, shape[1])).tobytes(), X, Y + round((1 - come + out * .5) * 34 * k), come * (1 - out))
        if not front:
            u.SetForegroundWindow(win)
            front = True
        busy = p.playing or held or now - born < 2 or now - p.changed < 1.5 or now - p.since < 1 or left or p.over
        time.sleep(max(.003, (.016 if busy and not p.still else .06) - (time.time() - now)))
    layer.close()
