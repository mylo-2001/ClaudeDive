"""Linux and Mac: the creature on the desktop, as on Windows. It sits where it is left, a click talks to it, a right click opens its menu, and its words are in a bubble.
Over the screen the island "Listening" moves with the voice. A process of its own; it is ended by the end of its input.
Without a place of its own it strolls along the lower edge now and then; where it is put, it stays.
    in   {"mood": "work|done|listen|stop|"} {"on": true} {"level": 0-1} {"say": "words", "for": seconds} {"rows": [...]} {"field": true} {"ask": "question", "id": 1} {"ask": "", "id": 1} {"walk": true}
    out  {"k": "tap", "open": true} {"k": "sit", "x": 1, "y": 2} {"k": "menu", "what": "open|today|away|quit"} {"k": "text", "text": "..."} {"k": "typing"} {"k": "answer", "id": 1, "yes": true} {"k": "long", "id": 1}"""
from __future__ import annotations

import json
import queue
import random
import sys
import threading
import time

from PIL import Image, ImageDraw, ImageFont

import crab
import field
import fx
import lang
import pane
import petmenu
import veil
from field import glass as shine, paper
import term

say = lang.say
WHITE, DARK = (255, 255, 255, 255), (45, 42, 40, 255)


def lines(text: str, font, room: float, most: int = 4) -> list[str]:
    """The words in lines that fit; what does not fit any more ends with dots."""
    row, words = [""], text.split()
    for w in words:
        while font.getlength(w) > room and len(w) > 1:  # an address without spaces
            w = w[:-2] + "…"
        new = f"{row[-1]} {w}".strip()
        if font.getlength(new) <= room:
            row[-1] = new
        elif len(row) == most:
            while row[-1] and font.getlength(row[-1] + "…") > room:
                row[-1] = row[-1][:-1]
            row[-1] = row[-1].rstrip(" ,.;") + "…"
            break
        else:
            row.append(w)
    return row


