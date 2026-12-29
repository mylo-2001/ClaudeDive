"""Watches how full the limits of the plan are. The numbers come with every answer of Claude, so watching costs nothing. At 97% a small porthole that fills with water stays on the
screen until the person decides: stop here, or go on. Only the limits that this plan has are looked at; with an API key or a local model there are none."""
from __future__ import annotations

import json
import math
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import lang
import screen as s

say = lang.say
FULL, NEAR = 0.97, 0.85
NAMES = {"five_hour": say("ορίου 5 ωρών", "5-hour limit"), "seven_day": say("εβδομαδιαίου ορίου", "weekly limit"), "seven_day_opus": say("εβδομαδιαίου ορίου για Opus", "weekly Opus limit"),
         "seven_day_sonnet": say("εβδομαδιαίου ορίου για Sonnet", "weekly Sonnet limit")}
LAST: dict[str, tuple[float, float]] = {}  # limit: (how full, when it starts again)
SEEN: set[tuple[str, float]] = set()  # the person already decided for these
AT = [0.0]
HELD = [0.0]  # until then Claude is not asked, because the person said stop
LOCK = threading.Lock()


def saw(x: dict) -> None:
    """One line of what Claude Code writes; most of them say nothing about limits."""
    if x.get("type") != "rate_limit_event":
        return
    rows = (x.get("rate_limit_info") or {}).get("unifiedWindows")
    good = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    with LOCK:
        for name, one in rows.items() if isinstance(rows, dict) else ():
            if isinstance(one, dict) and good(one.get("utilization")) and good(one.get("resetsAt")):
                at = float(one["resetsAt"])
                at = at / 1000 if at > 1e11 else at  # milliseconds
                if at < time.time() + 40 * 86400:
                    LAST[str(name)] = 1.0 if one.get("status") == "rejected" else min(1.0, max(0.0, one["utilization"])), at
        AT[0] = time.time()


def worst() -> tuple[str, float, float] | None:
    """(limit, how full, starts again) of the one that ends the work first and was not answered yet."""
    with LOCK:
        some = [(n, k, t) for n, (k, t) in LAST.items() if k >= FULL and t > time.time() and (n, t) not in SEEN]
    return max(some, key=lambda r: (r[1], r[2])) if some else None


def stale() -> bool:
    """Close to a limit, and nothing heard for ten minutes: a job of Claude Code may be using it up in a window of its own."""
    with LOCK:
        return not held() and any(NEAR <= k < 1 and t > time.time() for k, t in LAST.values()) and time.time() - AT[0] > 600


def held() -> bool:
    return HELD[0] > time.time()


def clock(t: float) -> str:
    return time.strftime("%H:%M" if t - time.time() < 20 * 3600 else "%d/%m %H:%M", time.localtime(t))


def guard() -> None:
    """Before a Claude starts."""
    if HELD[0] > time.time():
        raise s.Stop(say(f"Κρατάω το όριό σου ως τις {clock(HELD[0])}. Για να συνεχίσω: /όρια συνέχισε", f"I am saving your limit until {clock(HELD[0])}. To go on: /usage continue"))


