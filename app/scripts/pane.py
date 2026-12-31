"""Linux and Mac: a card at the creature for what does not fit in its bubble: the permissions, the routines, a long answer, a long question, a place for a code. As on Windows,
nothing of this needs a large window. It lives in the process of mate.py.
    {"id": "rights", "title": "...", "about": "...", "rows": [{"id": "look", "name": "...", "about": "...", "on": true | "del": true}], "text": "...", "ask": true, "fill": true, "secret": true}"""
from __future__ import annotations

import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import crab
import fx
import lang
import look
import veil
from field import glass, paper, rows_of

say = lang.say


class Pane:
    W, PAD = 420, 20

    def __init__(self, x: dict, k: float, still: bool, room: float):
        """room: how high it may be."""
        self.k, self.still, self.born, self.end, self.page, self.over, self.key = k, still, time.time(), 0.0, 0, "", None
        self.big, self.mid, self.small = (ImageFont.truetype(fx.FONT, round(n * k) * 2) for n in (16.5, 14, 12.5))
        self.w, self.out, self.type, self.layer, self.used = round(self.W * k), [], None, None, time.time()
        self.fill(x, room)

    def fill(self, x: dict, room: float) -> None:
        k = self.k
        self.x, self.id = x, str(x.get("id"))
        wide = (self.W - 2 * self.PAD) * k * 2
        self.about = rows_of(str(x["about"]), self.small, wide) if x.get("about") else []
        self.top = 52 * k + len(self.about) * 17 * k + (8 * k if self.about else 0)
        self.foot = 54 * k if x.get("ask") or x.get("fill") else 14 * k
        parts = []  # (height, what)
        for r in x.get("rows") or []:
            about = rows_of(str(r.get("about") or ""), self.small, wide - 64 * k * 2) if r.get("about") else []
            parts.append(((28 + 17 * len(about) + 12) * k, (r, about)))
        for t in rows_of(str(x["text"]), self.mid, wide) if x.get("text") else []:
            parts.append((21 * k, t))
        if x.get("fill"):
            parts.append((46 * k, None))
        room = max(room, self.top + self.foot + 120 * k)
        self.pages, tall = [[]], 0.0
        for high, what in parts:
            if self.pages[-1] and self.top + tall + high + self.foot + 30 * k > room:
                self.pages.append([])
                tall = 0.0
            self.pages[-1].append((high, what))
            tall += high
        self.page = min(self.page, len(self.pages) - 1)
        self.seen = {self.page}
        body = max(sum(h for h, _ in p) for p in self.pages)
        self.h = round(self.top + body + self.foot + (30 * k if len(self.pages) > 1 else 0))
        self.spots()
        self.key = None

    def spots(self) -> None:
        """The places that can be pressed: name -> (left, top, right, bottom)."""
        k, w, h = self.k, self.w, self.h
        self.at = {"close": (w - 44 * k, 10 * k, w - 12 * k, 42 * k)}
        y = self.top
        for high, what in self.pages[self.page]:
            if isinstance(what, tuple):
                r = what[0]
                if r.get("go"):
                    self.at[f"go:{r['id']}"] = (10 * k, y, w - 10 * k, y + high)
                elif isinstance(r.get("on"), bool):
                    self.at[f"on:{r['id']}"] = (10 * k, y, w - 10 * k, y + high)
                elif r.get("del"):
                    self.at[f"del:{r['id']}"] = (w - 56 * k, y, w - 14 * k, y + 34 * k)
            y += high
        if self.x.get("ask") or self.x.get("fill"):
            self.at["yes"], self.at["no"] = (w - 190 * k, h - 46 * k, w - 104 * k, h - 12 * k), (w - 96 * k, h - 46 * k, w - 14 * k, h - 12 * k)
        if len(self.pages) > 1:
            y = h - self.foot - 26 * k
            self.at["back"], self.at["next"] = (self.PAD * k, y, (self.PAD + 40) * k, y + 26 * k), (w - (self.PAD + 40) * k, y, w - self.PAD * k, y + 26 * k)

    def hit(self, x: float, y: float) -> str:
        return next((n for n, (a, b, c, d) in self.at.items() if a <= x < c and b <= y < d), "")

    def press(self, name: str) -> None:
        kind, _, one = name.partition(":")
        if name in ("back", "next"):
            self.page = (self.page + (1 if name == "next" else -1)) % len(self.pages)
            self.seen.add(self.page)
            self.spots()
        elif kind == "on":
            row = next(r for r in self.x["rows"] if str(r["id"]) == one)
            row["on"] = not row["on"]
            self.out.append({"k": "pane", "id": self.id, "row": one, "on": row["on"]})
        elif kind == "go":
            self.out.append({"k": "pane", "id": self.id, "row": one, "go": True})
            self.leave()
        elif kind == "del":
            self.out.append({"k": "pane", "id": self.id, "row": one, "del": True})
        elif name == "yes" and self.x.get("ask") and len(self.seen) < len(self.pages):  # a yes counts only when all of the question was shown
            self.page = next(i for i in range(len(self.pages)) if i not in self.seen)
            self.seen.add(self.page)
            self.spots()
        elif name == "yes" and self.x.get("fill"):
            if self.type and self.type.text.strip():
                self.out.append({"k": "pane", "id": self.id, "text": self.type.text.strip()[:500]})
                self.leave()
        elif name in ("yes", "no", "close"):
            self.out.append({"k": "pane", "id": self.id, "yes": name == "yes"} if self.x.get("ask") or self.x.get("fill") else {"k": "pane", "id": self.id, "closed": True})
            self.leave()
        self.key = None

    def leave(self) -> None:
        self.end = self.end or time.time()

    def tick(self, x: float, y: float, cursor) -> bool:
        """x, y: its upper left corner. False: it is closed."""
        now, x, y = time.time(), round(x), round(y)
        if not self.layer or (self.layer.w, self.layer.h) != (self.w, self.h):
            old, self.layer = self.layer, None
            old and old.close()
            if self.x.get("fill"):
                k, top = self.k, self.top
                self.type = self.layer = veil.Typing(self.w, self.h, (0, 0, self.w, self.h), (round((self.PAD + 10) * k), round(top + 8 * k), round((self.W - 2 * self.PAD - 20) * k), round(24 * k)),
                                                     15 * k, look.INK[:3], self.x.get("secret") is True)
                self.type.show_text(False)
            else:
                self.layer = fx.Layer(self.w, self.h, (0, 0, self.w, self.h))
        for kind, ex, ey in self.layer.events:
            if kind == "down" and now - self.born > .5 and not self.end:  # a click may have been meant for what was there before
                self.used = now
                if name := self.hit(ex, ey):
                    self.press(name)
                elif self.type:
                    self.type.focus()
        self.layer.events.clear()
        for name in self.type.keys[:] if self.type else ():
            if name in ("enter", "escape"):
                self.press("yes" if name == "enter" else "no")
        self.type and self.type.keys.clear()
        inside = 0 <= cursor.x - x < self.w and 0 <= cursor.y - y < self.h
        if inside or self.x.get("ask") or self.x.get("fill"):
            self.used = now
        if now - self.used > 60:  # nobody looks at it any more
            self.leave()
        self.over = self.hit(cursor.x - x, cursor.y - y) if inside else ""
        come = 1.0 if self.still else fx.glide(min(1, (now - self.born) / .32))
        if self.end:
            come = 0.0 if self.still else 1 - fx.glide(min(1, (now - self.end) / .2))
            if come <= .01:
                self.close()
                return False
        t = self.type.text if self.type else ""
        blink = int(now * 1.8) % 2 if self.type and self.type.has() else 1
        key = x, y, round(come, 2), self.over, self.page, t, blink
        if key != self.key:
            self.key = key
            self.layer.put(*glass(*paper(self.draw(t, blink), (self.w, self.h)), .06, .18), x, round(y + (1 - come) * 14 * self.k), come)
            if self.type and come > .97 and not self.type.shown_text:
                self.type.show_text(True)
                self.type.shown_text = True
                self.type.focus()
        else:
            self.layer.pump()
        return True

    def draw(self, t: str = "", blink: int = 1) -> Image.Image:
        z, W, H, pad = self.k * 2, self.w * 2, self.h * 2, self.PAD * self.k * 2
        im = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(im)
        hot = lambda n: self.over == n
        d.rounded_rectangle((z, z, W - z, H - z), 18 * z, fill=(*look.DARK, 255), outline=(*look.HIGH, 255), width=round(1.4 * z))
        crab.creature(d, pad + 9 * z, 27 * z, .86 * z, (*crab.SKIN, 255), look.DARK, False, 0, 0, 0, True)
        d.text((pad + 28 * z, 27 * z), str(self.x.get("title") or "ClaudeDive")[:44], font=self.big, fill=(*look.INK, 255), anchor="lm")
        cx, cy, q = W - 28 * z, 26 * z, 4 * z
        d.ellipse((cx - 13 * z, cy - 13 * z, cx + 13 * z, cy + 13 * z), fill=(*(look.HIGH if hot("close") else look.LOW), 255))
        for s in (1, -1):
            d.line((cx - q, cy - q * s, cx + q, cy + q * s), fill=(*look.INK, 255), width=round(1.7 * z))
        for i, s in enumerate(self.about):
            d.text((pad, 50 * z + (i + .5) * 17 * z), s, font=self.small, fill=(*look.SOFT, 255), anchor="lm")
        y = self.top * 2
        for high, what in self.pages[self.page]:
            high *= 2
            if isinstance(what, tuple):
                r, about = what
                if hot(f"on:{r['id']}") or hot(f"go:{r['id']}"):
                    d.rounded_rectangle((10 * z, y, W - 10 * z, y + high - 4 * z), 11 * z, fill=(*look.LOW, 255))
                d.text((pad, y + 15 * z), str(r["name"])[:46], font=self.mid, fill=(*look.INK, 255), anchor="lm")
                for i, s in enumerate(about):
                    d.text((pad, y + 28 * z + (i + .5) * 17 * z), s, font=self.small, fill=(*look.SOFT, 255), anchor="lm")
                if isinstance(r.get("on"), bool):  # a switch: its place says it, not only its colour
                    a, b, on = W - pad - 40 * z, y + 6 * z, r["on"]
                    d.rounded_rectangle((a, b, a + 40 * z, b + 22 * z), 11 * z, fill=(*(crab.CLAY if on else look.LOW), 255), outline=(*(crab.CLAY if on else look.SOFT), 255), width=round(1.2 * z))
                    c = a + (29 if on else 11) * z
                    d.ellipse((c - 7.5 * z, b + 3.5 * z, c + 7.5 * z, b + 18.5 * z), fill=(255, 255, 255, 255))
                elif r.get("del"):
                    a, b, q = W - pad - 14 * z, y + 16 * z, 4 * z
                    if hot(f"del:{r['id']}"):
                        d.ellipse((a - 13 * z, b - 13 * z, a + 13 * z, b + 13 * z), fill=(*look.LOW, 255))
                    for s in (1, -1):
                        d.line((a - q, b - q * s, a + q, b + q * s), fill=(*look.INK, 255), width=round(1.6 * z))
            elif what is None:
                d.rounded_rectangle((pad, y, W - pad, y + 40 * z), 11 * z, fill=(*look.LOW, 255), outline=(*look.HIGH, 255), width=round(1.4 * z))
                if self.type and not self.type.native:
                    shown = "•" * len(t) if self.x.get("secret") else t
                    while shown and self.mid.getlength(shown) > W - 2 * pad - 24 * z:
                        shown = shown[1:]
                    d.text((pad + 12 * z, y + 20 * z), shown, font=self.mid, fill=(*look.INK, 255), anchor="lm")
                    if not blink:
                        c = pad + 13 * z + self.mid.getlength(shown)
                        d.line((c, y + 11 * z, c, y + 29 * z), fill=(*crab.SKIN, 255), width=round(1.4 * z))
            else:
                d.text((pad, y + high / 2), what, font=self.mid, fill=(*look.INK, 255), anchor="lm")
            y += high
        for name, words in (("yes", say("Εντάξει", "OK") if self.x.get("fill") else say("Ναι", "Yes") if len(self.seen) == len(self.pages) else say("Πιο κάτω", "More")), ("no", say("Άκυρο", "Cancel") if self.x.get("fill") else say("Όχι", "No"))):
            if name in self.at:
                main, box = name == "yes", [v * 2 for v in self.at[name]]
                d.rounded_rectangle(box, 11 * z, fill=((186, 82, 50, 255) if hot(name) else (176, 74, 44, 255)) if main else (*(look.HIGH if hot(name) else look.LOW), 255))
                d.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), words, font=self.mid, fill=(255, 255, 255, 255), anchor="mm")
        if len(self.pages) > 1:
            for name, s in (("back", 1), ("next", -1)):
                a, b, c, e = (v * 2 for v in self.at[name])
                d.rounded_rectangle((a, b, c, e), 9 * z, fill=(*(look.HIGH if hot(name) else look.LOW), 255))
                m, n, q = (a + c) / 2, (b + e) / 2, 4 * z
                d.line([(m + q * s * .5, n - q), (m - q * s * .5, n), (m + q * s * .5, n + q)], fill=(*look.INK, 255), width=round(1.7 * z), joint="curve")
            d.text((W / 2, (self.at["back"][1] + self.at["back"][3])), f"{self.page + 1}/{len(self.pages)}", font=self.small, fill=(*look.SOFT, 255), anchor="mm")
        return im

    def close(self) -> None:
        self.layer and self.layer.close()
        self.layer = self.type = None
