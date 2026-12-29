"""Linux and Mac: the parts of the program behind the 97% warning and /replay. Loaded after deck.install, because the files of Windows below them ask for its stand-ins."""
from __future__ import annotations

import base64
import io
import sys
import threading
import time

import deck
import lang
import limits
import replay
from rules import Stop

say = lang.say


class Reel(replay.Reel):
    """The last 30 seconds of the work in a window, for /replay. In memory only, and only while the person allows pictures of windows."""

    def __init__(self):
        super().__init__(None)
        self.grab = lambda: None

    def look(self, cancel: threading.Event) -> None:
        from backends.base import Stop as Refused
        from PIL import Image, ImageChops
        small = None
        while not cancel.is_set():
            t0 = time.time()
            try:
                im = self.grab()
                if im:
                    im = im.convert("RGB")
                    im.thumbnail((replay.WIDE, replay.WIDE))
                    tiny = im.convert("L").resize((240, 150), Image.Resampling.BOX)
                    if small is None or not self.frames or sum(ImageChops.difference(tiny, small).histogram()[14:]) > 5 or t0 - self.frames[-1][0] > 4:
                        small, b = tiny, io.BytesIO()
                        im.save(b, "JPEG", quality=72)
                        with self.lock:
                            if not cancel.is_set():
                                self.frames.append((t0, b.getvalue()))
                                while self.frames and t0 - self.frames[0][0] > replay.LONG:
                                    self.frames.popleft()
            except (Refused, OSError, ValueError, IndexError, LookupError):
                pass
            cancel.wait(max(.1, .4 - (time.time() - t0)))


def again(waves, may: bool, r: Reel) -> None:
    """/replay"""
    with r.lock:
        frames, steps = list(r.frames), list(r.steps)
    if not may:
        raise Stop(say("Για να κρατάω εικόνες από τη δουλειά μου, άνοιξε το «Ένα παράθυρο που διαλέγεις» στις /άδειες.", "To keep pictures of my work, turn on “A window you choose” in /permissions."))
    if not frames:
        raise Stop(say("Δεν έχω κάτι να δείξω. Κρατάω μόνο τα τελευταία 30 δευτερόλεπτα δουλειάς σε ένα πρόγραμμα, για 10 λεπτά.", "Nothing to show. I keep only the last 30 seconds of work in a program, for 10 minutes."))
    if not waves.on:
        raise Stop(say("Αυτό θέλει τα εφέ στην οθόνη. Άνοιξέ τα στις /άδειες.", "This needs the effects on the screen. Turn them on in /permissions."))
    t0 = frames[0][0]
    p = waves.show("player")
    waves.say(p, {"frames": [[round(t - t0, 2), base64.b64encode(b).decode()] for t, b in frames], "steps": [[round(max(0, t - t0), 2), a, b] for t, a, b in steps if t >= t0 - .5], "to": str(deck.papers_home() / "Replays")})
    waves.play, old = p, getattr(waves, "play", None)
    waves.shut(old)


class Full(limits.Watch):
    """The warning at 97% of a limit of the plan."""

    def __init__(self, app):
        self.app = app
        live = deck.Live(sys.modules["server"], {"id": "", "state": "works"})
        live.answer = lambda text, hold=0: app.waves.rest("stop", "", text) if app.waves.on else app.tell({"k": "note", "text": text})
        super().__init__(live)

    def open(self, name: str, k: float, t: float):
        return self.app.waves.show("gauge")

    def tick(self) -> None:
        if self.app.waves.on:
            super().tick()
