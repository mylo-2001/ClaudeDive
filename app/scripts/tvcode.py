"""The window for the code that the TV shows: a small TV, six places, and the creature that jumps into the screen when it is right. The code goes to the program that opened the window and nowhere else."""
from __future__ import annotations

import json
import math
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import lang

say = lang.say


def ask(name: str, check, going) -> bool:
    """check(code) says True when the TV took it. False when the person closed the window or the time was over."""
    import screen as s
    p = s.tie(subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "show"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", creationflags=0x08000000))
    q: queue.Queue = queue.Queue()
    threading.Thread(target=lambda: ([q.put(x.strip()) for x in p.stdout], q.put(None)), daemon=True).start()

    def tell(x: str) -> None:
        try:
            p.stdin.write(x + "\n")
            p.stdin.flush()
        except (OSError, ValueError):
            pass
    tell(json.dumps({"name": name}))
    end = time.time() + 240
    try:
        while time.time() < end and going():
            try:
                code = q.get(timeout=.2)
            except queue.Empty:
                continue
            if code is None:
                return False
            if re.fullmatch(r"[0-9A-F]{6}", code):
                if check(code):
                    tell("right")
                    return True
                tell("wrong")
        tell("over")
        return False
    except (OSError, ValueError):
        tell("over")
        raise
    finally:
        try:
            p.stdin.close()  # the window says its last word and goes by itself
        except (OSError, ValueError):
            pass
        p.stdin = None


def show() -> None:
    import button
    import fx
    import sheet
    from PIL import Image, ImageDraw
    from sheet import CLAY, INK, LINE, PAPER, SOFT, mix
    TEAL, RED = (28, 140, 116), (200, 62, 46)
    first = json.loads(sys.stdin.readline())
    news: queue.Queue = queue.Queue()
    threading.Thread(target=lambda: [news.put(x.strip()) for x in sys.stdin], daemon=True).start()

    class Code(sheet.Sheet):
        TV, CELLS = 176, 74

        def __init__(self):
            self.code, self.born_at, self.state, self.since, self.line, self.line_at = "", [0.0] * 6, "write", time.time(), say("Τον δείχνει τώρα στην οθόνη της", "It is on its screen now"), 0.0
            super().__init__(say("Τι κωδικό βλέπεις;", "Which code do you see?"),
                             say(f"Κοίτα την τηλεόραση ({first['name'][:40]}) και γράψε εδώ τους 6 χαρακτήρες.", f"Look at the TV ({first['name'][:40]}) and type the 6 characters here."),
                             [("no", say("Άκυρο", "Cancel"))], lambda _: True, extra=self.TV + self.CELLS + 40)
            self.root.bind("<Key>", self.key)
            self.root.bind("<Return>", lambda e: None)
            self.root.bind("<Control-v>", self.paste)

        def key(self, e) -> None:
            if self.state != "write" or e.state & 4:
                return
            if e.keysym == "BackSpace":
                self.code = self.code[:-1]
            else:
                # Greek keys give Greek letters for the same places of the keyboard
                self.put(e.char.upper().translate(str.maketrans("ΑΒΨΔΕΦ", "ABCDEF")))

        def paste(self, _) -> str:
            try:
                text = self.root.clipboard_get()
            except Exception:  # noqa: BLE001 - nothing to paste
                text = ""
            if self.state == "write" and re.fullmatch(r"[0-9A-Fa-f]{6}", text.strip()):
                self.code = ""
                self.put(text.strip().upper())
            return "break"

        def put(self, some: str) -> None:
            for c in some:
                if c in "0123456789ABCDEF" and len(self.code) < 6:
                    self.born_at[len(self.code)] = time.time()
                    self.code += c
            if len(self.code) == 3:
                self.word(say("Οι μισοί μπήκαν στο νερό!", "Half of them are in the water!"))
            if len(self.code) == 6:
                self.turn("check", say("Ρωτάω την τηλεόραση…", "Asking the TV…"))
                print(self.code, flush=True)

        def word(self, text: str) -> None:
            self.line, self.line_at = text, time.time()

        def turn(self, state: str, text: str) -> None:
            self.state, self.since = state, time.time()
            self.word(text)

        def tick(self) -> None:
            while not news.empty():
                x = news.get()
                if x == "wrong":
                    self.turn("wrong", say("Δεν είναι αυτός. Ρίξε άλλη μια ματιά!", "Not this one. Take another look!"))
                    self.bad = time.time()
                elif x == "right":
                    self.turn("right", say("Συνδεθήκαμε! Πες «άνοιξε το Netflix στην τηλεόραση»", "Connected! Say “open Netflix on the TV”"))
                    self.root.after(3600, lambda: self.press("no"))
                elif x == "over":
                    self.turn("over", say("Ο κωδικός έληξε. Γράψε /τηλεόραση για νέο", "The code is over. Write /tv for a new one"))
                    self.root.after(3600, lambda: self.press("no"))
            if self.state == "wrong" and time.time() - self.since > .9:
                self.code, self.state = "", "write"
            super().tick()

        def more(self, im, d, piece, now: float) -> None:
            k, z, top = self.k, self.k * 3, self.extra_y
            age, wide, tall = now - self.since, 250, 146
            fill = 0.0 if self.state != "right" else 1.0 if self.still else fx.glide(age / .9)

            def tv(d, W, H) -> None:
                mid = W / 2
                d.rounded_rectangle((0, 0, W - 1, tall * z), 13 * z, fill=(34, 34, 38))
                d.polygon([(mid - 46 * z, (tall + 13) * z), (mid - 34 * z, tall * z), (mid + 34 * z, tall * z), (mid + 46 * z, (tall + 13) * z)], fill=(58, 58, 64))
                box = 7 * z, 7 * z, W - 7 * z, (tall - 7) * z
                w, h = round(box[2] - box[0]), round(box[3] - box[1])
                glass = Image.new("RGB", (w, h), (18, 62, 84))
                g = ImageDraw.Draw(glass)
                wave = 0 if self.still else 3 * z
                level = h * (.8 - .74 * fill)
                for lag, tone in ((1.7, mix((18, 62, 84), TEAL, .55)), (0, TEAL if fill else (28, 112, 134))):
                    g.polygon([(0, h), *((x, level - lag * 3 * z + wave * (math.sin(x / (17 * z) + now * 2 + lag) + .5 * math.sin(x / (8 * z) - now * 1.6))) for x in range(0, w + 8, 8)), (w, h)], fill=tone)
                if self.state == "right":
                    j = 1.0 if self.still else fx.glide((age - .25) / .7)
                    if j > 0:
                        hop = 0 if self.still else abs(math.sin(now * 5)) * 7 * z * (age < 3)
                        button.creature(g, w / 2, h / 2 + (1 - j) * h - hop, 3.1 * z, CLAY, TEAL, True, now, 0, .3, self.still)
                else:  # six places on the screen that take the light one after the other: here is where the code stands
                    for i in range(6):
                        x = w / 2 + (i - 2.5) * 27 * z
                        glow = .5 if self.still else .5 + .5 * math.sin(now * 3.2 - i * .8)
                        up = 0 if self.still else math.sin(now * 3.2 - i * .8) * 2 * z
                        g.rounded_rectangle((x - 9 * z, h * .34 - 13 * z - up, x + 9 * z, h * .34 + 13 * z - up), 5 * z, fill=mix((40, 100, 124), (235, 246, 248), glow * .8))
                m = Image.new("L", (w, h))
                ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), 8 * z, fill=255)
                d._image.paste(glass, (round(box[0]), round(box[1])), m)
            piece((self.W - wide) / 2, top, wide, tall + 14, tv)
            y, side, gap = top + self.TV, 54, 10
            x0 = (self.W - 6 * side - 5 * gap) / 2

            def cells(d, W, H) -> None:
                f = self.big = getattr(self, "big", None) or sheet.ImageFont.truetype("seguisb.ttf", round(28 * z))
                for i in range(6):
                    x, has, here = i * (side + gap), i < len(self.code), i == len(self.code) and self.state == "write"
                    lift = 0.0
                    if not self.still and self.state in ("check", "right") and (self.state == "check" or age < .9):
                        lift = max(0.0, math.sin(age * 7 - i * .6)) * 5
                    edge = RED if self.state == "wrong" else TEAL if self.state == "right" else CLAY if here or self.state == "check" else mix(SOFT, LINE, .5)
                    box = x * z + z, (7 - lift) * z, (x + side) * z - z, (7 + 60 - lift) * z
                    d.rounded_rectangle(box, 12 * z, fill=mix(self.well(), edge, .12) if has else self.well(), outline=edge, width=round((2.2 if here or self.state != "write" else 1.3) * z))
                    cx, cy = (x + side / 2) * z, (37 - lift) * z
                    if has:
                        up = 1.0 if self.still else fx.ease((now - self.born_at[i]) / .25)
                        d.text((cx, cy + (1 - up) * 16 * z), self.code[i], font=f, fill=mix(self.well(), edge if self.state in ("right", "wrong") else INK, up), anchor="mm")
                    elif here and (self.still or now % 1.06 < .6):
                        d.rounded_rectangle((cx - 1 * z, cy - 13 * z, cx + 1 * z, cy + 13 * z), z, fill=CLAY)
            piece(x0, y, 6 * side + 5 * gap, 72, cells)
            up = 1.0 if self.still else fx.ease((now - self.line_at) / .35)
            d.text((self.W / 2 * k, (y + 90 + (1 - up) * 8) * k), self.line, font=self.font(13.5, True), fill=mix(PAPER, INK, up), anchor="mm")
    Code().root.mainloop()


if __name__ == "__main__" and sys.argv[1:] == ["show"]:
    show()
