"""The effects of ClaudeDive on Linux and the Mac, each in a small process of its own: the dive, the drop beside the mouse, the answer as a card of water, and the creature in the corner.
    waves.py card                     {"text": "..."} from stdin
    waves.py buddy                    lines from stdin: {"mood": "work|done|listen|stop"}; it leaves when stdin ends"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


class Waves:
    """For the window: what happens is told here, and the pictures follow. Without a screen that can show them nothing happens."""

    def __init__(self, on: bool):
        self.on, self.drop, self.pal, self.lock = on and self.can(), None, None, threading.Lock()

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
            if not self.pal or self.pal.poll() is not None:
                self.pal = self.run("waves.py", "buddy")
            self.say(self.drop, {"say": now[:60], "mood": "work"})
            self.say(self.pal, {"mood": "work"})

    def rest(self, mood: str = "done", now: str = "", text: str = "") -> None:
        """Nothing is being done any more."""
        with self.lock:
            drop, self.drop, pal, self.pal = self.drop, None, self.pal, None
        for p in (drop, pal):
            if p:
                self.say(p, {"say": now[:60], "mood": mood})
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


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8")
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what in ("can", "mouse"):
        import veil
        if what == "mouse":
            print(*veil.cursor())
        raise SystemExit(not veil.ready())
    {"card": card, "buddy": buddy}[what]()
