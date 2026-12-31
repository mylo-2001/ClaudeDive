"""/control: one window with what is spread over several commands: the model, how much it thinks, the limits, the jobs of today, the permissions and new versions.
It can do nothing by itself. Every press is one of the commands in ORDER, and runs as if the person had written it, with the same questions."""
from __future__ import annotations

import json
import os
import queue
import math
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import lang

say = lang.say
E, M, TOP, W, LEFT = 26, 22, 64, 860, 400
ORDER = re.compile(r"/(?:model [a-z0-9][a-z0-9.\[\]-]{1,60}|effort [a-z][a-z-]{1,19}|history \d{1,3} again|permissions|usage|update|doctor|help|look|theme)", re.ASCII)
LOOKS = "/look" if os.name == "nt" else "/theme"  # on Linux and Mac /look is a look at a window
STAYS = ("/model", "/effort", "/usage")  # after these the window shows the change; the others need the place
LIMITS = {"five_hour": say("5 ώρες", "5 hours"), "seven_day": say("Εβδομάδα", "Week"), "seven_day_opus": say("Εβδομάδα, Opus", "Week, Opus"), "seven_day_sonnet": say("Εβδομάδα, Sonnet", "Week, Sonnet")}


# ---------- what it shows
def facts(keep: dict, model: str, rights: tuple[int, int], jobs: list, version: str, ask: bool = True) -> dict:
    """jobs: [number, time, words, state], the newest first. ask: False gives only what is known already, at once."""
    import brain
    import engines
    import limits
    import local
    import update
    own = bool(local.ON)
    known = [] if own else (engines.mine() if ask else engines.KNOWN).get("models") or []
    here = SimpleNamespace(brain=SimpleNamespace(quick=model), keep=keep)
    now = brain.EFFORT or "low"
    with limits.LOCK:
        full = [[LIMITS[n], round(k, 3), limits.clock(t)] for n, (k, t) in limits.LAST.items() if n in LIMITS and t > time.time()]
    told = str(keep.get("update_told") or "")
    return {"version": version, "newer": told.lstrip("v") if update.number(told) > update.number(version) else "", "own": own,
            "models": [[engines.title(m), m["value"], engines.same(model, m)] for m in known][:6],
            "efforts": [[r[0], r[2], r[2] == now] for r in engines.options(here, "effort")][:6] if known else [],
            "limits": [] if own else full[:4], "rights": list(rights), "jobs": jobs[:6]}


def open_(run, give, want, gone=lambda: False) -> None:
    """run(): the process of the window; give(ask): the facts; want(order): does it as if it was written; gone(): the program ends."""
    p = run()

    def send() -> None:
        last, ask = None, False
        while p.poll() is None and not gone():
            try:
                x = json.dumps(give(ask))
            except Exception as e:  # noqa: BLE001 - without the list of models the rest still helps
                print("  control:", type(e).__name__, flush=True)
                x = last or json.dumps(give(False))
            try:
                if x != last:
                    p.stdin.write(x + "\n")
                    p.stdin.flush()
            except (OSError, ValueError):
                return
            last, ask = x, True
            time.sleep(1.2 if last else .1)
        try:
            p.stdin.close()
        except (OSError, ValueError):
            pass

    def hear() -> None:
        for line in p.stdout:
            if ORDER.fullmatch(line.strip()):
                want(line.strip())
    threading.Thread(target=send, daemon=True).start()
    threading.Thread(target=hear, daemon=True).start()


# ---------- shared with the other windows of Linux and Mac (shows.py)
END = object()


def rows() -> queue.Queue:
    q: queue.Queue = queue.Queue()

    def read() -> None:
        for line in sys.stdin:
            try:
                x = json.loads(line)
            except ValueError:
                continue
            if isinstance(x, dict):
                q.put(x)
        q.put(END)
    threading.Thread(target=read, daemon=True).start()
    return q


def shape(w: int, h: int, box: tuple, round_: float, blur: float, dark: float):
    """(the window as a mask, the same with its shadow)"""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    big = Image.new("L", (w * 2, h * 2))
    ImageDraw.Draw(big).rounded_rectangle([v * 2 for v in box], round_ * 2, fill=255)
    m = big.resize((w, h), Image.Resampling.BOX)
    return Image.merge("RGB", (m,) * 3), ImageChops.lighter(m, m.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: round(v * dark)))


