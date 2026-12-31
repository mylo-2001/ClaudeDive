"""The Claude Code creature walks along the bottom of the screen where the person works in VS Code, and offers to write for them.
Left click: "yes, write it". Right click: back to the plain button. Dragged with the mouse it sits where it is left. It looks only at which program is in front, never at the code."""
from __future__ import annotations

import lang
import ctypes
import math
import re
import time
from ctypes import wintypes as w

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import fx
import monitors
import screen as s
import look
import tone
from crab import DARK, FACES, PINK, WHITE, body, figure
from button import CLAY, GREEK, HAND

u = ctypes.windll.user32
EDITORS = {"code", "cursor", "windsurf"}
FIRST, AGAIN, STAY = 240, 1800, 26  # seconds of work before it comes, before it comes again, and how long it stays


NAME = re.compile(r"\b(?:το |του )?(?:ζωακι|zvaki|zoaki|zwaki|πλασματακι|πλασμα|κλοντακι|λογοτυπο|λογοτυπακι|logo|pet|creature)(?: (?:του |της |of )?(?:claude|κλοντ)(?: code)?)?\b")


AWAY = False  # it was sent away and comes back when it is called


def parse(t: str) -> list[str] | None:
    """t in plain() letters: ['come'], ['hide'], ['own'], ['all'] or names of colours, when it speaks about the creature."""
    if re.fullmatch(r"(?:(?:θελω|βαλε|γυρνα|γυρισε|γινε|φερε|αλλαξε|want|use)(?: (?:μου|παλι|ξανα|σε|στο|the))* )?(?:το |the )?(?:κανονικο|κουμπι|απλο|button|normal)(?: (?:κουμπι|claudedive|button))?\W*", t):
        return ["hide"]
    if re.fullmatch(r"(?:claude,? )?(?:το |the )?(?:(?:ζωακι|pet|creature) )?(?:ελα|γυρνα|γυρισε|βγεσ|ξαναβγεσ|εμφανισου|φανερωσου|ela|come|show yourself)(?: (?:πισω|ξανα|παλι|τωρα|back|out|now|pisv|piso))*(?: (?:ζωακι|pet))?\W*", t) and (AWAY or NAME.search(t)):
        return ["come"]
    if re.fullmatch(r"(?:claude,? )?(?:κρυψου|εξαφανισου|hide|krypsou|kripsou)\b.{0,40}", t) and not re.search(r"παραθυρ|window|file|αρχει", t) or NAME.search(t) and re.search(r"\b(?:κρυψε|κρυψου|κρυφτει|εμφανιζεται|εμφανιστει|εμφανιζεσαι|απενεργοποι\w*|hide|disable|krypse)\b", t):
        return ["away", "today" if re.search(r"σημερα|today|shmera|simera", t) else ""]
    if NAME.search(t) and re.search(r"\b(?:ενεργοποι\w*|enable)\b", t):
        return ["come"]
    if not NAME.search(t) or len(t.split()) > 14:
        return None
    if re.search(r"\b(?:κρυψε|διωξε|βγαλε|σβησε|σταματα|να φυγει|φυγε|hide|remove)\b", t):
        return ["hide"]
    if re.search(r"\b(?:κατσε|καθισε|καθεται|κατσει|καθισει|μεινε|μεινει|ακινητο|sit|stay)\b", t):
        return ["sit", ("top " if re.search(r"πανω|top", t) else "") + ("left" if re.search(r"αριστερ|left", t) else "right" if re.search(r"δεξι|right", t) else "here")]
    if re.search(r"\b(?:σηκω|σηκωθει|περπατα|περπαταει|ξεκολλα|walk|stand)\b", t):
        return ["walk"]
    if re.search(r"αλλαζει χρωμα|αλλαζε χρωμα|αλλαζει χρωματα|ολα τα χρωματα|πολλα χρωματα|ουρανιο τοξο|rainbow|chang\w* colou?r", t):
        return ["all"]
    if re.search(r"κανονικο|αρχικο|δικο του χρωμα|own colou?r", t):
        return ["own"]
    if found := sorted((m.start(), n) for n, stem in tone.STEMS if (m := re.search(rf"\b(?:{stem})\b", t))):
        return [n for _, n in found]
    return ["come"] if re.search(r"^\W*(?:το )?ζωακι\W*$|φερε|εμφανισε|δειξε|ελα|θελω|βαλε|γινε|want|use|που ειναι|περπατ|show|bring|come", t) else None


