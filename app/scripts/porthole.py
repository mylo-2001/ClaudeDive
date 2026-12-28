"""The porthole: what the hidden browser does, small and round-cornered like the window of a submarine, with a drop where it presses. A click makes it larger or small again. It shows; it steers nothing."""
from __future__ import annotations

import base64
import io
import json
import math
import queue
import sys
import threading
import time

import lang

say = lang.say
E = 24
SMALL, LARGE = (300, 202), (760, 511)


class Hole:
    def __init__(self, k: float, still: bool):
        from PIL import ImageFont
        self.k, self.still = k, still
        self.wide, self.pic, self.old, self.came, self.what, self.changed, self.mood, self.spot, self.hit = 0.0, None, None, 0.0, say("Ξεκινάω στα κρυφά", "Starting out of sight"), 0.0, "work", None, -9.0
        self.f = ImageFont.truetype("seguisb.ttf", round(13 * 2 * k))
        self.drop = [.5, .5]

    def size(self) -> tuple[int, int]:
        return tuple(round((a + (b - a) * self.wide) * self.k) for a, b in zip(SMALL, LARGE))

    def hear(self, m: dict, now: float) -> None:
        from PIL import Image
        if m.get("pic"):
            self.old, self.pic, self.came = self.pic, Image.open(io.BytesIO(base64.b64decode(m["pic"]))).convert("RGB"), now
        if m.get("say"):
            self.what, self.changed = m["say"], now
        if m.get("at"):
            self.spot, self.hit = (m["at"][0] / 1280, m["at"][1] / 860), now + .35
        if m.get("mood"):
            self.mood, self.changed = m["mood"], now

    def frame(self, now: float, dt: float):
        import button
        import fx
        from look import DARK, INK
        from menu import CLAY
        from PIL import Image, ImageDraw
        w, h = self.size()
        z, rim, bar = self.k * 2, round(9 * self.k), round(34 * self.k)
        page = Image.new("RGB", (w, h), (18, 62, 84))
        if self.pic:
            p = self.pic.resize((w, h), Image.Resampling.BILINEAR)
            if self.old and now - self.came < .3 and not self.still:
                p = Image.blend(self.old.resize((w, h), Image.Resampling.BILINEAR), p, fx.glide((now - self.came) / .3))
            page.paste(p, (0, 0))
        # the drop swims to where it is going to press
        if self.spot:
            for i in (0, 1):
                self.drop[i] += (self.spot[i] - self.drop[i]) * (1 if self.still else min(1, dt * 9))
        d = ImageDraw.Draw(page)
        x, y = self.drop[0] * w, self.drop[1] * h
        q = (now - self.hit) / .5
        if 0 <= q < 1 and not self.still:
            r = (6 + 20 * fx.ease(q)) * self.k
            d.ellipse((x - r, y - r, x + r, y + r), outline=tuple(round(a + (b - a) * q) for a, b in zip(CLAY, (255, 255, 255))), width=max(1, round(3 * (1 - q) * self.k)))
        if self.spot and self.mood == "work":
            r = 7 * self.k
            dot = Image.new("L", (round(r * 4), round(r * 4)))
            ImageDraw.Draw(dot).ellipse((r, r, 3 * r, 3 * r), fill=255)
            page.paste((214, 92, 58), (round(x - 2 * r), round(y - 2 * r)), dot)
            d.ellipse((x - r * .5, y - r * .6, x - r * .05, y - r * .15), fill=(255, 236, 220))
        # a little water at the bottom carries the words
        level = h - bar
        wave = 0 if self.still else 2.2 * self.k
        tone = (22, 120, 88) if self.mood == "done" else (110, 115, 128) if self.mood == "stop" else (20, 78, 104)
        sea = Image.new("L", (w, h))
        ImageDraw.Draw(sea).polygon([(0, h), *((X, level + wave * (math.sin(X / (22 * self.k) + now * 2.2) + .5 * math.sin(X / (10 * self.k) - now * 1.7))) for X in range(0, w + 8, 8)), (w, h)], fill=226)
        page.paste(tone, (0, 0), sea)
        strip = Image.new("RGB", (w * 2, bar * 2), tone)
        s = ImageDraw.Draw(strip)
        button.creature(s, 25 * z, bar * 1.04, .95 * z, CLAY, tone, self.mood == "work", now, 0, .3, self.still)
        t, up = self.what, 1.0 if self.still else fx.ease((now - self.changed) / .3)
        while t and self.f.getlength(t) > w * 2 - 62 * z:
            t = t[:-2].rstrip("… ") + "…"
        s.text((46 * z, bar * 1.04 + (1 - up) * 8 * z), t, font=self.f, fill=tuple(round(a + (b - a) * up) for a, b in zip(tone, (255, 255, 255))), anchor="lm")
        page.paste(strip.resize((w, bar), Image.Resampling.BOX).crop((0, round(6 * self.k), w, bar)), (0, h - bar + round(6 * self.k)))
        # the frame: a dark ring, a light edge and eight bolts
        W, H = w + 2 * rim, h + 2 * rim
        out = Image.new("RGB", (W * 2, H * 2), (52, 54, 60))
        o = ImageDraw.Draw(out)
        o.rounded_rectangle((3 * self.k, 3 * self.k, W * 2 - 3 * self.k, H * 2 - 3 * self.k), 34 * z, outline=(120, 124, 134), width=round(1.4 * z))
        out = out.resize((W, H), Image.Resampling.BOX)
        m = Image.new("L", (w * 2, h * 2))
        ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), 28 * z, fill=255)
        out.paste(page, (rim, rim), m.resize((w, h), Image.Resampling.BOX))
        o = ImageDraw.Draw(out)
        b, r = rim / 2, 1.9 * self.k
        for X, Y in ((W * .25, b), (W * .5, b), (W * .75, b), (W * .25, H - b), (W * .5, H - b), (W * .75, H - b), (b, H / 2), (W - b, H / 2)):
            o.ellipse((X - r, Y - r, X + r, Y + r), fill=(168, 172, 182))
        return out