# ---------- how it looks
class Center:
    """Draws one moment. It knows nothing of the window, so a test can ask for any moment."""

    def __init__(self, k: float, still: bool):
        import look
        from menu import CLAY, FONTS
        from PIL import ImageFont
        self.k, self.still, self.o, self.H = k, still, {}, 456
        self.W = W
        self.DARK, self.HIGH, self.INK, self.LOW, self.SOFT, self.LINE, self.CLAY = (tuple(c[:3]) for c in (look.DARK, look.HIGH, look.INK, look.LOW, look.SOFT, look.LINE, CLAY))
        f = lambda size, bold=False: ImageFont.truetype(FONTS[bold], round(size * k * 2))
        self.fonts = {"title": f(17, True), "small": f(12), "head": f(12.5, True), "text": f(13.5), "bold": f(13.5, True)}
        self.spots: dict[str, tuple] = {}
        self.warm: dict[str, float] = {}
        self.fill: dict[str, float] = {}
        self.over = self.sent = ""
        self.last, self.since, self.keys = None, 0.0, -1

    from player import Player as _P
    mix, ink, cut, tile, put = _P.mix, _P.ink, _P.cut, _P.tile, _P.put
    del _P

    def hear(self, x: dict) -> None:
        self.o, self.sent = x, ""
        self.lay()

    def lay(self) -> None:
        """Every place that can be pressed, with its order. In units of 100%."""
        o, s = self.o, {}
        s["close"] = (W - 48, 16, 30, 30)
        if o.get("newer"):
            s["/update"] = (W - 262, 15, 196, 32)

        def chips(rows, word, y):
            x = M
            for name, code, _ in rows:
                wide = min(LEFT - M, self.fonts["text"].getlength(name) / 2 / self.k + 26)
                if x + wide > LEFT + 2:
                    x, y = M, y + 38
                s[f"/{word} {code}"] = (x, y, wide, 32)
                x += wide + 7
            return y + 32
        self.y1 = TOP + 10
        y = chips(o.get("models") or [], "model", self.y1 + 24) if o.get("models") else self.y1 + 50
        self.y2 = y + 18
        y = chips(o["efforts"], "effort", self.y2 + 24) if o.get("efforts") else self.y2 - 18
        self.y3 = y + 18
        n = len(o.get("limits") or [])
        if not o.get("own"):
            s["/usage"] = (LEFT - 92, self.y3 - 5, 92, 27)
        self.low = max(self.y3 + 26 + max(1, n) * 40, TOP + 40 + 6 * 46) + 8
        for i, (num, *_, state) in enumerate(o.get("jobs") or []):
            if state != "no":
                s[f"/history {num} again"] = (W - M - 74, TOP + 38 + i * 46, 74, 30)
        wide = (W - 2 * M - 3 * 10) / 4
        for i, word in enumerate(("permissions", LOOKS[1:], "doctor", "help")):
            s["/" + word] = (M + i * (wide + 10), self.low, wide, 46)
        self.spots, self.H = s, self.low + 46 + M

    def hit(self, x: float, y: float) -> str:
        return next((n for n, (a, b, c, d) in self.spots.items() if a <= x < a + c and b <= y < b + d), "")

    def step(self, way: int) -> None:
        names = [n for n in self.spots if n != "close"]
        self.keys = (self.keys + way if self.keys >= 0 else 0 if way > 0 else -1) % len(names) if names else -1

    def focus(self) -> str:
        names = [n for n in self.spots if n != "close"]
        return names[self.keys] if 0 <= self.keys < len(names) else ""

    def on(self, name: str) -> bool:
        word, _, code = name[1:].partition(" ")
        return any(c == code and yes for _, c, yes in self.o.get({"model": "models", "effort": "efforts"}.get(word, ""), []))

    def busy(self, now: float) -> bool:
        return bool(self.sent) or any(.01 < v < .99 for v in self.warm.values()) or any(abs(v - k) > .003 for (n, k, _), v in zip(self.o.get("limits") or [], self.fill.values()))

    def frame(self, now: float, born: float):
        import button
        from PIL import Image
        dt = min(.1, now - (self.last or now))
        self.last = now
        if self.sent and now - self.since > 12:  # it did not change anything, and the reason stands beside the creature
            self.sent = ""
        o, z, F = self.o, self.k * 2, self.fonts
        near = lambda a, b, pace: b if self.still else a + (b - a) * (1 - math.exp(-dt * pace))
        im, d = self.tile(W, self.H)
        t = lambda x, y, words, font="text", color=None, anchor="lm": d.text((x * z, y * z), words, font=F[font], fill=color or self.INK, anchor=anchor)
        button.creature(d, (M + 19) * z, 33 * z, 1.05 * z, self.CLAY, self.DARK, bool(self.sent), now, 0, .3, self.still)
        t(M + 50, 25, say("Κέντρο ελέγχου", "Control Center"), "title")
        t(M + 50, 44, f"ClaudeDive {o.get('version', '')}", "small", self.SOFT)
        hot = {n: self.warm.setdefault(n, 0.0) for n in self.spots}
        for n in hot:
            hot[n] = self.warm[n] = near(self.warm[n], 1.0 if n in (self.over, self.focus()) else 0.0, 18)
        x, y, *_ = self.spots.get("close", (W - 48, 16))
        if hot.get("close", 0) > .02:
            d.ellipse((x * z, y * z, (x + 30) * z, (y + 30) * z), fill=self.mix(self.DARK, self.HIGH, hot["close"]))
        for a, b in (((10.5, 10.5), (19.5, 19.5)), ((19.5, 10.5), (10.5, 19.5))):
            d.line([((x + a[0]) * z, (y + a[1]) * z), ((x + b[0]) * z, (y + b[1]) * z)], fill=self.mix(self.SOFT, self.INK, hot.get("close", 0)), width=round(1.7 * z))
        d.line((M * z, TOP * z, (W - M) * z, TOP * z), fill=self.LINE, width=max(1, round(z / 2)))
        d.line(((LEFT + 24) * z, (TOP + 14) * z, (LEFT + 24) * z, (self.low - 14) * z if o else 374 * z), fill=self.LINE, width=max(1, round(z / 2)))

        def plate(name, words, main=False, soft=""):
            a, b, c, e = self.spots[name]
            g = hot[name]
            back = self.CLAY if main else self.mix(self.mix(self.DARK, self.LINE, .8), self.LOW, g)  # quiet until the mouse comes
            back = self.mix(back, self.INK, .12 * g) if main else back
            d.rounded_rectangle((a * z, b * z, (a + c) * z, (b + e) * z), min(e / 2, 13) * z, fill=back)
            if name == self.focus():
                d.rounded_rectangle((a * z, b * z, (a + c) * z, (b + e) * z), min(e / 2, 13) * z, outline=self.INK, width=round(1.4 * z))
            f = F["bold" if main or soft else "text"]
            if soft:
                t(a + 14, b + e / 2 - 8, self.cut(words, f, c - 24), "bold", self.ink(back))
                t(a + 14, b + e / 2 + 10, self.cut(soft, F["small"], c - 24), "small", self.ink(back))
            else:
                t(a + c / 2, b + e / 2, self.cut(words, f, c - 14), "bold" if main else "text", self.ink(back), "mm")
        if not o:
            t(M, TOP + 34, say("Μαζεύω τα στοιχεία…", "Collecting the facts…"), color=self.SOFT)
            return im.resize((round(W * self.k), round(self.H * self.k)), Image.Resampling.BOX)
        if "/update" in self.spots:
            plate("/update", say(f"Βάλε την {o['newer']}", f"Get {o['newer']}"), True)
        t(M, self.y1 + 6, say("Μοντέλο", "Model"), "head", self.SOFT)
        if not o["models"]:
            t(M, self.y1 + 36, say("Δουλεύει δικό σου μοντέλο", "A model of your own is working") if o.get("own") else say("Ρωτάω το Claude Code ποια έχεις…", "Asking Claude Code which ones you have…"), color=self.SOFT)
        if o["efforts"]:
            t(M, self.y2 + 6, say("Πόσο σκέφτεται", "How much it thinks"), "head", self.SOFT)
        for word, rows in (("model", o["models"]), ("effort", o["efforts"])):
            for name, code, yes in rows:
                n = f"/{word} {code}"
                plate(n, name, n == self.sent or yes and not self.sent.startswith("/" + word))
        t(M, self.y3 + 6, say("Όρια του πλάνου", "Limits of the plan"), "head", self.SOFT)
        if "/usage" in self.spots:
            plate("/usage", say("Δες τώρα", "Look now"))
        for i, (name, full, when) in enumerate(o["limits"]):
            y = self.y3 + 38 + i * 40
            v = self.fill[name] = near(self.fill.get(name, 0.0), full, 5)
            t(M, y, self.cut(name, F["text"], 150))
            t(LEFT, y, say(f"{round(full * 100)}% · μηδενίζει {when}", f"{round(full * 100)}% · resets {when}"), "small", self.SOFT, "rm")
            a, b, c, e = M * z, (y + 11) * z, LEFT * z, (y + 20) * z
            d.rounded_rectangle((a, b, c, e), (e - b) / 2, fill=self.LINE)
            if v > .01:
                front = a + max(e - b, (c - a) * v)
                d.rounded_rectangle((a, b, front, e), (e - b) / 2, fill=self.CLAY if full >= .85 else self.mix(self.HIGH, self.INK, .25))
        if not o["limits"]:
            t(M, self.y3 + 40, say("Χωρίς όρια", "No limits") if o.get("own") else say("Έρχονται με την επόμενη απάντηση", "They come with the next answer"), color=self.SOFT)
        x = LEFT + 48
        t(x, TOP + 16, say("Σήμερα", "Today"), "head", self.SOFT)
        for i, (num, at, words, state) in enumerate(o["jobs"]):
            y = TOP + 53 + i * 46
            t(x, y - 9, self.cut(words, F["text"], W - M - 86 - x))
            t(x, y + 9, f"{at} · {({'done': say('έγινε', 'done'), 'failed': say('δεν έγινε', 'did not work'), 'stopped': say('σταμάτησε', 'stopped')}).get(state, say('έγινε', 'done'))}", "small", self.SOFT)
            if (n := f"/history {num} again") in self.spots:
                plate(n, say("Ξανά", "Again"))
        if not o["jobs"]:
            t(x, TOP + 50, say("Σήμερα δεν έκανα κάτι ακόμα", "I did nothing yet today"), color=self.SOFT)
        a, b = o["rights"]
        for word, words, soft in (("permissions", say("Άδειες", "Permissions"), say(f"{a} από {b} ανοιχτές", f"{a} of {b} are on")), (LOOKS[1:], say("Εμφάνιση", "Look"), say("Χρώμα, μέγεθος, ζωάκι", "Colour, size, creature")),
                                  ("doctor", "Doctor", say("Τι δεν πάει καλά;", "What is wrong?")), ("help", say("Εντολές", "Commands"), say("Όλα όσα μπορώ", "All that I can do"))):
            plate("/" + word, words, soft=soft)
        return im.resize((round(W * self.k), round(self.H * self.k)), Image.Resampling.BOX)


