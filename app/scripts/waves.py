"""The effects of ClaudeDive on Linux and the Mac, each in a small process of its own: the dive, the drop beside the mouse, the answer as a card of water, and the creature in the corner.
    waves.py card                     {"text": "..."} from stdin
    waves.py buddy                    lines from stdin: {"mood": "work|done|listen|stop"}; it leaves when stdin ends"""
from __future__ import annotations

import base64
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import lang

HERE = Path(__file__).resolve().parent


class Waves:
    """For the window: what happens is told here, and the pictures follow. Without a screen that can show them nothing happens."""

    def __init__(self, on: bool):
        self.on, self.drop, self.pal, self.mate, self.lock = on and self.can(), None, None, None, threading.Lock()
        self.arrow, self.arrived, self.drawn = None, threading.Event(), None

    @staticmethod
    def can() -> bool:
        try:  # in a process of its own: an effect must never end the program
            return subprocess.run([sys.executable, str(HERE / "waves.py"), "can"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def run(self, *order: str):
        return subprocess.Popen([sys.executable, *order], cwd=HERE, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, encoding="utf-8", start_new_session=True)

    def say(self, p, x: dict) -> None:
        try:
            p.stdin.write(json.dumps(x) + "\n")
            p.stdin.flush()
        except (OSError, ValueError):
            pass

    def stay(self, place: list | None, heard) -> None:
        """The creature on the desktop: it stays, and heard(x) gets what the mouse does to it."""
        if not self.on or self.here():
            return
        p = subprocess.Popen([sys.executable, "mate.py", *([json.dumps(place)] if place else [])], cwd=HERE, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", start_new_session=True)
        self.mate = p

        def read() -> None:
            for line in p.stdout:
                try:
                    x = json.loads(line)
                except ValueError:
                    continue
                if isinstance(x, dict):
                    heard(x)
        threading.Thread(target=read, daemon=True).start()

    def here(self) -> bool:
        return bool(self.mate and self.mate.poll() is None)

    def pet(self, **x) -> None:
        if self.here():
            self.say(self.mate, x)

    def leave(self) -> None:
        p, self.mate = self.mate, None
        try:
            p and p.stdin.close()
        except (OSError, ValueError):
            pass

    def show(self, what: str, heard=None, pipe: bool = False):
        """One of shows.py; heard(line) gets what it answers."""
        p = subprocess.Popen([sys.executable, "shows.py", what], cwd=HERE, stdin=subprocess.PIPE, stdout=subprocess.PIPE if heard or pipe or what == "gauge" else subprocess.DEVNULL, stderr=subprocess.DEVNULL, encoding="utf-8", start_new_session=True)
        if heard:
            threading.Thread(target=lambda: [heard(x.strip()) for x in p.stdout], daemon=True).start()
        return p

    @staticmethod
    def shut(p) -> None:
        try:
            p and p.stdin.close()
        except (OSError, ValueError):
            pass

    def point(self, x: float, y: float, pace: float = 3.0) -> None:
        """Our own pointer goes there. Comes back when it has arrived."""
        if not self.on:
            return
        first = not self.arrow or self.arrow.poll() is not None
        if first:
            self.arrow = self.show("arrow", lambda line: self.arrived.set())
        self.arrived.clear()
        self.say(self.arrow, {"at": [x, y], "pace": pace})
        self.arrived.wait(2.5 if first else .8)

    def lift(self) -> None:
        """The work with the pointer is over."""
        p, self.arrow = self.arrow, None
        self.shut(p)

    def mark(self, marks: list[dict], long: float):
        """Circles and arrows drawn by hand; new ones take the place of the old ones."""
        self.shut(self.drawn)
        self.drawn = None
        if self.on and marks:
            self.drawn = self.show("marks")
            self.say(self.drawn, {"marks": marks, "for": long})
            return self.drawn
        return None

    def hole(self):
        """The porthole of a job in the hidden browser: tell(what, at, picture), and tell(mood=...) at its end."""
        if not self.on:
            return None
        p = self.show("hole")

        def tell(what: str = "", at=None, picture: bytes | None = None, mood: str = "") -> None:
            what = what or (lang.say("Έτοιμο", "Done") if mood == "done" else lang.say("Σταμάτησε", "Stopped") if mood else "")
            self.say(p, {**({"say": " ".join(what.split())[:90]} if what else {}), **({"at": [round(at[0]), round(at[1])]} if at else {}), **({"pic": base64.b64encode(picture).decode()} if picture else {}), **({"mood": mood} if mood else {})})
            if mood:
                self.shut(p)
        return tell

    def dive(self, word: str = "") -> None:
        if self.on:
            at = [] if not word else [*map(str, self.mouse()), word]
            self.run("dive.py", *at).stdin.close()

    def mouse(self) -> tuple[int, int]:
        try:
            x, y = subprocess.run([sys.executable, str(HERE / "waves.py"), "mouse"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10).stdout.split()
            return int(x), int(y)
        except (OSError, ValueError, subprocess.SubprocessError):
            return 400, 300

    def work(self, now: str) -> None:
        """Something is being done: the drop goes along with the mouse and says what."""
        with self.lock:
            if not self.on:
                return
            if not self.drop or self.drop.poll() is not None:
                self.drop = self.run("fx.py", "companion")
            self.pet(mood="work")
            if not self.here() and (not self.pal or self.pal.poll() is not None):
                self.pal = self.run("waves.py", "buddy")
            self.say(self.drop, {"say": now[:60], "mood": "work"})
            self.pal and self.say(self.pal, {"mood": "work"})

    def rest(self, mood: str = "done", now: str = "", text: str = "") -> None:
        """Nothing is being done any more."""
        with self.lock:
            drop, self.drop, pal, self.pal = self.drop, None, self.pal, None
        for p in (drop, pal):
            if p:
                self.say(p, {"say": now[:60], "mood": mood})
        self.pet(mood=mood)
        if self.on and text:
            p = self.run("waves.py", "card")
            self.say(p, {"text": text})
            p.stdin.close()

        def later() -> None:
            for p in (drop, pal):
                try:
                    p and p.stdin.close()
                except (OSError, ValueError):
                    pass
        threading.Timer(1.2, later).start()

    def off(self) -> None:
        self.rest("stop")
        self.leave()
        self.lift()
        self.mark([], 0)
        self.on = False


def buddy() -> None:
    """The creature comes in along the lower edge of the screen, sits in the corner and shows how the work goes."""
    import numpy as np
    from PIL import Image, ImageDraw

    import crab
    import fx
    import veil
    k, still = veil.scale(), fx.calm()
    z = 2.6 * k
    n = round(34 * z)
    layer, mood, over = fx.Layer(n, n), ["work"], [0.0]

    def listen() -> None:
        for line in sys.stdin:
            try:
                mood[0] = json.loads(line).get("mood", mood[0])
            except ValueError:
                pass
        over[0] = time.time()
    threading.Thread(target=listen, daemon=True).start()
    at = fx.cursor()
    x1, y1, x2, y2 = veil.work_area(at.x, at.y)
    home, born = x2 - n - 22 * k, time.time()
    while True:
        now = time.time()
        come = 1.0 if still else fx.ease((now - born) / 1.5)
        go = 0.0 if not over[0] else 1.0 if still else fx.glide((now - over[0]) / .7)
        if go >= 1:
            return layer.close()
        x = x2 + (home - x2) * come
        im = Image.new("RGBA", (n, n))
        crab.figure(ImageDraw.Draw(im), n / 2, n / 2 + 4 * z, z, crab.body([], now, still), crab.FACES.get(mood[0], "think"), come < .97, now - born, still)
        a = np.asarray(im, np.float32) / 255
        if fx.GLASS:  # light from above on its body
            y = np.linspace(0, 1, n, dtype=np.float32)[:, None]
            a = np.dstack([a[..., :3] + (1 - a[..., :3]) * (np.exp(-((y - .3) / .12) ** 2) * .34)[..., None], a[..., 3] * .93])
        layer.put(a[..., :3] * a[..., 3:], a[..., 3], round(x), round(y2 - n + n * .16 + n * go), 1 - go)
        time.sleep(1 / 30)


def card() -> None:
    import card as c
    import fx
    import veil
    text = str(json.loads(sys.stdin.readline())["text"])
    row = [x.strip(" #*|-") for x in text.splitlines() if x.strip(" #*|-")]
    short = "\n".join(row[:4])
    short = short if len(short) <= 260 else short[:257].rsplit(" ", 1)[0] + "…"
    p, k = fx.cursor(), veil.scale()
    x1, y1, x2, y2 = veil.work_area(p.x, p.y)
    one = c.Card(short, at=(0, 0), start=(p.x, p.y), hold=min(14, 4 + len(short) / 15), size=k)
    one.place((x2 - one.cw - 26 * k, y1 + 26 * k))
    one.show()


def stand_in() -> None:
    """The files that draw on Windows find here what they ask of it."""
    from types import SimpleNamespace

    from PIL import ImageFont

    import deck
    import veil
    from rules import Stop, hush, plain

    def cursor(ref) -> None:
        p = veil.cursor()
        ref._obj.x, ref._obj.y = p.x, p.y

    def nothing(*a) -> int:
        return 0
    u = SimpleNamespace(GetDpiForSystem=lambda: 96 * veil.scale(), GetCursorPos=cursor, IsWindow=nothing, IsIconic=nothing, WindowFromPoint=nothing, GetAncestor=nothing)
    deck.module("screen", Stop=Stop, plain=plain, hush=hush, tie=lambda p: p, STATE=Path(), KEYLIKE=None, u=u)
    deck.module("coder", NAME="claude")
    deck.module("files")
    deck.module("brain", MODELS={}, EFFORT="")
    sys.modules["button"] = __import__("crab")  # the creature is drawn there
    import card
    import fx
    card.work_area, real = veil.work_area, ImageFont.truetype
    ImageFont.truetype = lambda font, *a, **k: real(fx.FONT if str(font).startswith("segoe") or str(font) == "seguisb.ttf" else font, *a, **k)


def team(what: str) -> None:
    """The card and the drops of the helpers."""
    stand_in()
    __import__(what).show()


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8")
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what in ("can", "mouse"):
        import veil
        if what == "mouse":
            print(*veil.cursor())
        raise SystemExit(not veil.ready())
    {"card": card, "buddy": buddy, "crew": lambda: team("crew"), "swarm": lambda: team("swarm")}[what]()
