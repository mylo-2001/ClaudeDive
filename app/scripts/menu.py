"""The list that grows out of the field when the person types "/": their own skills, filtered with every letter.
Up, Down, Enter, Tab, Esc or the mouse. Drawn like the rest: the card pours out of the field, the lines come one after the other,
the colour rises like water in the chosen line and the creature sits there. Without movement when Windows shows no animations."""
from __future__ import annotations

import ctypes
import math
import os
import re
import time

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import crab as button  # its creature
import fx
import lang
import look
from rules import plain

u = ctypes.windll.user32 if os.name == "nt" else None
say = lang.say
from look import DARK, FAINT, HIGH, INK, LINE, LIT, LOW, SOFT
from crab import SKIN as CLAY  # noqa: E402
FONTS = {False: "segoeui.ttf", True: "seguisb.ttf"} if os.name == "nt" else {False: fx.FONT, True: fx.FONT}


# most skills are written in English: Greek words for what they are about, and the letters of an English name typed on Greek keys
GREEK = {"βιντεο": "video", "ταινι": "film", "μονταζ": "video", "σχεδι": "design", "εικον": "image", "φωτογραφ": "image", "κινησ": "motion", "κινουμεν": "animation", "παρουσιασ": "slides", "διαφαν": "slides", "τιμολογ": "invoice vat",
         "φορολογ": "tax", "φορο": "tax", "φπα": "vat", "μισθοδοσ": "payroll", "λογιστ": "tax", "εγγραφ": "docx", "κειμεν": "writing", "αρθρ": "writing", "πινακ": "xlsx", "υπολογιστικ": "xlsx", "γραφημα": "chart", "διαγραμμα": "diagram", "χρωμα": "color",
         "γραμματοσειρ": "typography", "εικονιδι": "icon", "λογοτυπ": "brand", "διαφημισ": "ads", "πωλησ": "sales", "αναρτησ": "social", "ασφαλεια": "security", "βαση": "database", "δοκιμ": "test", "ελεγχ": "audit", "κωδικ": "code", "σελιδ": "web",
         "ιστοσελιδ": "web", "εφαρμογ": "app", "παιχνιδ": "game", "μουσικ": "music", "ηχο": "audio", "φων": "voice", "υποτιτλ": "captions", "μεταφρασ": "locali", "ερευν": "research", "email": "email", "φορμα": "form", "φορμεσ": "form", "προσβασιμ": "accessibility", "κατασκευ": "construction", "ηλεκτρονικο καταστημα": "ecommerce", "καταστημα": "shop"}
KEYS = str.maketrans("ςερτυθιοπασδφγηξκλζχψωβνμ", "wertyuiopasdfghjklzxcvbnm")


def match(q: str, have: list[list[str]]) -> list[list[str]]:
    """First the commands, then the skills. For Greek letters: the English words for them, then the keys that were pressed."""
    if any(len(x) > 2 for x in have):
        if not (p := plain(q)):
            return have
        first = [x for x in have if len(x) > 2 and any(w.startswith(p) for w in (plain(x[0]), *x[2].split()))]
        return first + match(q, [x for x in have if len(x) < 3])
    if not re.search("[α-ω]", plain(q)):
        return names(q, have)
    p, out = plain(q).strip(), []
    for x in [w for a, b in GREEK.items() if p.startswith(a) or len(p) > 2 and a.startswith(p) for w in b.split()] + [plain(q).translate(KEYS)]:
        out += [y for y in names(x, have) if y not in out]
    from skills import sound  # "φροντεντ": an English name, typed as it is heard
    a = sound(q)
    return out + [y for y in have if len(a) > 2 and sound(y[0]).startswith(a) and y not in out]


