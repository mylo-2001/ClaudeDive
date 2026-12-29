"""Linux and Mac: the small place to type at the creature, as on Windows. It grows out of the creature, "/" opens the list of commands, and it folds again when nobody uses it.
And the bubble with a question, with yes and no in it. Both live in the process of mate.py."""
from __future__ import annotations

import math
import re
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import crab
import fx
import lang
import look
import menu
import term
import veil

say = lang.say


def glass(rgb: np.ndarray, alpha: np.ndarray, top: float = .2, much: float = .3) -> tuple[np.ndarray, np.ndarray]:
    """On the Mac it is glass: what is behind it comes through, and light lies along its upper part."""
    if fx.GLASS:
        y = np.linspace(0, 1, len(alpha), dtype=np.float32)[:, None]
        light = np.exp(-((y - top) / .13) ** 2) * much * alpha
        rgb, alpha = (rgb + (alpha[..., None] - rgb) * (light / np.maximum(alpha, 1e-3))[..., None]) * .8, alpha * .8
        low = np.exp(-((y - .93) / .05) ** 2) * .16 * alpha  # and a thin one along the lower edge
        rgb, alpha = rgb * (1 - low[..., None]) + low[..., None], alpha + low * (1 - alpha)
    return term.scan(rgb, alpha) if fx.TERM else (rgb, alpha)