def show() -> None:
    import ctypes
    from ctypes import wintypes as w

    import card
    import fx
    import screen as s
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    u = s.u
    got: queue.Queue = queue.Queue()
    threading.Thread(target=lambda: ([got.put(json.loads(x)) for x in sys.stdin], got.put(None)), daemon=True).start()
    at = w.POINT()
    u.GetCursorPos(ctypes.byref(at))
    x1, y1, x2, y2 = card.work_area(at.x, at.y)
    k = min(s.scale(at.x, at.y), (x2 - x1) / (LARGE[0] + 66), (y2 - y1) / (LARGE[1] + 66))
    h = Hole(k, fx.calm())
    pad = 2 * (E + 9)
    layer = fx.Layer(round((LARGE[0] + pad) * k), round((LARGE[1] + pad) * k))  # one window for both sizes, or it would blink
    layer.clicks, win = True, layer.win
    u.SetWindowLongW(win, -20, u.GetWindowLongW(win, -20) & ~0x20)
    u.SetWindowLongW(win, -16, u.GetWindowLongW(win, -16) | 0x100)
    X, Y = x2 - layer.w, y2 - layer.h
    born = last = time.time()
    goal, leave, masks = 0.0, 0.0, {}
    while True:
        now = time.time()
        dt, last = min(.05, now - last), now
        while not got.empty():
            x = got.get()
            if x is None:
                leave = leave or now + (0 if h.mood == "work" else 2.6)
            else:
                h.hear(x, now)
        msg = w.MSG()
        while u.PeekMessageW(ctypes.byref(msg), win, 0, 0, 1):
            if msg.message == 0x201:
                goal = 1.0 - goal
            u.DispatchMessageW(ctypes.byref(msg))
        h.wide = goal if h.still or abs(goal - h.wide) < .004 else h.wide + (goal - h.wide) * min(1, dt * 11)
        im = h.frame(now, dt)
        e = round(E * k)
        if im.size not in masks:
            if len(masks) > 4:
                masks.clear()
            big = Image.new("L", ((im.width + 2 * e), (im.height + 2 * e)))
            ImageDraw.Draw(big).rounded_rectangle((e, e, e + im.width - 1, e + im.height - 1), 37 * k, fill=255)
            m = big.filter(ImageFilter.GaussianBlur(.6))
            masks[im.size] = Image.merge("RGB", (m,) * 3), ImageChops.lighter(m, big.filter(ImageFilter.GaussianBlur(7 * k)).point(lambda v: round(v * .45)))
        body, shade = masks[im.size]
        page = Image.new("RGB", body.size)
        page.paste(im, (e, e))
        r, g, b = ImageChops.multiply(page, body).split()
        full = Image.new("RGBA", (layer.w, layer.h))
        full.paste(Image.merge("RGBA", (b, g, r, shade)), (layer.w - body.width, layer.h - body.height))
        come = 1.0 if h.still else fx.ease((now - born) / .45)
        out = 0.0 if not leave or now < leave else 1.0 if h.still else min(1.0, (now - leave) / .3)
        layer.raw(full.tobytes(), X, Y + round((1 - come + out) * 26 * k), come * (1 - out))
        if out >= 1:
            return
        time.sleep(max(.004, (.25 if h.still else .033 if now - h.came < .6 or now - h.hit < .6 or 0 < h.wide < 1 or now - born < 1 or now - h.changed < .5 else .07) - (time.time() - now)))


if __name__ == "__main__" and sys.argv[1:] == ["show"]:
    show()