def names(q: str, have: list[list[str]]) -> list[list[str]]:
    """The skills for these letters: the name begins with them, a word of the name does, the name holds them, the description does."""
    q = re.sub(r"[\s_]+", "-", plain(q)).strip("-")
    if not q:
        return have
    out = [[], [], [], []]
    for x in have:
        n = plain(x[0])
        if n.startswith(q) or n.split(":")[-1].startswith(q):
            out[0].append(x)
        elif re.search(rf"[-_:.]{re.escape(q)}", n):
            out[1].append(x)
        elif q in n:
            out[2].append(x)
        elif len(q) > 2 and re.search(rf"\b{re.escape(q.replace('-', ' '))}", plain(x[1])):
            out[3].append(x)
    return sum(out, [])


class Menu:
    W, ROW, SEEN, TOP, FOOT, EDGE = 384, 48, 6, 38, 30, 22  # EDGE: room for the shadow

    def __init__(self, k: float, still: bool):
        self.k, self.still = k, still
        self.wide = round((self.W + 2 * self.EDGE) * k)
        self.high = round((self.TOP + self.ROW * self.SEEN + self.FOOT + 2 * self.EDGE) * k)
        self.layer = None
        self.have, self.rows, self.q, self.note = None, [], None, ""
        self.few = 0  # how many choices a command has
        self.found, self.seeks = {}, ""  # what Claude found for these letters; what it looks for now
        self.at, self.pos, self.roll, self.size, self.grow = 0, 0.0, 0.0, 0.0, 0.0
        self.on, self.since, self.then, self.moved = False, 0.0, time.time(), 0.0
        self.point, self.down, self.up, self.words, self.drawn, self.part = None, True, False, {}, None, 0

    # --- what it shows
    def show(self, q: str | None, note: str = "", rows: list[list[str]] | None = None) -> None:
        """q: the letters after the /, None closes it. note: one line instead of the list. rows: the choices of one command instead of the skills."""
        now = time.time()
        if q is None and not note:
            self.on = False
            return
        if not self.on:
            self.on, self.since, self.at, self.pos, self.roll, self.q = True, now, 0, 0.0, 0.0, None
        if (q, note, len(rows or [])) != (self.q, self.note, self.few):
            self.few = len(rows or [])
            self.rows = [x for x in rows if plain(q).strip() in plain(" ".join(x))] if rows else (match(q, self.have) or self.found.get(q, [])) if self.have and not note else []
            self.q, self.note, self.at, self.pos, self.roll, self.moved = q, note, 0, 0.0, 0.0, now

    def fill(self, have: list[list[str]] | None) -> None:
        self.have, q, self.q = have, self.q, None
        if self.on:
            self.show(q, self.note)

    def answer(self, q: str, rows: list[list[str]]) -> None:
        self.seeks, self.found[q] = "", rows
        self.fill(self.have)

    def step(self, way: int) -> None:
        if self.rows:
            self.at = (self.at + way) % len(self.rows)

    def chosen(self) -> str:
        return self.rows[self.at][0] if self.on and self.rows else ""

    @property
    def tall(self) -> float:
        """Height of the card without its shadow, in units of 96 dpi."""
        return self.TOP + self.ROW * min(self.SEEN, len(self.rows)) + self.FOOT if self.rows else 46

    # --- each frame
    def tick(self, right: float, below: float, above: float, floor: float, cursor: tuple[int, int]) -> str:
        """Draws it under the field, or over it when there is no room. Returns the name that was clicked."""
        now, k = time.time(), self.k
        dt, self.then = min(0.05, now - self.then), now
        goal = 1.0 if self.on else 0.0
        if not self.on and self.grow <= 0.001:
            if self.layer:
                self.layer.close()
                self.layer = None
                self.part = 0
            self.size = 0.0
            return ""
        near = lambda a, b, speed: b if self.still or abs(b - a) < 0.002 else a + (b - a) * min(1, dt * speed)
        self.grow = goal if self.still else min(1, max(0, self.grow + (dt / 0.3 if self.on else -dt / 0.16)))
        self.size = near(self.size or self.tall, self.tall, 16)
        self.pos = near(self.pos, float(self.at), 20)
        first = min(max(self.roll, self.at - self.SEEN + 1), self.at)
        self.roll = near(self.roll, first, 16)
        if not self.layer:
            if u:
                self.layer = fx.Layer(self.wide, self.high)
                style = u.GetWindowLongW(self.layer.win, -20)
                u.SetWindowLongW(self.layer.win, -20, style & ~0x20)  # it takes its clicks, so nothing behind it is pressed
                u.SetWindowLongW(self.layer.win, -16, u.GetWindowLongW(self.layer.win, -16) | 0x100)
            else:
                self.layer = fx.Layer(self.wide, self.high, (0, 0, self.wide, self.high))
            self.down = True
        e = self.EDGE
        self.up = below + (self.TOP + self.ROW * self.SEEN + self.FOOT + 8) * k > floor
        x = round(right - (self.W + e) * k)
        y = round(above - (self.size + e) * k) if self.up else round(below - e * k)
        # the mouse chooses only when it moves, so it does not take the line away from the keys
        hit, clicked = -1, ""
        inside = 0 <= (cursor[0] - x) / k - e < self.W and self.TOP <= (cursor[1] - y) / k - e < self.TOP + self.ROW * self.SEEN
        if inside and self.rows and self.on:
            hit = int(((cursor[1] - y) / k - e - self.TOP) / self.ROW + self.roll)
            if 0 <= hit < len(self.rows) and cursor != self.point and self.point:
                self.at = hit
        self.point = cursor
        if u:
            pressed = bool(u.GetAsyncKeyState(1) & 0x8000)
        else:
            tall = round(self.size)
            if tall != self.part:  # what is free below or above the card belongs to the windows behind it
                self.part = tall
                self.layer.reach((round(e * k), round(e * k), round(self.W * k), round(tall * k)))
            pressed, self.down = any(x[0] == "down" for x in self.layer.events), False
            self.layer.events.clear()
        if pressed and not self.down and 0 <= hit < len(self.rows) and self.grow > 0.9:
            clicked = self.rows[hit][0]
        self.down = pressed
        self.paint(now, x, y)
        return clicked

    # --- the picture
    def font(self, size: float, bold: bool = False):
        key = ("font", size, bold)
        if key not in self.words:
            try:
                self.words[key] = ImageFont.truetype(FONTS[bold], round(size * self.k))
            except OSError:
                self.words[key] = ImageFont.truetype(FONTS[False], round(size * self.k))
        return self.words[key]

    def cut(self, text: str, font, wide: float) -> str:
        key = (text, id(font), round(wide))
        if key not in self.words:
            t = text
            if font.getlength(t) > wide:
                t = t[:max(1, int(len(t) * wide / font.getlength(t)) + 2)]
                while t and font.getlength(t + "…") > wide:
                    t = t[:-1]
                t = t.rstrip(" ,.") + "…"
            self.words[key] = t
        return self.words[key]

    def message(self) -> str:
        return self.note or (say("Κοιτάω τα skills σου", "Looking at your skills") if self.have is None else
                             say("Ψάχνω στα skills σου", "Searching your skills") if self.seeks == self.q else
                             say("Δεν βρήκα skill για αυτό", "I found no skill for this") if self.q in self.found else
                             say("Δεν το βρήκα έτσι. Enter και ψάχνει το Claude", "Not found like this. Enter lets Claude search") if self.have else say("Δεν βρήκα skills στο Claude Code σου", "I found no skills in your Claude Code"))

    def paint(self, now: float, X: int, Y: int) -> None:
        k, e = self.k, self.EDGE
        g = fx.glide(self.grow)
        tall = self.size * (0.18 + 0.82 * g)
        state = (X, Y, round(tall, 1), round(self.pos, 2), round(self.roll, 2), self.at, self.q, self.note, self.have is None, self.seeks, len(self.found), len(self.rows), round(g, 2), round(min(now - self.moved, 1), 2), round(min(now - self.since, 1), 2),
                 0 if self.still else round(now * 24))
        if state == self.drawn:
            return
        self.drawn = state
        top = e if not self.up else e + self.size - tall  # it pours out of the side where the field is
        z = k * 2
        inner, ring, alpha = self.frame(round(tall * k), self.up)
        size = (self.wide, self.high)
        body = Image.new("RGB", size, DARK)
        d = ImageDraw.Draw(body)
        fresh = now - self.since
        if self.rows:
            self.lines(body, d, now, top, fresh)
        else:
            m = self.message()
            f = self.font(13.5)
            hop = 0 if self.still else math.sin(now * 5) * 1.4
            layer = Image.new("RGB", (round(34 * z), round(34 * z)), DARK)
            button.creature(ImageDraw.Draw(layer), 17 * z, (17 + hop) * z, 0.95 * z, CLAY, DARK, self.have is None or bool(self.seeks), now, 0, 0.3, self.still)
            body.paste(layer.resize((round(34 * k), round(34 * k)), Image.Resampling.LANCZOS), (round((e + 8) * k), round((top + 6) * k)))
            d.text(((e + 48) * k, (top + 23) * k), self.cut(m, f, (self.W - 62) * k), font=f, fill=INK, anchor="lm")
        body.paste(HIGH, (0, 0), ring)
        r, g_, b = ImageChops.multiply(body, inner).split()
        self.layer.raw(Image.merge("RGBA", (b, g_, r, alpha)).tobytes(), X, Y, min(1, g * 1.7))

    def frame(self, tall: int, up: bool) -> tuple:
        """The shape of the card, its edge and its shadow; kept, because most frames have the same height."""
        key = ("frame", tall, up)
        if key not in self.words:
            for old in [x for x in self.words if x[0] == "frame"][:-24]:
                del self.words[old]
            n, e, size = 2, self.EDGE * self.k, (self.wide, self.high)
            top = e if not up else e + self.size * self.k - tall
            box, r = [v * n for v in (e, top, e + self.W * self.k, top + tall)], min(16 * self.k, tall / 2) * n
            big, line = Image.new("L", (size[0] * n, size[1] * n)), Image.new("L", (size[0] * n, size[1] * n))
            ImageDraw.Draw(big).rounded_rectangle(box, r, fill=255)
            ImageDraw.Draw(line).rounded_rectangle([box[0] + 1, box[1] + 1, box[2] - 1, box[3] - 1], r, outline=255, width=max(2, round(1.3 * self.k * n)))
            mask = big.resize(size, Image.Resampling.BOX)
            small = mask.resize((max(1, size[0] // 4), max(1, size[1] // 4)), Image.Resampling.BOX).filter(ImageFilter.GaussianBlur(5 * self.k / 2)).resize(size, Image.Resampling.BILINEAR)
            self.words[key] = Image.merge("RGB", (mask,) * 3), line.resize(size, Image.Resampling.BOX), ImageChops.lighter(mask, small.point(lambda v: round(v * 0.42)))
        return self.words[key]

    def lines(self, body, d, now: float, top: float, fresh: float) -> None:
        k, e = self.k, self.EDGE
        head, about, tiny = self.font(14.5, True), self.font(12.5), self.font(12)
        d.text(((e + 16) * k, (top + 20) * k), say("Διάλεξε", "Choose") if self.few else say("Εντολές και skills", "Commands and skills"), font=self.font(12.5, True), fill=SOFT, anchor="lm")
        d.text(((e + self.W - 16) * k, (top + 20) * k), f"{self.at + 1} / {len(self.rows)}", font=tiny, fill=FAINT, anchor="rm")
        y0, high = top + self.TOP, self.ROW * min(self.SEEN, len(self.rows))
        area = Image.new("RGB", (round(self.W * k), max(1, round(high * k))), DARK)
        a = ImageDraw.Draw(area)
        # the water of the chosen line: it glides from line to line and its surface moves
        sy = (self.pos - self.roll) * self.ROW
        pace = abs(self.at - self.pos)
        fillw, fillh = round((self.W - 16) * k), round((self.ROW - 4) * k)
        water = Image.new("RGB", (fillw, fillh), LOW)
        rise = 1.0 if self.still else fx.glide(min(1, (now - self.since - 0.12) / 0.45))
        level = fillh * (1 - rise * 0.62) - min(1, pace) * fillh * 0.2
        wave = 0 if self.still else 2.2 * k + min(1, pace) * 4 * k
        ImageDraw.Draw(water).polygon([(0, fillh), *((x, level + wave * math.sin(x / (26 * k) + now * 2.6) + wave * 0.5 * math.sin(x / (11 * k) - now * 3.4)) for x in range(0, fillw + 6, 6)), (fillw, fillh)], fill=HIGH)
        if ("shape",) not in self.words:
            shape = Image.new("L", (fillw * 2, fillh * 2))
            ImageDraw.Draw(shape).rounded_rectangle((0, 0, fillw * 2 - 1, fillh * 2 - 1), 11 * k * 2, fill=255)
            self.words[("shape",)] = shape.resize((fillw, fillh), Image.Resampling.BOX)
        area.paste(water, (round(8 * k), round((sy + 2) * k)), self.words[("shape",)])
        for i in range(max(0, int(self.roll) - 1), min(len(self.rows), int(self.roll) + self.SEEN + 2)):
            slot = i - self.roll
            late = 1.0 if self.still else fx.glide(min(1, max(0, (min(fresh, now - self.moved + 0.18) - 0.05 - max(0, slot) * 0.035) / 0.26)))
            if late <= 0:
                continue
            y = slot * self.ROW + (1 - late) * 12
            lit = max(0.0, 1 - abs(i - self.pos))
            mix = lambda c, t: tuple(round(DARK[j] + (c[j] - DARK[j]) * t) for j in range(3)) if t < 1 else c
            if y > high or y < -self.ROW:
                continue
            x = 44
            wide = (self.W - x - 20) * k
            soft = tuple(round(p + (q - p) * lit) for p, q in zip(SOFT, LIT))
            a.text((x * k, (y + 16) * k), self.cut(self.rows[i][0], head, wide), font=head, fill=mix(tuple(round(p + (q - p) * lit) for p, q in zip(INK, LIT)), late), anchor="lm")
            a.text((x * k, (y + 34) * k), self.cut(self.rows[i][1] or " ", about, wide), font=about, fill=mix(soft, late), anchor="lm")
            if lit < 0.5:
                a.text((26 * k, (y + 23) * k), "›" if len(self.rows[i]) > 2 else "/", font=head, fill=mix(FAINT, late), anchor="mm")
        # the creature rides on the chosen line and jumps when it moves
        n, c = 3, 32
        jump = 0 if self.still else math.sin(min(1, pace) * math.pi) * 5
        im = Image.new("RGBA", (round(c * k * n), round(c * k * n)))
        button.creature(ImageDraw.Draw(im), c / 2 * k * n, c / 2 * k * n, 0.78 * k * n, (*CLAY, 255), LOW, True, now, 1 if pace > 0.05 else 0, 0.2, self.still)
        im = im.resize((round(c * k), round(c * k)), Image.Resampling.LANCZOS)
        area.paste(im, (round(10 * k), round((sy + 8 - jump) * k)), im)
        body.paste(area, (round(e * k), round(y0 * k)))
        fy = y0 + high
        d.line(((e + 16) * k, (fy + 3) * k, (e + self.W - 16) * k, (fy + 3) * k), fill=LINE, width=max(1, round(k)))
        d.text(((e + 16) * k, (fy + 16) * k), self.cut(say("↑ ↓ διαλέγεις · Enter το βάζει · Esc κλείνει", "↑ ↓ choose · Enter takes it · Esc closes"), tiny, (self.W - 32) * k), font=tiny, fill=FAINT, anchor="lm")