def paper(im: Image.Image, size: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
    a = np.asarray(im.resize(size, Image.Resampling.BOX), np.float32) / 255
    return a[..., :3] * a[..., 3:], a[..., 3]


class Field:
    W, H = 372, 44

    def __init__(self, k: float, still: bool, rows: list[list]):
        self.k, self.still, self.w, self.h = k, still, round(self.W * k), round(self.H * k)
        box = (round(44 * k), round(11 * k), self.w - round(86 * k), round(23 * k))
        self.box = box
        self.type = veil.Typing(self.w, self.h, (0, 0, self.w, self.h), box, 15 * k, look.INK[:3])
        self.type.show_text(False)
        self.font = ImageFont.truetype(term.mono() if fx.TERM else fx.FONT, round((14 if fx.TERM else 15) * k) * 2)
        self.menu, self.old = menu.Menu(k, still), []
        self.menu.fill(rows)
        self.born = self.used = time.time()
        self.end, self.ready, self.closed, self.was, self.key, self.roll = 0.0, False, "", "", None, 0.0
        self.out: list[dict] = []

    # ---- what stands in it
    def take(self, name: str) -> None:
        row = next((x for x in self.menu.have or [] if x[0] == name), None)
        if row and len(row) > 3 and not row[3]:
            return self.send(f"/{name}")
        self.type.text = f"/{name} "

    def send(self, t: str) -> None:
        self.old.append(t)
        self.type.text = ""
        self.out.append({"k": "text", "text": t[:2000]})
        self.leave()

    def leave(self) -> None:
        self.end = self.end or time.time()

    def press(self, name: str) -> None:
        t = self.type.text
        on = self.menu.on and self.menu.rows
        if name in ("up", "down") and on:
            self.menu.step(1 if name == "down" else -1)
        elif name == "up" and self.old:
            self.type.text = self.old[-1]
        elif name == "tab" and on:
            self.take(self.menu.chosen())
        elif name == "escape":
            if self.menu.on:
                self.closed = t
            else:
                self.leave()
        elif name == "enter" and t.strip():
            if on and " " not in t:
                return self.take(self.menu.chosen())
            m = re.fullmatch(r"/(\S+)\s*", t)
            row = m and next((x for x in self.menu.have or [] if x[0] == m[1]), None)
            if not (row and len(row) > 3 and row[3]):  # a command that still needs words: they stay
                self.send(t.strip())

    def list(self) -> None:
        t = self.type.text
        if t != self.closed:
            self.closed = ""
        if self.closed or self.end:
            return self.menu.show(None)
        if m := re.fullmatch(r"/(\S*)", t):
            return self.menu.show(m[1])
        if (m := re.fullmatch(r"/(\S+)\s+", t)) and any(x[0] == m[1] for x in self.menu.have or []):
            return self.menu.show("", say("Γράψε τώρα τι να κάνει", "Now type what it should do"))
        self.menu.show(None)

    # ---- each frame
    def tick(self, x: float, y: float, up: bool, on: bool, level: float, cursor) -> bool:
        """x, y: its upper left corner. up: the list opens over it. False: it is closed."""
        now, k = time.time(), self.k
        grow = 1.0 if self.still else fx.glide(min(1, (now - self.born) / .34))
        if self.end:
            grow = 0.0 if self.still else 1 - fx.glide(min(1, (now - self.end) / .2))
            if grow <= .01 and not self.menu.grow:
                self.close()
                return False
        for kind, ex, _ in self.type.events:
            if kind == "down":
                if ex > self.w - 38 * k:
                    self.leave()
                else:
                    self.type.focus()
        self.type.events.clear()
        for name in self.type.keys[:]:
            self.press(name)
        self.type.keys.clear()
        t = self.type.text
        if t != self.was:
            if t and not self.was:
                self.out.append({"k": "typing"})
            self.was, self.used = t, now
        if self.type.has() or t or on:
            self.used = now
        if now - self.used > 4:
            self.leave()
        self.list()
        self.paint(round(x), round(y), grow, now, on, level)
        if grow > .97 and not self.ready and not self.end:
            self.ready = True
            self.type.show_text(True)
            self.type.focus()
        if self.end:
            self.type.show_text(False)
        a = veil.work_area(x, y)
        got = self.menu.tick(x + self.w, y + self.h + 6 * k, y - 6 * k, 0 if up else a[3], cursor)
        if got and not self.end:
            self.take(got)
            self.type.focus()
        return True

    def paint(self, x: int, y: int, grow: float, now: float, on: bool, level: float) -> None:
        t, mark = self.type.text, getattr(self.type, "mark", 0)
        blink = int(now * 1.8) % 2 if self.type.has() else 0
        key = x, y, round(grow, 2), t, mark, blink, on, self.type.has(), round(now * 24) if on and not self.still else 0
        if key == self.key:
            return self.type.pump()
        self.key = key
        z, W, H = self.k * 2, self.w * 2, self.h * 2
        im = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(im)
        half = (H + (W - H) * grow) / 2
        live = fx.tint("listen", 0 if self.still else now)[1] if on else look.HIGH
        if fx.TERM:
            term.plate(d, (W / 2 - half + z, z, W / 2 + half - z, H - z), live, 1.3 * z, z)
        else:
            d.rounded_rectangle((W / 2 - half + z, z, W / 2 + half - z, H - z), (H - 2 * z) / 2, fill=(*look.DARK, 255), outline=(*live, 255), width=round(1.5 * z))
        if grow > .9:
            crab.creature(d, 24 * z, H / 2, .86 * z, (*crab.SKIN, 255), look.DARK, on, now, 0, level, self.still)
            a, _, wide, _ = (v * 2 for v in self.box)
            if not t:
                hint = say("Μίλα ή γράψε", "Talk or type") if on else say("Γράψε, ή / για τις εντολές", "Type, or / for the commands")
                d.text((a + 2 * z, H / 2), hint, font=self.font, fill=(*look.SOFT, 255), anchor="lm")
            elif not self.type.native:
                at = self.font.getlength(t[:mark])
                self.roll = min(max(self.roll, at - wide + 4 * z), at)
                line = Image.new("RGBA", (round(wide + 4 * z), H))
                ImageDraw.Draw(line).text((2 * z - self.roll, H / 2), t, font=self.font, fill=(*look.INK, 255), anchor="lm")
                im.alpha_composite(line, (round(a), 0))
            if not self.type.native and self.type.has() and not blink:
                c = a + 2 * z + self.font.getlength(t[:mark]) - self.roll
                d.line((c + (3.5 * z if fx.TERM else 0), H / 2 - 9 * z, c + (3.5 * z if fx.TERM else 0), H / 2 + 9 * z), fill=(*(term.TEAL if fx.TERM else crab.SKIN), 150 if fx.TERM and t[mark:] else 255), width=round((7 if fx.TERM else 1.4) * z))
            if on:
                (term.bars if fx.TERM else crab.dots)(d, W - (40 if fx.TERM else 52) * z, H / 2, z, level, now, self.still, (*live, 255))
            c, q = W - 22 * z, 3.4 * z
            if fx.TERM:
                for s in (-1, 1):  # [x]
                    d.line([(c + 6 * s * z, H / 2 - 8 * z), (c + 9 * s * z, H / 2 - 8 * z), (c + 9 * s * z, H / 2 + 8 * z), (c + 6 * s * z, H / 2 + 8 * z)], fill=(*term.DIM, 255), width=round(1.4 * z))
            else:
                d.ellipse((c - 11 * z, H / 2 - 11 * z, c + 11 * z, H / 2 + 11 * z), fill=(*look.LOW, 255))
            for s in (1, -1):
                d.line((c - q, H / 2 - q * s, c + q, H / 2 + q * s), fill=(*look.INK, 255), width=round(1.6 * z))
        self.type.put(*glass(*paper(im, (self.w, self.h)), .16, .3), x, y, min(1, grow * 1.5))

    def close(self) -> None:
        self.type.close()
        if self.menu.layer:
            self.menu.layer.close()
            self.menu.layer = None


def rows_of(text: str, font, room: float) -> list[str]:
    """All of the words in lines. Nothing is left out: a word that is too long goes on in the next line."""
    out = []
    for part in text.split("\n"):
        row = ""
        for w in part.split():
            while font.getlength(w) > room:
                n = next(i for i in range(len(w), 0, -1) if i == 1 or font.getlength(w[:i]) <= room)
                out, row, w = [*out, *([row] if row else []), w[:n]], "", w[n:]
            if row and font.getlength(f"{row} {w}") > room:
                out, row = [*out, row], w
            else:
                row = f"{row} {w}".strip()
        out.append(row)
    return out


class Ask:
    """A question at the creature. Only a press on yes is a yes, and not in the first moment: a click may have been meant for what was there before."""
    MOST = 11

    def __init__(self, text: str, k: float, still: bool, font):
        self.k, self.still, self.born, self.layer, self.over, self.key = k, still, time.time(), None, "", None
        self.rows, self.font = rows_of(text, font, 320 * k * 2), font
        self.fits = len(self.rows) <= self.MOST
        self.line = round(21 * k)
        self.w, self.h = round(356 * k), len(self.rows) * self.line + round(74 * k)
        self.end, self.got = 0.0, None

    def boxes(self) -> dict[str, tuple]:
        k, y = self.k, self.h - 48 * self.k
        return {"yes": (self.w - 170 * k, y, self.w - 94 * k, y + 34 * k), "no": (self.w - 86 * k, y, self.w - 14 * k, y + 34 * k)}

    def tick(self, x: float, y: float, cursor) -> bool | None:
        now = time.time()
        self.layer = self.layer or fx.Layer(self.w, self.h, (0, 0, self.w, self.h))
        hit = lambda a, b: next((n for n, (l, t, r, d) in self.boxes().items() if l <= a < r and t <= b < d), "")
        for kind, ex, ey in self.layer.events:
            if kind == "down" and now - self.born > .7 and (name := hit(ex, ey)):
                self.got = name == "yes"
        self.layer.events.clear()
        self.over = hit(cursor.x - x, cursor.y - y)
        come = 1.0 if self.still else fx.ease(min(1, (now - self.born) / .35))
        key = round(come, 2), self.over, round(x), round(y)
        if key != self.key:
            self.key, z = key, self.k * 2
            im = Image.new("RGBA", (self.w * 2, self.h * 2))
            d = ImageDraw.Draw(im)
            ink, quiet = ((*term.TEXT, 255), ((24, 74, 84, 255), (18, 58, 66, 255))) if fx.TERM else ((45, 42, 40, 255), ((226, 224, 220, 255), (240, 238, 234, 255)))
            if fx.TERM:
                term.plate(d, (0, 0, self.w * 2 - 1, self.h * 2 - 1), crab.CLAY, 1.6 * z, z)
            else:
                d.rounded_rectangle((0, 0, self.w * 2 - 1, self.h * 2 - 1), 16 * z, fill=(255, 255, 255, 255), outline=(*crab.CLAY, 255), width=round(1.6 * z))
            for i, t in enumerate(self.rows):
                d.text((18 * z, 14 * z + (i + .5) * self.line * 2), t, font=self.font, fill=ink, anchor="lm")
            for name, (a, b, c, e) in self.boxes().items():
                main, hot = name == "yes", self.over == name
                d.rounded_rectangle([v * 2 for v in (a, b, c, e)], 11 * z, fill=((186, 82, 50, 255) if hot else (176, 74, 44, 255)) if main else quiet[0 if hot else 1])
                d.text((a + c, b + e), say("Ναι", "Yes") if main else say("Όχι", "No"), font=self.font, fill=(255, 255, 255, 255) if main else ink, anchor="mm")
            self.layer.put(*paper(im, (self.w, self.h)), round(x), round(y + (1 - come) * 12 * self.k), come)
        else:
            self.layer.pump()
        return self.got

    def close(self) -> None:
        self.layer and self.layer.close()
        self.layer = None
