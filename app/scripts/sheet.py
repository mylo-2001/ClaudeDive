"""A window of ClaudeDive's own that says something and waits: the creature, words, one field or one picture, and buttons that fill like water. For keys.py and phone.py."""
from __future__ import annotations

import ctypes
import math
import time
import tkinter as tk

import button
import fx
import look
from PIL import Image, ImageDraw, ImageFont, ImageTk

PAPER, INK, SOFT, LINE, CLAY, DEEP, _ = look.PANEL
u = ctypes.windll.user32
mix = lambda a, b, t: tuple(round(p + (q - p) * t) for p, q in zip(a, b))
col = lambda c: "#%02x%02x%02x" % tuple(c[:3])


class Sheet:
    W = 440

    def __init__(self, title: str, text: str, buttons: list[tuple[str, str]], press, picture=None, secret: bool = False, most: float = 0, extra: float = 0):
        """buttons: (name, words), the last one is the main one. press(name) says True when the window may go."""
        import card
        at = ctypes.wintypes.POINT()
        u.GetCursorPos(ctypes.byref(at))
        x1, y1, x2, y2 = card.work_area(at.x, at.y)
        r = self.root = tk.Tk()
        r.withdraw()
        self.k, self.still, self.act, self.secret, self.picture, self.most = r.winfo_fpixels("1i") / 96, fx.calm(), press, secret, picture, most
        k = self.k
        self.fonts, self.words, self.warm, self.hot, self.down, self.out, self.shut, self.bad = {}, [], {}, "", "", 0.0, 0.0, 0.0
        y = self.lay(title, 92, 26, 19, INK, self.W - 120, True)
        y = max(self.lay(text, 92, y + 4, 13, SOFT, self.W - 120), 92) + 14
        self.field = self.shot = None
        self.extra_y, y = y, y + extra
        if picture is not None:
            side = round(picture.width / k)
            y += 10
            self.shot = (self.W - side) / 2, y, side
            y += side + 22
        if secret:
            self.field = 26, y, self.W - 52, 46
            y += 52
            self.note_y = y + 4
            y += 30
        self.spots, x = {}, self.W - 22
        for name, words in reversed(buttons):
            wide = max(120, self.font(14.5, True).getlength(words) / k + 44)
            x -= wide
            self.spots[name] = x, y, wide, 42, words
            x -= 10
        self.H = y + 62
        self.w, self.h = round(self.W * k), round(self.H * k)
        self.x, self.y = (x1 + x2 - self.w) // 2, (y1 + y2 - self.h) // 2
        r.title("ClaudeDive")
        r.overrideredirect(True)
        r.attributes("-topmost", True, "-alpha", 0.0)
        r.geometry(f"{self.w}x{self.h}+{self.x}+{self.y}")
        self.view = tk.Label(r, bd=0, highlightthickness=0)
        self.view.place(x=0, y=0)
        self.entry, self.note = None, ""
        if secret:
            fx1, fy, fw, fh = (v * k for v in self.field)
            self.entry = tk.Entry(r, show="•", font=("Consolas", 13), bg=col(self.well()), fg=col(INK), insertbackground=col(CLAY), insertwidth=2, relief="flat", bd=0, highlightthickness=0)
            self.entry.place(x=round(fx1 + 14 * k), y=round(fy + 9 * k), width=round(fw - 28 * k), height=round(fh - 18 * k))
            self.entry.bind("<Key>", lambda e: setattr(self, "note", ""))
        r.deiconify()
        r.update_idletasks()
        h = ctypes.c_void_p(u.GetAncestor(ctypes.c_void_p(r.winfo_id()), 2))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(h, 33, ctypes.byref(ctypes.c_int(2)), 4)
        self.view.bind("<Motion>", lambda e: self.over(e.x, e.y))
        self.view.bind("<Leave>", lambda e: self.over(-1, -1))
        self.view.bind("<Button-1>", self.push)
        self.view.bind("<B1-Motion>", self.drag)
        self.view.bind("<ButtonRelease-1>", self.free)
        main = buttons[-1][0]
        r.bind("<Return>", lambda e: self.press(main))
        for key in ("<Escape>", "<Alt-F4>"):
            r.bind(key, lambda e: (self.press("no"), "break")[1])
        self.born = self.then = time.time()
        r.after(120, lambda: (r.lift(), (self.entry or r).focus_force()))
        r.after(1, self.tick)

    def well(self) -> tuple:
        return mix(PAPER, LINE, .45)

    def font(self, size: float, bold: bool = False):
        key = size, bold
        if key not in self.fonts:
            self.fonts[key] = ImageFont.truetype("seguisb.ttf" if bold else "segoeui.ttf", round(size * self.k))
        return self.fonts[key]

    def lay(self, text: str, x: float, y: float, size: float, color, wide: float, bold: bool = False) -> float:
        f = self.font(size, bold)
        for part in text.split("\n"):
            line = ""
            for word in part.split():
                while f.getlength(word) > wide * self.k and len(word) > 1:  # a long address goes on in the next line
                    n = next(i for i in range(1, len(word) + 1) if f.getlength(word[:i + 1]) > wide * self.k)
                    self.words += [(line, x, y, size, color, bold)] if line else []
                    y += size * 1.4 if line else 0
                    line, word = "", (self.words.append((word[:n], x, y, size, color, bold)), word[n:])[1]
                    y += size * 1.4
                if line and f.getlength(f"{line} {word}") > wide * self.k:
                    self.words.append((line, x, y, size, color, bold))
                    line, y = word, y + size * 1.4
                else:
                    line = f"{line} {word}".strip()
            self.words.append((line, x, y, size, color, bold))
            y += size * 1.4
        return y

    def over(self, x: float, y: float) -> None:
        x, y = x / self.k, y / self.k
        self.hot = next((n for n, (a, b, c, d, _) in self.spots.items() if a <= x < a + c and b <= y < b + d), "")
        self.view.configure(cursor="hand2" if self.hot else "")

    def push(self, e) -> None:
        self.over(e.x, e.y)
        self.down, self.grab = self.hot or "move", (e.x, e.y)

    def drag(self, e) -> None:
        if self.down == "move":
            self.x, self.y = e.x_root - self.grab[0], e.y_root - self.grab[1]

    def free(self, e) -> None:
        self.over(e.x, e.y)
        if self.hot and self.hot == self.down:
            self.press(self.hot)
        self.down = ""

    def press(self, name: str) -> None:
        if self.out or time.time() - self.born < .4:
            return
        if name == "no" or self.act(name):
            self.out = time.time()

    def wrong(self, text: str) -> None:
        self.note, self.bad = text, time.time()

    def tick(self) -> None:
        now = time.time()
        dt, self.then = min(.05, now - self.then), now
        if self.most and now - self.born > self.most and not self.out:
            self.out = now
        step = 1.0 if self.still else min(1, dt * 14)
        for n in self.spots:
            self.warm[n] = self.warm.get(n, 0.0) + ((self.hot == n) - self.warm.get(n, 0.0)) * step
        self.shut += ((1.0 if self.entry and self.entry.get() else 0.0) - self.shut) * step
        grow = 1.0 if self.still else fx.glide((now - self.born) / .32)
        if self.out:
            grow = 0.0 if self.still else 1 - fx.glide((now - self.out) / .2)
            if grow <= .01:
                return self.root.destroy()
        shake = 0 if self.still or now - self.bad > .4 else math.sin((now - self.bad) * 45) * 7 * (1 - (now - self.bad) / .4)
        self.photo = ImageTk.PhotoImage(self.paint(now))
        self.view.configure(image=self.photo)
        self.root.geometry(f"+{round(self.x + shake * self.k)}+{self.y + round(16 * (1 - grow) * self.k)}")
        self.root.attributes("-alpha", grow)
        self.root.after(16 if self.hot or grow < 1 or shake or now - self.born < 1.5 else 40, self.tick)

    def more(self, im, d, piece, now: float) -> None:
        """What another window adds in its extra room."""

    def paint(self, now: float) -> Image.Image:
        k, z = self.k, self.k * 3
        im = Image.new("RGB", (self.w, self.h), PAPER)
        d = ImageDraw.Draw(im)
        for text, x, y, size, color, bold in self.words:
            d.text((x * k, y * k), text, font=self.font(size, bold), fill=color)

        def piece(x, y, wide, tall, draw) -> None:
            p = Image.new("RGB", (round(wide * k) * 3, round(tall * k) * 3), PAPER)
            draw(ImageDraw.Draw(p), p.width, p.height)
            im.paste(p.resize((p.width // 3, p.height // 3), Image.Resampling.BOX), (round(x * k), round(y * k)))

        def friend(d, W, H) -> None:
            size, x, y = 2.1 * z, W / 2, H / 2 + (0 if self.still else math.sin(now * 2.6) * 1.5 * z)
            button.creature(d, x, y, size, CLAY, PAPER, False, now, 0, .25, self.still)
            if self.shut > .02:  # while a key is being typed it does not look
                for a in (5.8, 16.3):
                    a = x + (a - 12) * size
                    d.rectangle((a, y - 4.7 * size, a + 2.1 * size, y + (-4.7 + 3.3 * self.shut) * size), fill=CLAY)
                    if self.shut > .8:
                        d.rectangle((a, y - 2.7 * size, a + 2 * size, y - 1.9 * size), fill=PAPER)
        piece(20, 20, 64, 62, friend)
        if self.shot:
            x, y, side = self.shot
            up = 1.0 if self.still else fx.glide((now - self.born - .15) / .8)

            def plate(d, W, H) -> None:
                d.rounded_rectangle((0, 0, W - 1, H - 1), 14 * z, fill=(255, 255, 255))
            piece(x - 10, y - 10, side + 20, side + 20, plate)
            p, top = self.picture.convert("RGB"), 0
            mask = Image.new("L", p.size)
            top = p.height * (1 - up)
            wave = 5 * k * math.sin(math.pi * up)
            ImageDraw.Draw(mask).polygon([(0, p.height), *((X, top + wave * math.sin(X / (14 * k) + now * 6)) for X in range(0, p.width + 4, 4)), (p.width, p.height)], fill=255)
            im.paste(p, (round(x * k), round(y * k)), None if up >= 1 else mask)
            if self.most:  # how long it is still open
                a, b = 26, self.W - 26
                rest = max(0.0, 1 - (now - self.born) / self.most)
                yy = y + side + 15
                d.rounded_rectangle((a * k, yy * k, b * k, (yy + 3) * k), 1.5 * k, fill=LINE)
                d.rounded_rectangle((a * k, yy * k, max(a + 3, a + (b - a) * rest) * k, (yy + 3) * k), 1.5 * k, fill=CLAY)
        if self.field:
            x, y, wide, tall = self.field

            def well(d, W, H) -> None:
                d.rounded_rectangle((0, 0, W - 1, H - 1), 12 * z, fill=self.well(), outline=CLAY if self.note or self.shut > .5 else mix(self.well(), INK, .35), width=round(1.6 * z))
            piece(x, y, wide, tall, well)
            if self.note:
                d.text((x * k + 2 * k, self.note_y * k), self.note, font=self.font(12.5), fill=INK)
        self.more(im, d, piece, now)
        main = list(self.spots)[0]
        for name, (x, y, wide, tall, words) in self.spots.items():
            t, first = self.warm.get(name, 0), name == main and name != "no"
            low, high = (DEEP, mix(DEEP, (0, 0, 0), .28)) if first else (PAPER, mix(PAPER, LINE, .62))

            def water(d, W, H, t=t, low=low, high=high, first=first) -> None:
                fill, mask = Image.new("RGB", (W, H), low), Image.new("L", (W, H))
                ImageDraw.Draw(mask).rounded_rectangle((2 * z, 2 * z, W - 2 * z, H - 2 * z), 11 * z, fill=255)
                if t > .01:
                    top, wave = H * (1 - t * 1.08), 0 if self.still else 3 * z * math.sin(math.pi * min(1, t))
                    ImageDraw.Draw(fill).polygon([(0, H), *((X, top + wave * math.sin(X / (9 * z) + now * 7)) for X in range(0, W + 1, 6)), (W, H)], fill=high)
                d._image.paste(fill, (0, 0), mask)
                if not first:
                    d.rounded_rectangle((2 * z, 2 * z, W - 2 * z, H - 2 * z), 11 * z, outline=mix(SOFT, LINE, .5), width=round(1.2 * z))
            piece(x, y, wide, tall, water)
            d.text(((x + wide / 2) * k, (y + tall / 2 - 1) * k), words, font=self.font(14.5, first), fill=(255, 255, 255) if first else INK, anchor="mm")
        return im