class Watch:
    """Lives in the main program: opens the porthole, keeps its number right and takes the answer."""

    def __init__(self, live):
        self.live, self.p, self.of, self.told = live, None, None, None
        self.got: queue.Queue = queue.Queue()
        kept = live.keep.get("limit_held", 0)
        HELD[0] = float(kept) if isinstance(kept, (int, float)) and time.time() < kept < time.time() + 8 * 86400 else 0.0

    def tick(self) -> None:
        if __import__("local").ON:
            return self.close()
        while not self.got.empty():
            p, word = self.got.get()
            if p is self.p and self.of:
                self.decide(word)
        now = worst()
        if not now or HELD[0] > time.time():
            return self.close()
        name, k, t = now
        if not self.p or self.p.poll() is not None:
            self.p, self.told = self.open(name, k, t), None
            threading.Thread(target=self.hear, args=(self.p,), daemon=True).start()
        if self.told != (name, round(k, 2), t):
            self.told, self.of = (name, round(k, 2), t), (name, t)
            try:
                self.p.stdin.write(json.dumps(row(name, k, t)) + "\n")
                self.p.stdin.flush()
            except (OSError, ValueError):
                pass

    @staticmethod
    def open(name: str, k: float, t: float):
        return s.tie(subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "show"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", creationflags=0x08000000))

    def hear(self, p) -> None:
        for line in p.stdout:
            self.got.put((p, line.strip()))

    def decide(self, word: str) -> None:
        """'stop' or 'go' for the limit that is shown."""
        name, t = self.of
        SEEN.add((name, t))
        self.close()
        if word == "stop":
            hold(self.live, t)

    def close(self) -> None:
        if self.p:
            self.p.kill()
        self.p = self.of = self.told = None


def hold(live, until: float) -> None:
    HELD[0] = live.keep["limit_held"] = until
    live.save()
    if rest := getattr(live, "rest", None):  # Linux and Mac: the jobs are in one list
        rest()
    else:
        live.halt()
        __import__("hidden").stop()
        live.unwatch()
        if live.links:
            live.links.stop()
        if live.maker and live.maker.p:
            live.maker.p.kill()
            live.maker.p = None
        if live.brain:
            live.brain.stop()
    live.answer(say(f"Σταμάτησα. Κρατάω ό,τι έμεινε ως τις {clock(until)}. Για να συνεχίσω: /όρια συνέχισε\nΌσα ανοίγουν στα δικά τους παράθυρα του Claude Code δεν τα σταμάτησα.",
                    f"I stopped. What is left is saved until {clock(until)}. To go on: /usage continue\nWork in Claude Code's own windows was not stopped."), hold=16)


def say_so(live, text: str) -> bool:
    """/usage stop and /usage continue."""
    t = s.plain(text).strip()
    if t in ("συνεχισε", "συνεχεια", "continue", "go", "go on", "continuer", "weiter", "continuar", "continua"):
        HELD[0] = 0.0
        live.keep.pop("limit_held", None)
        live.save()
        if now := worst():
            SEEN.add((now[0], now[2]))
        live.answer(say("Εντάξει, συνεχίζω.", "All right, I go on."))
        return True
    if t in ("σταματα", "σταματησε", "stop", "pause", "arrete", "stopp", "para", "ferma"):
        with LOCK:
            times = [w for _, w in LAST.values() if w > time.time()]
        hold(live, min(times) if times else time.time() + 3600)
        return True
    return False


def row(name: str, k: float, t: float) -> dict:
    n = math.floor(k * 100 + 1e-6)
    of = NAMES.get(name, say("ορίου του πλάνου σου", "limit of your plan"))
    return {"k": k, "head": say(f"{n}% του {of}", f"{n}% of the {of}") if k < 1 else say("Το όριο τελείωσε", "The limit is reached"), "about": say(f"Ανανεώνεται {clock(t)}", f"Starts again {clock(t)}"),
            "ask": say("Να σταματήσω εδώ;", "Stop here?") if k < 1 else say("Ό,τι ζητάς τώρα θα αποτύχει.", "What you ask now will fail."), "stop": say("Σταμάτα", "Stop"), "go": say("Συνέχισε", "Go on"), "until": t}


# ---------- the porthole, in a process of its own ----------
W, H, E = 330, 132, 20


class Gauge:
    def __init__(self, k: float, still: bool):
        import fx
        from menu import FONTS
        from PIL import ImageFont
        self.k, self.still, self.o, self.level, self.over = k, still, None, 0.0, ""
        self.last, self.base, self.rim, self.shape = None, None, [], None
        size = round((W + 2 * E) * k), round((H + 2 * E) * k)
        if os.name == "nt":
            self.layer, u = fx.Layer(*size), s.u
            self.layer.clicks = True
            u.SetWindowLongW(self.layer.win, -20, u.GetWindowLongW(self.layer.win, -20) & ~0x20)
            u.SetWindowLongW(self.layer.win, -16, u.GetWindowLongW(self.layer.win, -16) | 0x100)
        else:
            self.layer = fx.Layer(*size, (E * k, E * k, W * k, H * k))

        def font(size, bold=False):
            try:
                return ImageFont.truetype(FONTS[bold], round(size * 2 * k))
            except OSError:
                return ImageFont.truetype("segoeui.ttf", round(size * 2 * k))
        self.font = font
        self.fonts = {n: font(*a) for n, a in {"head": (15.5, True), "about": (12.5,), "button": (13, True), "num": (17, True)}.items()}

    def fit(self, text: str, name: str, size: float, wide: float, bold: bool):
        """The font, smaller when a language needs more room."""
        f = self.fonts[name]
        while f.getlength(text) > wide * 2 * self.k and size > 10:
            size -= .5
            f = self.font(size, bold)
        return f

    def boxes(self) -> dict[str, tuple]:
        return {"stop": (124, 88, 212, 118), "go": (220, 88, 314, 118)}

    def still_part(self):
        """Everything that does not move, at the size of the screen; drawn again only when a word or the button under the mouse changes."""
        from menu import CLAY, DARK, HIGH, INK, LINE, LOW, SOFT
        from PIL import Image, ImageDraw
        now = json.dumps(self.o, sort_keys=True), self.over
        if now != self.last:
            self.last, z = now, self.k * 2
            im = Image.new("RGB", (round(W * z), round(H * z)), DARK)
            d = ImageDraw.Draw(im)
            d.text((124 * z, 25 * z), self.o["head"], font=self.fit(self.o["head"], "head", 15.5, 190, True), fill=INK, anchor="lm")
            d.text((124 * z, 47 * z), self.o["about"], font=self.fit(self.o["about"], "about", 12.5, 150, False), fill=SOFT, anchor="lm")
            d.text((124 * z, 67 * z), self.o["ask"], font=self.fit(self.o["ask"], "about", 12.5, 190, False), fill=INK, anchor="lm")
            for name, (x1, y1, x2, y2) in self.boxes().items():
                hot, main = self.over == name, name == "stop"
                grow = 1 if hot else 0
                d.rounded_rectangle([v * z for v in (x1 - grow, y1 - grow, x2 + grow, y2 + grow)], 9 * z, fill=CLAY if main else HIGH if hot else LOW, outline=None if main else LINE, width=max(1, round(z * .7)))
                d.text(((x1 + x2) / 2 * z, (y1 + y2) / 2 * z), self.o[name], font=self.fit(self.o[name], "button", 13, x2 - x1 - 12, True), fill=self.on(CLAY) if main else self.on(HIGH if hot else LOW), anchor="mm")
            self.base = im.resize((round(W * self.k), round(H * self.k)), Image.Resampling.LANCZOS)
        return self.base

    @staticmethod
    def on(back: tuple) -> tuple:
        from menu import DARK, INK
        lum = lambda c: .299 * c[0] + .587 * c[1] + .114 * c[2]
        return max((DARK, INK), key=lambda c: abs(lum(c) - lum(back)))

    def draw(self, now: float):
        import button
        from menu import CLAY, DARK, HIGH, INK
        from PIL import Image, ImageDraw
        im, z = self.still_part().copy(), self.k * 2
        R = 47  # the porthole with its rim
        n, r = round(2 * R * z), 44 * z
        glass = Image.new("RGB", (n, n), DARK)
        g = ImageDraw.Draw(glass)
        m = n / 2
        g.ellipse((m - r, m - r, m + r, m + r), fill=tuple(round(c * .75) for c in DARK))
        top = m + r - 2 * r * self.level * .93
        wave = 0 if self.still else 2.4 * z
        surface = lambda x, a=0.0: top + wave * (.7 * math.sin(x / (13 * z) + now * 2.4 + a) + .3 * math.sin(x / (6 * z) - now * 3.3))
        sea = Image.new("L", (n, n))
        ImageDraw.Draw(sea).polygon([(0, n), *((x, surface(x)) for x in range(0, n + 8, 8)), (n, n)], fill=255)
        text, font = f"{math.floor(self.o['k'] * 100 + 1e-6)}%", self.fonts["num"]
        g.polygon([(0, n), *((x, surface(x, 1.6) - 2 * z) for x in range(0, n + 8, 8)), (n, n)], fill=tuple(round(a + (b - a) * .45) for a, b in zip(DARK, CLAY)))
        g.text((m, m + 3 * z), text, font=font, fill=INK, anchor="mm")
        water = Image.new("RGB", (n, n), CLAY)
        w = ImageDraw.Draw(water)
        if not self.still:
            for i in range(6):  # bubbles rise and end at the surface
                t = (now * (.24 + i * .035) + i * .37) % 1
                x, y, b = m + r * (-.62 + .25 * i) + math.sin(now * 2 + i) * 2 * z, m + r - t * (m + r - top), (1.1 + i % 3 * .7) * z
                if y - b > top + 3 * z:
                    w.ellipse((x - b, y - b, x + b, y + b), outline=self.on(CLAY), width=max(1, round(z * .5)))
        w.text((m, m + 3 * z), text, font=font, fill=self.on(CLAY), anchor="mm")
        glass.paste(water, (0, 0), sea)
        if not self.rim:
            hole = Image.new("L", (n, n))
            ImageDraw.Draw(hole).ellipse((m - r, m - r, m + r, m + r), fill=255)
            self.rim.append(hole)
        out = Image.new("RGB", (n, n), DARK)
        out.paste(glass, (0, 0), self.rim[0])
        ImageDraw.Draw(out).ellipse((m - r - 2 * z, m - r - 2 * z, m + r + 2 * z, m + r + 2 * z), outline=HIGH, width=max(2, round(2.2 * z)))
        im.paste(out.resize((round(2 * R * self.k),) * 2, Image.Resampling.BOX), (round((62 - R) * self.k), round((66 - R) * self.k)))
        hop = 0 if self.still else math.sin(now * 3.2) * 1.5
        c = Image.new("RGB", (round(30 * z), round(24 * z)), DARK)
        button.creature(ImageDraw.Draw(c), 15 * z, (12 + hop) * z, .74 * z, CLAY, DARK, True, now, 0, .3, self.still)
        im.paste(c.resize((round(30 * self.k), round(24 * self.k)), Image.Resampling.BOX), (round(284 * self.k), round(35 * self.k)))
        return im

    def frame(self, now: float, born: float, out: float) -> tuple:
        """The whole window with its shadow, and how far it is in (0-1)."""
        import fx
        from PIL import Image, ImageChops, ImageDraw, ImageFilter
        come = 1.0 if self.still else fx.ease((now - born) / .5)
        self.level = self.o["k"] * (1.0 if self.still else fx.glide((now - born - .25) / 1.3))
        if not self.shape:
            size = self.layer.w, self.layer.h
            big = Image.new("L", (size[0] * 2, size[1] * 2))
            ImageDraw.Draw(big).rounded_rectangle([v * self.k * 2 for v in (E, E, E + W, E + H)], 18 * self.k * 2, fill=255)
            m = big.resize(size, Image.Resampling.BOX)
            self.shape = Image.merge("RGB", (m,) * 3), ImageChops.lighter(m, m.filter(ImageFilter.GaussianBlur(7 * self.k)).point(lambda v: round(v * .45)))
        im = Image.new("RGB", self.shape[0].size)
        im.paste(self.draw(now), (round(E * self.k), round(E * self.k)))
        r, g, b = ImageChops.multiply(im, self.shape[0]).split()
        return Image.merge("RGBA", (b, g, r, self.shape[1])), come * (1 - out)


def show() -> None:
    """Rows come in one per line; 'stop' or 'go' goes out. It leaves by itself when the limit starts again or the program ends."""
    import ctypes
    from ctypes import wintypes as w

    import card
    import fx
    u, rows, gone = s.u, queue.Queue(), threading.Event()

    def read() -> None:
        for line in sys.stdin:
            rows.put(json.loads(line))
        gone.set()
    threading.Thread(target=read, daemon=True).start()
    at = w.POINT()
    u.GetCursorPos(ctypes.byref(at))
    x1, y1, x2, y2 = card.work_area(at.x, at.y)
    g, born, answer, left = Gauge(max(1.0, u.GetDpiForSystem() / 96), fx.calm()), 0.0, "", 0.0
    X, Y = round(x2 - (W + E + 18) * g.k), round(y1 + (18 - E) * g.k)
    while not gone.is_set():
        now = time.time()
        while not rows.empty():
            g.o, born = rows.get(), born or now
        if not g.o:
            time.sleep(.05)
            continue
        if now > g.o["until"]:
            answer, left = answer or "over", left or now
        u.GetCursorPos(ctypes.byref(at))
        px, py = (at.x - X) / g.k - E, (at.y - Y) / g.k - E
        g.over = next((n for n, (a, b, c, d) in g.boxes().items() if a <= px <= c and b <= py <= d), "")
        msg = w.MSG()
        while u.PeekMessageW(ctypes.byref(msg), g.layer.win, 0, 0, 1):
            if msg.message == 0x201 and not answer and now - born > .6:  # a click that was meant for what was here before does not count
                mx, my = ctypes.c_short(msg.lParam & 0xFFFF).value / g.k - E, ctypes.c_short(msg.lParam >> 16 & 0xFFFF).value / g.k - E
                if hit := next((n for n, (a, b, c, d) in g.boxes().items() if a <= mx <= c and b <= my <= d), ""):
                    answer, left = hit, now
                    if hit in ("stop", "go"):
                        print(hit, flush=True)
            u.DispatchMessageW(ctypes.byref(msg))
        out = 0.0 if not left else 1.0 if g.still else min(1.0, (now - left) / .22)
        im, k = g.frame(now, born, out)
        g.layer.raw(im.tobytes(), X, Y - round((1 - k) * 26 * g.k), k)
        if out >= 1:
            break
        busy = now - born < 1.8 or left or g.over
        time.sleep(.25 if g.still else max(.004, (.016 if busy else .09) - (time.time() - now)))


if __name__ == "__main__" and sys.argv[1:] == ["show"]:
    show()
