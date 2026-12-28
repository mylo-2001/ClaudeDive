"""/replay: the last 30 seconds of what ClaudeDive did, picture by picture with its steps, to see where something went wrong. It looks only while ClaudeDive itself works in a window,
never at private windows, password managers or banks. Everything stays in the memory of the program for ten minutes; a file is made only when the person presses Save."""
from __future__ import annotations

import base64
import io
import json
import re
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

import lang
import screen as s

say = lang.say
LONG, WIDE, KEEP = 30, 900, 600


class Reel:
    def __init__(self, live):
        self.live, self.frames, self.steps, self.on, self.lock, self.end = live, deque(maxlen=70), deque(maxlen=60), False, threading.Lock(), 0.0

    cancel = threading.Event()  # one for every recording, so an old thread cannot go on in the next one

    def start(self) -> None:
        with self.lock:
            if self.on:
                return
            self.frames.clear()
            self.steps.clear()
            self.on, self.cancel = True, threading.Event()
        threading.Thread(target=self.look, args=(self.cancel,), daemon=True).start()

    def stop(self) -> None:
        with self.lock:
            self.on, self.end = False, time.time()
            self.cancel.set()

    def clear(self) -> None:
        with self.lock:
            self.frames.clear()
            self.steps.clear()

    def step(self, step: dict, wrong: str = "") -> None:
        if not self.on or "say" in step and not step["say"] and len(step) == 1:
            return
        w = words(step)
        if wrong and self.steps and self.steps[-1][1] == w:
            self.steps[-1] = (self.steps[-1][0], w, wrong[:120])
        else:
            self.steps.append((time.time(), w, wrong[:120]))

    def look(self, cancel: threading.Event) -> None:
        """Only in memory; no picture touches the disk."""
        import sight
        from PIL import Image, ImageChops
        small = None
        while not cancel.is_set():
            t0 = time.time()
            try:
                h = self.live.target()
                if h and not sight.private(h, True) and not s.hush(s.title(h)):
                    im = s.picture(h)
                    if sight.private(h, True) or s.hush(s.title(h)):  # it changed to something private meanwhile
                        continue
                    im.thumbnail((WIDE, WIDE))
                    tiny = im.convert("L").resize((240, 150), Image.Resampling.BOX)
                    if small is None or sum(ImageChops.difference(tiny, small).histogram()[14:]) > 5 or t0 - self.frames[-1][0] > 4:
                        small, b = tiny, io.BytesIO()
                        im.save(b, "JPEG", quality=72)
                        with self.lock:
                            if not cancel.is_set():
                                self.frames.append((t0, b.getvalue()))
                                while self.frames and t0 - self.frames[0][0] > LONG:
                                    self.frames.popleft()
            except (s.Stop, OSError, ValueError, IndexError):
                pass
            finally:
                cancel.wait(max(.1, .4 - (time.time() - t0)))

    def tick(self) -> None:
        if self.frames and not self.on and time.time() - self.end > KEEP:
            self.clear()


def words(step: dict) -> str:
    """One line for a step. What was written stands in the picture; here only that something was."""
    names = {"click": say("πάτησα", "pressed"), "double": say("διπλό κλικ", "double click"), "right": say("δεξί κλικ", "right click"), "pick": say("διάλεξα", "chose"), "menu": say("μενού", "menu"), "set": say("συμπλήρωσα", "filled in"),
             "type": say("έγραψα", "wrote"), "paste": say("επικόλλησα", "pasted"), "keys": say("πλήκτρα", "keys"), "scroll": say("κύλησα", "scrolled"), "open": say("άνοιξα", "opened"), "site": say("σελίδα", "page"), "drag": say("έσυρα", "dragged"),
             "wait": say("περίμενα", "waited"), "until": say("περίμενα", "waited"), "look": say("κοίταξα", "looked"), "say": say("είπα", "said"), "routine": say("ξεκίνησα", "started")}
    k = next((k for k in step if k in names), "")
    v = "" if k in ("type", "paste", "say", "wait", "routine") else step.get(k)
    v = " → ".join(map(str, v)) if isinstance(v, list) and all(isinstance(x, str) for x in v) else v if isinstance(v, str) else ""
    v = "" if s.hush(v) else "".join(c for c in v if c.isprintable())[:44]
    return f"{names.get(k, next(iter(step), '…'))[:20]}{': ' + v if v else ''}"


def do(live) -> None:
    r = live.reel
    with r.lock:
        frames, steps = list(r.frames), list(r.steps)
    if not frames:
        raise s.Stop(say("Δεν έχω κάτι να δείξω. Κρατάω μόνο τα τελευταία 30 δευτερόλεπτα δουλειάς, για 10 λεπτά", "Nothing to show. I keep only the last 30 seconds of work, for 10 minutes"))
    t0 = frames[0][0]
    import coder
    o = {"frames": [[round(t - t0, 2), base64.b64encode(b).decode()] for t, b in frames], "steps": [[round(max(0, t - t0), 2), a, b] for t, a, b in steps if t >= t0 - .5], "to": str(coder.home() / "Replays")}
    p = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "show"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    try:
        p.stdin.write(json.dumps(o).encode())
        p.stdin.close()
    except OSError:
        raise s.Stop(say("Δεν άνοιξε το παράθυρο, πες το ξανά", "The window did not open, say it again")) from None
    p.stdin = None
    s.tie(p)
    live.show(say("Να τι έκανα", "This is what I did"), "done")


if __name__ == "__main__" and sys.argv[1:] == ["show"]:
    import player
    player.show()