# ---------- the window on Windows; on Linux and Mac it is in shows.py
def show() -> None:
    import ctypes
    from ctypes import wintypes as w

    import card
    import fx
    import screen as s
    from PIL import Image
    sys.stdin.reconfigure(encoding="utf-8")
    u, q, at = s.u, rows(), w.POINT()
    u.GetCursorPos(ctypes.byref(at))
    x1, y1, x2, y2 = card.work_area(at.x, at.y)
    k = min(s.scale(at.x, at.y), (x2 - x1) / (W + 2 * E), (y2 - y1) / (560 + 2 * E))
    c = Center(k, fx.calm())
    layer = win = X = Y = masks = None
    born, left, held, grab, front = time.time(), 0.0, False, (0, 0), False
    while True:
        now, msg = time.time(), w.MSG()
        while not q.empty():
            if (x := q.get()) is END:
                left = left or now
            else:
                c.hear(x)
        size = round((W + 2 * E) * k), round((c.H + 2 * E) * k)
        if layer is None or (layer.w, layer.h) != size:  # more rows came: a window of the new size in the same place
            old, layer = layer, fx.Layer(*size)
            layer.clicks, win = True, layer.win
            u.SetWindowLongW(win, -20, u.GetWindowLongW(win, -20) & ~(0x20 | 0x80 | 0x8000000) | 0x40000)
            u.SetWindowLongW(win, -16, u.GetWindowLongW(win, -16) | 0x100)
            u.SetWindowPos(win, ctypes.c_void_p(-2), 0, 0, 0, 0, 0x13)
            u.SetWindowTextW(win, say("Κέντρο ελέγχου", "Control Center"))
            X, Y = (round((x1 + x2 - layer.w) / 2) if X is None else X), max(y1, round((y1 + y2 - layer.h) / 2))
            masks, front = shape(layer.w, layer.h, tuple(v * k for v in (E, E, E + W, E + c.H)), 20 * k, 9 * k, .5), False
            old and old.close()
        u.GetCursorPos(ctypes.byref(at))
        c.over = c.hit((at.x - X) / k - E, (at.y - Y) / k - E) if u.WindowFromPoint(at) == win.value else ""
        while u.PeekMessageW(ctypes.byref(msg), win, 0, 0, 1):
            hit = ""
            if msg.message == 0x201 and now - born > .4:
                px, py = ctypes.c_short(msg.lParam & 0xFFFF).value / k - E, ctypes.c_short(msg.lParam >> 16 & 0xFFFF).value / k - E
                hit = c.hit(px, py)
                u.SetForegroundWindow(win)
                if not hit and py < TOP:
                    held, grab = True, (at.x - X, at.y - Y)
                    u.SetCapture(win)
            elif msg.message == 0x202:
                held = False
                u.ReleaseCapture()
            elif msg.message == 0x100:
                if msg.wParam == 0x09:
                    c.step(-1 if u.GetKeyState(0x10) & 0x8000 else 1)
                elif msg.wParam in (0x0D, 0x20):
                    hit = c.focus()
                elif msg.wParam == 0x1B:
                    left = left or now
            elif msg.message == 0x10:
                left = left or now
                continue
            if hit and not left:
                left = pressed(c, hit) and now or left
            u.DispatchMessageW(ctypes.byref(msg))
        if held and not u.GetAsyncKeyState(0x02 if u.GetSystemMetrics(23) else 0x01) & 0x8000:
            held = False
        if held:
            X, Y = at.x - grab[0], at.y - grab[1]
        come = 1.0 if c.still else fx.ease((now - born) / .45)
        out = 0.0 if not left else 1.0 if c.still else min(1.0, (now - left) / .2)
        if out >= 1:
            return layer.close()
        paint(layer, c, masks, now, born, X, Y + round((1 - come + out * .5) * 34 * k), come * (1 - out), Image)
        if not front:
            u.SetForegroundWindow(win)
            front = True
        lively = left or held or c.over or now - born < 1.5 or c.busy(now)
        time.sleep(max(.003, (.016 if lively and not c.still else .07) - (time.time() - now)))