class Pet:
    W, H, N = 300, 122, 2
    out, asking, said, said_until, key = False, False, "", 0.0, None

    def __init__(self):
        self.still, self.out, self.k, self.layer = fx.calm(), False, 0.0, None
        self.worked, self.then, self.next, self.look_at = 0.0, time.time(), 0.0, 0.0
        self.mood, self.mood_at, self.loved, self.y0 = "", 0.0, 0.0, 0
        self.sit, self.grab, self.ask_until, self.moved = None, None, 0.0, False  # sit: its place on the screen, or None while it walks
        self.hold = 0.0  # until then it stays, though it was sent away: the dive needs a moment to begin
        self.came = 0.0  # when it appeared: it comes up softly
        self.lively = True  # it moves, or the mouse is over it: the loop looks more often
        self.quit, self.colors = False, []  # quit: the person sent it away

    def build(self, k: float) -> None:
        if self.layer:
            self.layer.close()
        self.k, self.w, self.h = k, round(self.W * k), round(self.H * k)
        self.layer = fx.Layer(self.w, self.h)
        self.layer.clicks = True
        __import__("given").ready(self.layer.win)
        ex = u.GetWindowLongW(self.layer.win, -20)
        u.SetWindowLongW(self.layer.win, -20, ex & ~0x20)
        u.SetWindowLongW(self.layer.win, -16, u.GetWindowLongW(self.layer.win, -16) | 0x100)
        u.LoadCursorW.restype = ctypes.c_void_p
        self.hand = ctypes.c_void_p(u.LoadCursorW(None, ctypes.c_void_p(HAND)))
        self.font = ImageFont.truetype(fx.FONT, round(13 * k * self.N))

    def come(self, text: str = "") -> None:
        """Walks in from the right on the monitor of the window in front, stops, and asks."""
        h = u.GetForegroundWindow()
        at = monitors.areas()
        x0, y0, x1, y1 = at[monitors.on(h, at)] if h else at[0]
        k = (u.GetDpiForWindow(ctypes.c_void_p(h)) or 96) / 96 * look.ZOOM
        if k != self.k:
            self.build(k)
        self.text = text or self.words
        self.y, self.start, self.stop, self.end = y1 - self.h, x1 - self.w // 2, x1 - self.w - round(70 * k), x0 - self.w
        self.x, self.born, self.leave, self.out = float(self.start), time.time(), 0.0, True
        self.came = self.born
        if self.still:
            self.x = float(self.stop)

    def speak(self, text: str) -> None:
        """Its words, in the bubble."""
        self.said, self.said_until = text[:38], time.time() + (4 if text else 0)

    def rest(self, where: str) -> list[int]:
        """The place for 'sit down on the left': a corner of the monitor in use, or where it stands."""
        if where == "here" and self.out:
            return [round(self.x), self.y]
        h, at = u.GetForegroundWindow(), monitors.areas()
        x0, y0, x1, y1 = at[monitors.on(h, at)] if h else at[0]
        k = (u.GetDpiForWindow(ctypes.c_void_p(h)) or 96) / 96 * look.ZOOM
        wide, high = round(self.W * k), round(self.H * k)
        return [x0 - round(60 * k) if "left" in where else x1 - wide + round(60 * k), y0 - round(50 * k) if "top" in where else y1 - high]

    @staticmethod
    def film() -> bool:
        """A program covers a whole monitor: a film, a game or a presentation."""
        h, r = u.GetForegroundWindow(), w.RECT()
        if not h or u.GetWindowLongW(ctypes.c_void_p(h), -16) & 0xC00000 == 0xC00000 or s.exe(h) == "explorer":
            return False
        u.GetWindowRect(ctypes.c_void_p(h), ctypes.byref(r))
        i = monitors.INFO(size=ctypes.sizeof(monitors.INFO))
        u.MonitorFromWindow.restype = ctypes.c_void_p
        u.GetMonitorInfoW(ctypes.c_void_p(u.MonitorFromWindow(ctypes.c_void_p(h), 2)), ctypes.byref(i))
        m = [getattr(i, n) for n, _ in monitors.INFO._fields_ if n != "work" and isinstance(getattr(i, n), w.RECT)][0]
        return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom

    def seat(self) -> None:
        """Appears on its place, moved back inside when that monitor is gone."""
        at = monitors.areas()
        if not self.k:
            self.build(u.GetDpiForSystem() / 96 * look.ZOOM)
        x, y = self.sit
        mx, my = x + self.w // 2, y + self.h - round(20 * self.k)
        if not any(a <= mx < c and b <= my < d for a, b, c, d in at):
            x, y = at[0][2] - self.w, at[0][3] - self.h
        self.text = self.words
        self.x, self.y, self.start, self.stop, self.end = float(x), y, x, x, x
        self.born, self.leave, self.out = time.time(), 0.0, True
        self.came = self.born

    words = lang.say("Να το γράψω εγώ για σένα;", "Shall I write it for you?")

    files: list = []  # dropped on it
    asked_for = ""  # chosen in its menu: "today" or "away"

    petals = None  # its open menu

    def menu(self) -> None:
        """What a right click offers: see petmenu.py."""
        if not self.petals:
            import petmenu
            high = 48 * self.k
            self.petals = petmenu.Petals((self.x + self.w / 2, self.y + self.h - high), self.k, self.still, body(self.colors, time.time(), self.still))

    def choose(self) -> None:
        got = self.petals.step()
        if got:
            self.petals = None
            if got == "quit":
                self.quit = True
            elif got != "none":
                self.asked_for = got

    def go(self) -> None:
        if self.petals and self.petals.layer:
            self.petals.layer.close()
        self.petals = None
        if self.out:
            u.ShowWindow(self.layer.win, 0)
            self.layer.shown = False
        self.out, self.next, self.worked = False, time.time() + AGAIN, 0.0

    def face(self, on: bool, asks: bool, over: bool, now: float) -> str:
        if now < self.loved:
            return "love"
        if on:  # a success or a trouble shows for a few seconds, then it listens again
            face = FACES.get(self.mood, "listen")
            return "listen" if face in ("happy", "oops") and now - self.mood_at > 4 else face
        if self.grab:
            return "happy"
        if self.sit and not asks:
            return "sleep" if now - self.born > 90 and not over else "happy" if over else ""
        if asks:
            return "happy" if over or now - self.born < 9 else "wait" if now - self.born < 20 else "sleep"
        return ""

    def image(self, walking: bool, asks: bool, face: str, now: float) -> Image.Image:
        n, k = self.N, self.k
        im = Image.new("RGBA", (self.w * n, self.h * n))
        d = ImageDraw.Draw(im)
        z, skin = 2.5 * k * n, body(self.colors, now, self.still)
        cx, cy = self.w * n / 2, self.h * n - 8.5 * z
        text = self.said if now < self.said_until else self.text if asks else ""
        if text:
            a, _, b, _ = fx.monitor(self.x + self.w / 2, self.y + self.h / 2)  # the bubble stays on its monitor, also when the creature sits in a corner
            left, right = max(0, a - round(self.x)) * n + 2 * k * n, min(self.w, b - round(self.x)) * n - 2 * k * n
            font, room = self.font, right - left - 26 * k * n
            if (tw := d.textlength(text, font=font)) > room:
                font = font.font_variant(size=max(round(10.5 * k * n), int(font.size * room / tw)))
                while len(text) > 1 and (tw := d.textlength(text, font=font)) > room:
                    text = text[:-2].rstrip("… ") + "…"
            half, top, low = tw / 2 + 13 * k * n, 6 * k * n, 40 * k * n
            mid = min(max(cx, left + half), right - half)
            d.polygon([(cx - 7 * k * n, low - 2), (cx + 7 * k * n, low - 2), (cx, low + 9 * k * n)], fill=skin)
            d.rounded_rectangle((mid - half, top, mid + half, low), 11 * k * n, fill=(255, 255, 255, 255), outline=skin, width=round(1.6 * k * n))
            d.text((mid, (top + low) / 2), text, fill=(45, 42, 40, 255), font=font, anchor="mm")
        figure(d, cx, cy, z, skin, face, walking, now, self.still, bool(self.sit) and not self.grab)
        return im

    def step(self, on: bool, wanted: bool) -> bool:
        """Call often. True once when the person clicked on it."""
        now, hit = time.time(), False
        if now < self.look_at:
            return False
        dt, self.then = min(1.0, now - self.then), now
        if not self.out:
            self.look_at = now + 0.5
            h = u.GetForegroundWindow()
            if self.sit and wanted and not self.film():
                self.seat()
                return False
            if not wanted or on or not h or s.exe(h) not in EDITORS:
                return False
            if (ctypes.windll.kernel32.GetTickCount() - s.Hands.last_input()) & 0xFFFFFFFF < 20000:  # the person is really at work
                self.worked += dt
            if self.worked > FIRST and now > self.next:
                self.come()
            return False
        if self.petals:
            self.choose()
        self.look_at = now + (0.016 if self.grab or self.petals else 0.033 if self.x != self.stop else 0.07 if on or now < max(self.ask_until, self.loved) or not self.sit else 0.16)
        msg = w.MSG()
        while u.PeekMessageW(ctypes.byref(msg), self.layer.win, 0, 0, 1):
            if msg.message in (0x0201, 0x0203):
                p = w.POINT()
                u.GetCursorPos(ctypes.byref(p))
                self.grab = (p.x, p.y, self.x, self.y)
                self.far = False
            elif msg.message == 0x0205:
                self.menu()
            elif msg.message == 0x233:  # files were dropped on it
                self.files, self.loved = __import__("given").names(msg.wParam), now + 1.6
            u.DispatchMessageW(ctypes.byref(msg))
        if self.grab:  # the mouse holds it: it follows, and sits where it is left; without a move it was a click
            p = w.POINT()
            u.GetCursorPos(ctypes.byref(p))
            dx, dy = p.x - self.grab[0], p.y - self.grab[1]
            self.far = self.far or abs(dx) + abs(dy) > 7
            if self.far:
                self.x, self.y = float(self.grab[2] + dx), self.grab[3] + dy
            if not u.GetAsyncKeyState(1) & 0x8000:
                self.grab = None
                if self.far:
                    self.sit, self.moved = [round(self.x), self.y], True
                    self.start = self.stop = self.end = round(self.x)
                    self.born = now
                else:
                    hit = True
        if self.sit and not self.grab:
            if not wanted or self.film():
                self.go()
                return False
            if s.exe(u.GetForegroundWindow() or 0) in EDITORS and not on:
                self.worked += dt
                if self.worked > FIRST and now > self.next:
                    self.ask_until, self.worked, self.next = now + STAY, 0.0, now + AGAIN
                    self.born = now
        if self.quit and not self.petals:
            self.go()
            return False
        if hit:  # a click opens and closes ClaudeDive: it stays where it is and becomes its face
            self.loved = now + (0 if on else 1.2)
            self.ask_until, self.worked, self.next = 0.0, 0.0, now + AGAIN
            self.start = self.stop = round(self.x)
            self.leave = now + 7
            return True
        if on:
            self.leave = now + 7  # it stays near while the person talks to ClaudeDive
            self.born = now - 9
        speed = 95 * self.k * min(dt, 0.1)  # after a pause of the program it walks on, it does not leap
        if self.sit or self.grab:
            walking = False
        elif self.still:
            walking = False
            if now - self.born > STAY:
                self.go()
                return False
        elif self.x > self.stop:
            walking, self.x = True, max(self.stop, self.x - speed)
            self.leave = now + (7 if on else STAY)
        elif now < self.leave:
            walking = False
        else:
            walking, self.x = True, self.x - speed
            if self.x < self.end:
                self.go()
                return False
        p = w.POINT()
        u.GetCursorPos(ctypes.byref(p))
        over = abs(p.x - self.x - self.w / 2) < 34 * self.k and 0 < self.y + self.h - p.y < 50 * self.k
        if over:
            u.SetCursor(self.hand)
        asks = not walking and not on and not self.grab and (now < self.ask_until if self.sit else self.x == self.stop)
        self.asking, face = asks, self.face(on, asks, over, now)
        self.lively = walking or over or bool(self.grab) or face not in ("", "sleep")
        talks = now < self.said_until
        seen = 1.0 if self.still else min(1.0, (now - self.came) / 0.25)
        key = (round(seen, 1), face, asks, talks and self.said, round(self.x), self.y, now % 4.3 < 0.13, tuple(self.colors), self.grab is None,
               round(now * (8 if face == "sleep" and not walking else 20)) if walking or face or len(self.colors) > 1 or self.colors == ["all"] else 0)
        if key == self.key and self.layer.shown:
            return False
        self.key = key
        self.layer.raw(self.layer.small(self.image(walking, asks, face, now), self.w, self.h), round(self.x), self.y, seen)
        return False