class Mate:
    def __init__(self, place: list | None):
        self.k, self.still, self.q = veil.scale(), fx.calm(), queue.Queue()
        k = self.k
        self.z, self.n = 2.6 * k, round(34 * 2.6 * k)
        z, n = self.z, self.n
        self.layer = fx.Layer(n, n, (n / 2 - 12 * z, n / 2 - 9 * z, 24 * z, 18 * z))
        self.layer.takes()
        self.font = ImageFont.truetype(term.mono() if fx.TERM else fx.FONT, round((12.5 if fx.TERM else 13.5) * k) * 2)
        self.small = ImageFont.truetype(term.mono() if fx.TERM else fx.FONT, round(12.5 * k) * 2)
        self.awake = False  # the microphone stays open: a small light says so
        self.mood, self.mood_at, self.on, self.level, self.seen, self.hush = "", 0.0, False, 0.0, 0.0, 0.0
        self.words, self.until, self.bubble, self.drawn = "", 0.0, None, None
        self.isle, self.open, self.then = None, 0.0, time.time()
        self.grab, self.far, self.loved, self.petals, self.key, self.over = None, False, 0.0, None, None, False
        a = self.area(place)
        home = (a[2] - n - 14 * k, a[3] - n + n * .16)
        self.x, self.y = self.inside(*place) if place else home
        self.born, self.from_ = time.time(), a[2] if not place else None
        self.field, self.rows, self.ask, self.asks = None, [], None, []  # the place to type, its commands, the question that is shown, the ones that wait
        self.walks, self.goal, self.rest = not place, None, time.time() + 25
        self.pane = None  # the card with the permissions, a long answer or a place for a code

    def area(self, place: list | tuple | None) -> tuple:
        p = place or fx.cursor()
        return veil.work_area(p[0] + (self.n / 2 if place else 0), p[1] + (self.n / 2 if place else 0))

    def inside(self, x: float, y: float) -> tuple[float, float]:
        """A monitor may be gone since: it never sits where nobody can reach it."""
        a, n = self.area((x, y)), self.n
        return min(max(x, a[0] - n * .1), a[2] - n * .9), min(max(y, a[1] - n * .1), a[3] - n * .84)

    @staticmethod
    def tell(**x) -> None:
        print(json.dumps(x), flush=True)

    def hear(self) -> bool:
        while not self.q.empty():
            x = self.q.get()
            if x is None:
                return False
            if isinstance(x.get("mood"), str):
                self.mood, self.mood_at = x["mood"], time.time()
            if "on" in x:
                self.on = x["on"] is True
            if isinstance(x.get("awake"), bool):
                self.awake, self.key = x["awake"], None
            if isinstance(x.get("level"), (int, float)):
                self.level = min(1.0, max(0.0, x["level"]))
            if isinstance(x.get("rows"), list):
                self.rows = x["rows"]
                self.field and self.field.menu.fill(self.rows)
            if x.get("field") is True and not self.field:
                self.field = field.Field(self.k, self.still, self.rows)
            elif x.get("field") is False and self.field:
                self.field.leave()
            if isinstance(x.get("walk"), bool):
                self.walks, self.goal, self.rest = x["walk"], None, time.time()
                x["walk"] or self.tell(k="sit", x=round(self.x), y=round(self.y))
            if isinstance(x.get("ask"), str) and type(x.get("id")) is int:
                if x["ask"]:
                    self.asks.append((x["id"], x["ask"]))
                else:
                    self.asks = [a for a in self.asks if a[0] != x["id"]]
                    if self.ask and self.ask[0] == x["id"]:
                        self.ask[1].close()
                        self.ask = None
            if isinstance(p := x.get("pane"), dict):
                room = self.y + self.n * .06 - self.area((self.x, self.y))[1] - 60 * self.k
                room = room if room > 260 * self.k else self.area((self.x, self.y))[3] - self.y - self.n * .84 - 60 * self.k
                if p.get("end"):
                    self.pane and self.pane.id == str(p.get("id")) and self.pane.leave()
                elif self.pane and self.pane.id == str(p.get("id")) and not self.pane.end and not p.get("fill"):
                    self.pane.fill(p, room)  # the same card with something new on it
                else:
                    self.pane and self.pane.close()
                    self.pane = pane.Pane(p, self.k, self.still, room)
            if isinstance(x.get("say"), str):
                self.words, self.until = " ".join(x["say"].split())[:400], time.time() + float(x.get("for") or 4 + len(x["say"]) / 14)
        return True

    def mouse(self, now: float) -> None:
        p = fx.cursor()
        for kind, ex, ey in self.layer.events:
            if kind == "files":
                self.loved = now + 1.0
                self.tell(k="files", all=ex)
            elif kind == "down" and not self.petals:
                self.grab, self.far = (self.x + ex, self.y + ey, self.x, self.y), False  # from where it was pressed, the mouse may be further by now
            elif kind == "menu" and not self.petals:
                self.grab = None
                self.petals = petmenu.Petals((self.x + self.n / 2, self.y + self.n * .42), self.k, self.still, crab.body([], now, self.still))
            elif kind == "up" and self.grab:
                dx, dy = self.x + ex - self.grab[0], self.y + ey - self.grab[1]
                if self.far or abs(dx) + abs(dy) > 7 * self.k:  # let go: exactly there
                    self.far, self.x, self.y, self.from_ = True, self.x + ex - (self.grab[0] - self.grab[2]), self.y + ey - (self.grab[1] - self.grab[3]), None
                self.grab = None
                if self.far:
                    self.drawn = None  # the bubble is drawn again at the new place
                    self.x, self.y = self.inside(self.x, self.y)
                    self.walks, self.goal = False, None
                    self.tell(k="sit", x=round(self.x), y=round(self.y))
                else:
                    self.loved = now + 1.0
                    if self.field and not self.on:
                        self.field.leave()
                        self.tell(k="tap", open=False)
                    else:
                        self.field = self.field or field.Field(self.k, self.still, self.rows)
                        self.tell(k="tap", open=True)
        self.layer.events.clear()
        if self.grab:
            dx, dy = p.x - self.grab[0], p.y - self.grab[1]
            self.far = self.far or abs(dx) + abs(dy) > 7 * self.k
            if self.far:
                self.x, self.y, self.from_ = self.grab[2] + dx, self.grab[3] + dy, None
        self.over = abs(p.x - self.x - self.n / 2) < 13 * self.z and abs(p.y - self.y - self.n / 2) < 11 * self.z

    def face(self, now: float) -> str:
        if self.grab and self.far or now < self.loved:
            return "happy"
        if self.on:
            return "listen"
        if self.mood == "work":
            return "think"
        if self.mood in ("done", "stop") and now - self.mood_at < 5:
            return crab.FACES[self.mood]
        return "happy" if self.over else "sleep" if now - max(self.born, self.mood_at, self.until) > 90 else ""

    def figure(self, now: float) -> None:
        n, z, face = self.n, self.z, self.face(now)
        come = 1.0 if self.still or not self.from_ else fx.ease((now - self.born) / 1.5)
        x = self.x if come >= 1 else self.from_ + (self.x - self.from_) * come
        going = come < .97 or self.goal is not None
        seen = 1.0 if self.still else min(1.0, (now - self.born) / .25)
        key = face, round(x), round(self.y), round(seen, 1), now % 4.3 < .13, round(now * (8 if face == "sleep" and not going else 24)) if (face or going) and not self.still else 0
        if key == self.key:
            return self.layer.pump()
        self.key = key
        im = Image.new("RGBA", (n * 2, n * 2))
        crab.figure(ImageDraw.Draw(im), n, n + 8 * z, z * 2, crab.body([], now, self.still), face, going, now, self.still, not going and not (self.grab and self.far))
        if self.awake:
            a, b, r = n + 11 * z * 2 * .72, n - 8 * z * 2 * .72, 2.1 * z
            ImageDraw.Draw(im).ellipse((a - r, b - r, a + r, b + r), fill=(94, 214, 190, 255), outline=(16, 40, 48, 255), width=max(1, round(z * .5)))
        self.layer.put(*shine(*paper(im, (n, n)), .34, .3), round(x), round(self.y), seen)

    def stroll(self, now: float, dt: float) -> None:
        """Along the lower edge of its screen, a few steps now and then, while nobody needs it."""
        busy = self.grab or self.pane or self.field or self.petals or self.words or self.ask or self.on or self.mood == "work" or self.over or self.from_ and now - self.born < 1.6
        if busy or not self.walks or self.still:
            self.goal, self.rest = None, max(self.rest, now + 20)
            return
        a, n = self.area((self.x, self.y)), self.n
        if self.goal is None:
            if now < self.rest:
                return
            left, right = a[0] - n * .1, a[2] - n * .9
            far = random.uniform(.15, .45) * (right - left)
            self.goal = min(right, max(left, self.x + random.choice((-1, 1)) * far))
        ground, step = a[3] - n * .84, 70 * self.k * min(dt, .1)
        self.y += max(-step * 3, min(step * 3, ground - self.y))
        self.x += max(-step, min(step, self.goal - self.x))
        self.from_ = None
        if abs(self.goal - self.x) < 1:
            self.goal, self.rest = None, now + random.uniform(25, 70)

    def beside(self, now: float) -> None:
        """The field and the question, over the creature or under it."""
        a, k = self.area((self.x, self.y)), self.k
        spot = lambda w, h, more=0: (min(max(self.x + self.n / 2 - w / 2, a[0] + 6 * k), a[2] - w - 6 * k), self.y + self.n * .06 - h - more if self.y + self.n * .06 - h - more > a[1] else self.y + self.n * .9 + more)
        if self.field:
            x, y = spot(self.field.w, self.field.h)
            stays = self.field.tick(x, y, y > (a[1] + a[3]) / 2, self.on, self.seen, fx.cursor())
            for m in self.field.out:
                self.tell(**m)
            self.field.out.clear()
            if not stays:
                self.field = None
        if self.pane:
            stays = self.pane.tick(*spot(self.pane.w, self.pane.h, self.field.h + 6 * k if self.field else 0), fx.cursor())
            for m in self.pane.out:
                self.tell(**m)
            self.pane.out.clear()
            if not stays:
                self.pane = None
        if not self.ask and self.asks and not (self.pane and self.pane.x.get("fill")):
            n, text = self.asks.pop(0)
            one = field.Ask(text, k, self.still, self.font)
            if one.fits:
                self.ask, self.until = (n, one), 0.0
            else:
                self.tell(k="long", id=n)
        if self.ask:
            n, one = self.ask
            got = one.tick(*spot(one.w, one.h, self.field.h + 6 * k if self.field else 0), fx.cursor())
            if got is not None:
                one.close()
                self.ask = None
                self.tell(k="answer", id=n, yes=got)

    def speak(self, now: float) -> None:
        """The bubble over it, or under it at the upper edge of the screen."""
        left = self.until - now
        if self.petals or self.ask or self.pane or self.field and self.field.menu.on:  # these take its place
            left = 0
        elif self.grab and self.far:  # put away while it is carried, and drawn again where it sits
            self.bubble and self.bubble.close()
            self.bubble = self.drawn = None
            return
        if not self.words or left <= 0:
            if self.bubble:
                self.bubble.close()
                self.bubble = self.drawn = None
            self.words = ""
            return
        k = self.k
        if self.drawn != self.words:
            if self.bubble:
                self.bubble.close()
            row = lines(self.words, self.font, 300 * k * 2)
            tall = round(21 * k) * 2
            wide, high = round(max(self.font.getlength(t) for t in row) + 32 * k * 2), len(row) * tall + round(20 * k) * 2
            self.bw, self.bh, self.tail = wide // 2 + 1, high // 2 + round(9 * k) + 1, round(9 * k)
            a = self.area((self.x, self.y))
            mid = self.x + self.n / 2
            self.bx = round(min(max(mid - self.bw / 2, a[0] + 6 * k), a[2] - self.bw - 6 * k))
            self.up = self.y - self.bh > a[1]
            im = Image.new("RGBA", (self.bw * 2, self.bh * 2))
            d, t = ImageDraw.Draw(im), self.tail * 2
            top = 0 if self.up else t
            at = min(max((mid - self.bx) * 2, 26 * k * 2), self.bw * 2 - 26 * k * 2)
            skin, edge = (*crab.CLAY, 255), round(1.6 * k * 2)
            box = (0, top, self.bw * 2 - 1, top + self.bh * 2 - t - 1)
            d.polygon([(at - t, box[3] - 2), (at + t, box[3] - 2), (at, box[3] + t - 2)] if self.up else [(at - t, top + 2), (at + t, top + 2), (at, 2)], fill=skin)
            if fx.TERM:
                term.plate(d, box, crab.CLAY, edge, 2 * k)
            else:
                d.rounded_rectangle(box, 14 * k * 2, fill=WHITE, outline=skin, width=edge)
            for i, s in enumerate(row):
                d.text((16 * k * 2, top + 10 * k * 2 + (i + .5) * tall), s, font=self.font, fill=term.TEXT if fx.TERM else DARK, anchor="lm")
            self.px, self.drawn, self.said = shine(*paper(im, (self.bw, self.bh)), .12, .2), self.words, now
            self.bubble = fx.Layer(self.bw, self.bh)
        t = 1.0 if self.still else min(1.0, (now - self.said) / .3)
        go = 1.0 if self.still else min(1.0, left / .25)
        far = self.field.h + 4 * k if self.field else 0
        y = self.y + self.n * .1 - self.bh - far if self.up else self.y + self.n * .86 + far
        self.bubble.put(*self.px, self.bx, round(y + (1 - fx.ease(t)) * 12 * k * (1 if self.up else -1)), t * go)

    def island(self, now: float, dt: float) -> None:
        self.open = float(self.on) if self.still else min(1.0, max(0.0, self.open + (dt if self.on else -dt) / .32))
        self.seen += (self.level - self.seen) * .35
        self.level *= .9
        if not self.open:
            if self.isle:
                self.isle.close()
                self.isle = None
            return
        k, word = self.k, say("Ακούω", "Listening")
        wide, high = round(self.small.getlength(word) / 2 + 88 * k), round(34 * k)
        if not self.isle:
            self.isle = fx.Layer(wide, high)
            a = self.area((self.x, self.y))
            self.ix, self.iy = round((a[0] + a[2] - wide) / 2), a[1] + round(12 * k)
        live = fx.tint("listen", 0 if self.still else now)[1]
        im = Image.new("RGBA", (wide * 2, high * 2))
        d, e = ImageDraw.Draw(im), fx.ease(self.open)
        half = (high + (wide - high) * e)
        if fx.TERM:
            term.plate(d, (wide - half, 0, wide + half - 1, high * 2 - 1), live, 2.6 * k, 2 * k)
            if e > .6:
                crab.creature(d, wide - half + 25 * k * 2, high, .92 * k * 2, (*crab.SKIN, 255), term.BACK, True, now, 0, self.seen, self.still)
                d.text((wide - half + 42 * k * 2, high), word, font=self.small, fill=term.TEXT, anchor="lm")
                term.bars(d, wide + half - 9 * k * 2, high, k * 2, self.seen, now, self.still, (*live, 255))
        else:
            d.rounded_rectangle((wide - half, 0, wide + half - 1, high * 2 - 1), high, fill=(*live, 255))
        if e > .6 and not fx.TERM:
            crab.creature(d, wide - half + 25 * k * 2, high, .92 * k * 2, WHITE, live, True, now, 0, self.seen, self.still)
            d.text((wide - half + 42 * k * 2, high), word, font=self.small, fill=WHITE, anchor="lm")
            crab.dots(d, wide + half - 20 * k * 2, high, k * 2, self.seen, now, self.still, WHITE)
        self.isle.put(*shine(*paper(im, (wide, high)), .2, .34), self.ix, round(self.iy - (1 - e) * 20 * k), e)

    def run(self) -> None:
        while self.hear():
            now = time.time()
            dt, self.then = min(.1, now - self.then), now
            self.figure(now)
            self.mouse(now)
            self.stroll(now, dt)
            self.beside(now)
            self.speak(now)
            self.island(now, dt)
            if self.petals and (got := self.petals.step()):
                self.petals = None
                if got != "none":
                    self.tell(k="menu", what=got)
            quick = self.field or self.pane or self.ask or self.goal is not None or self.grab or self.petals or self.open or self.words or self.from_ and now - self.born < 1.6
            time.sleep(1 / 60 if quick else 1 / 30 if self.key and self.key[0] else 1 / 20)
        self.field and self.field.close()
        self.ask and self.ask[1].close()
        self.pane and self.pane.close()
        for x in (self.isle, self.bubble, self.petals and self.petals.layer, self.layer):
            x and x.close()


def main() -> None:
    sys.stdin.reconfigure(encoding="utf-8")
    place = json.loads(sys.argv[1]) if len(sys.argv) > 1 else None
    one = Mate(place)

    def read() -> None:
        for line in sys.stdin:
            try:
                x = json.loads(line)
            except ValueError:
                continue
            isinstance(x, dict) and one.q.put(x)
        one.q.put(None)
    threading.Thread(target=read, daemon=True).start()
    one.run()


if __name__ == "__main__":
    main()