def pressed(c: Center, hit: str) -> bool:
    """True when the window has to go."""
    if hit == "close":
        return True
    if c.sent or c.on(hit):  # one after the other; what is chosen already needs nothing
        return False
    print(hit, flush=True)
    c.sent, c.since = hit if hit.startswith(STAYS) else "", time.time()
    return not c.sent


def paint(layer, c: Center, masks, now: float, born: float, x: int, y: int, see: float, Image) -> None:
    from PIL import ImageChops
    im = Image.new("RGB", (layer.w, layer.h), c.DARK)
    im.paste(c.frame(now, born), (round(E * c.k), round(E * c.k)))
    r, g, b = ImageChops.multiply(im, masks[0]).split()
    layer.raw(Image.merge("RGBA", (b, g, r, masks[1])).tobytes(), x, y, see)


def do(live) -> None:
    """Windows: /control."""
    import screen as s
    from system import VERSION
    if (p := live.__dict__.get("center")) and p.poll() is None:
        raise s.Stop(say("Είναι ήδη ανοιχτό", "It is open already"))

    def run():
        live.center = s.tie(subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "show"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", creationflags=0x08000000))
        return live.center

    def give(ask: bool) -> dict:
        import panel
        have, day = live.keep.get("agreed", {}), time.strftime("%Y-%m-%d")
        on = sum(1 for n, *_ in panel.PARTS if n == "screen" or have.get(n, n == "splash"))
        jobs = [[x["n"], x["at"], x["text"][:120], "done"] for x in reversed(live.keep.get("did", [])) if x["day"] == day] if live.allowed("memory") else []
        return facts(live.keep, live.brain.quick if live.brain else "", (on, len(panel.PARTS)), jobs, VERSION, ask)
    open_(run, give, lambda order: live.typed.put({"text": order}), lambda: not live.on)
    live.show(say("Το κέντρο ελέγχου", "The Control Center"), "done")


if __name__ == "__main__" and sys.argv[1:] == ["show"]:
    show()