class One:
    """The body ClaudeDive has now: the creature when it is on the screen, else the button in the Claude window. Never both."""

    def __init__(self, live, button):
        self.live, self.button, self.pet = live, button, Pet()
        live.drop.pet = self.pet
        self.inside, self.since = False, 0.0

    def spot(self) -> tuple[int, int, int, int]:
        p = self.pet
        wide, high = round(64 * p.k), round(48 * p.k)
        return round(p.x) + (p.w - wide) // 2, p.y + p.h - high, wide, high

    at = property(lambda self: self.spot()[:2] if self.pet.out else self.button.at)
    w = property(lambda self: self.spot()[2] if self.pet.out else self.button.w)
    h = property(lambda self: self.spot()[3] if self.pet.out else self.button.h)
    k = property(lambda self: self.pet.k if self.pet.out else self.button.k)
    quit = property(lambda self: self.button.quit or self.pet.quit)  # a right click on either ends the program; "κρύψου" only sends the creature away
    level = property(lambda self: self.button.level, lambda self, v: setattr(self.button, "level", v))

    def dot(self) -> tuple[int, int] | None:
        if self.pet.out:
            x, y, wide, high = self.spot()
            return x + wide // 2, y + high // 2
        return self.button.dot()

    def place(self, on: bool = False) -> None:
        if not self.pet.out:
            self.button.place(on)

    def unseen(self) -> bool:
        """Another program of the person is in front and asked for quiet. Its place stays known, for a question that has to be asked."""
        if time.time() > self.live.drop.hush or self.live.on and not self.live.drop.guest or self.pet.hold:
            return False
        if self.pet.out:
            self.pet.go()
        b = self.button
        b.place(True)
        if b.layer.shown:
            ctypes.windll.user32.ShowWindow(b.layer.win, 0)
            b.layer.shown, b.drawn = False, None
        return True

    def step(self, on: bool) -> bool:
        live, p, keep = self.live, self.pet, self.live.keep
        if p.moved:
            p.moved, keep["pet_sit"] = False, p.sit
            live.save()
        if not p.grab:
            p.sit = keep.get("pet_sit")
        p.colors, (p.mood, p.mood_at) = keep.get("pet_color", []), live.drop.mood
        if live.called:
            live.called = False
            p.come()
        if p.asked_for:
            live.send_away(p.asked_for)
            p.asked_for = ""
        if self.unseen():
            return False
        asked, mine = p.asking, keep.get("pet", True) and bool(keep.get("agreed")) and time.time() > keep.get("pet_away", 0)
        if mine and not p.sit and not keep.get("pet_walk") and not p.grab:  # chosen, and no place yet: bottom right
            keep["pet_sit"] = p.sit = p.rest("right")
            live.save()
        if not on and not p.grab:  # in the Claude app its button is there to press; everywhere else the creature
            h = ctypes.windll.user32.GetForegroundWindow()
            inside = bool(h) and s.exe(h) == "claude" and self.button.wide(h)
            if inside != self.inside and time.time() - self.since > .3:
                self.inside = inside
            elif inside == self.inside:
                self.since = time.time()
        if p.hold and time.time() > p.hold:
            p.hold = 0.0
            p.go()
        mine = mine or bool(p.hold)
        if self.inside and mine and p.out and not on:
            p.go()
        mine = mine and not self.inside
        hit = p.step(on, mine)
        for x in (p, self.button):
            if x.files:
                live.dropped(x.files)
                x.files = []
        if hit:
            if asked and not on and live.allowed("code"):
                live.pen, live.pen_at = True, time.time()
            return True
        if p.out:
            b = self.button
            if b.layer.shown:
                ctypes.windll.user32.ShowWindow(b.layer.win, 0)
                b.layer.shown, b.drawn = False, None
            return False
        return self.button.step(on)
