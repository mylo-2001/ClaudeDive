"""The live stream: while a job runs, this computer keeps its eyes on the window, also while Claude thinks and while a button is pressed.
Claude takes pictures, not film. So the film is watched here, several times a second, and Claude gets what matters of it:
- only the part that changed, instead of the whole window again (Claude still has the picture before in the same conversation),
- small pictures of what came and went in between, like a message that was there for a second,
- at once, when a window appears that nobody expected: the steps that were planned without it are dropped.
A window that does not move costs nothing. Nothing is saved. The same file works on Windows, Linux and Mac; each brings its own grab() and tops()."""
from __future__ import annotations

import io
import re
import threading
import time
from collections import deque

import numpy as np
from PIL import Image, ImageChops

from rules import plain

TINY = 4 / (96 * 54)  # four cells: a written word counts, a blinking cursor does not
MOST, PART = 3, .34  # small pictures for one look; how much of the window may have changed when only that part is sent
CHANGE = re.compile(r"\b(?:οχι|λαθοσ|αντι|αλλαξ\w*|αλλο|αλλη|μην?|διορθωσ\w*|σβησ\w*|καλυτερα|εννοω|εννοουσα|περιμενε|no|not|wrong|instead|change|rather|wait|nein|falsch|stattdessen|non|faux|plutot|mal|mejor|invece|errado|nao)\b")


def cells(im: Image.Image) -> np.ndarray:
    return np.asarray(im.convert("L").resize((96, 54), Image.Resampling.BOX), np.int16)


def moved(a: np.ndarray | None, b: np.ndarray) -> float:
    return 1.0 if a is None else float((abs(a - b) > 10).mean())


def jpeg(im: Image.Image, quality: int = 80) -> bytes:
    b = io.BytesIO()
    im.convert("RGB").save(b, "JPEG", quality=quality)
    return b.getvalue()


def part(old: Image.Image | None, now: Image.Image) -> tuple[int, int, int, int] | None:
    """Where two pictures differ: (left, top, right, bottom) with some room around it. () when they are the same, None when the whole one is needed."""
    if old is None or old.size != now.size:
        return None
    d = ImageChops.difference(old.convert("L"), now.convert("L")).point(lambda v: 255 if v > 14 else 0)
    box = d.getbbox()
    if not box or box[2] - box[0] <= 3 and box[3] - box[1] <= 40:  # nothing, or a blinking cursor
        return ()
    x0, y0, x1, y1 = box[0] - 40, box[1] - 28, box[2] + 40, box[3] + 28
    x0, y0, x1, y1 = max(0, min(x0, x1 - 240)), max(0, min(y0, y1 - 130)), min(now.width, max(x1, x0 + 240)), min(now.height, max(y1, y0 + 130))
    return None if (x1 - x0) * (y1 - y0) > PART * now.width * now.height else (x0, y0, x1, y1)


def lines(old: list[str] | None, now: list[str]) -> str | None:
    """What is new and what is gone in a list. None when the whole list is shorter or clearer."""
    if old is None:
        return None
    new, gone = [x for x in now if x not in set(old)], [x for x in old if x not in set(now)]
    if len(new) + len(gone) > max(6, len(now) // 2):
        return None
    return ("New or different:\n" + "\n".join(new) if new else "Nothing new.") + ("\nNot there any more:\n" + "\n".join(gone) if gone else "")


class Memory:
    """What Claude has seen in this conversation, so that the next look holds only what is different. begin() at each new conversation."""
    WHOLE = 5  # after so many parts the whole window comes again

    def __init__(self):
        self.begin()

    def begin(self) -> None:
        self.at, self.im, self.rows, self.n = None, None, None, 0

    def next(self, where, im: Image.Image, rows: list[str]) -> tuple[Image.Image | None, str, str]:
        """(picture or None, the words that belong to it, the list). where: the window and its size."""
        old, was, same = self.im, self.rows, self.at == (where, im.size)
        self.at, self.im, self.rows = (where, im.size), im, rows
        box = part(old, im) if same and self.n < self.WHOLE else None
        if box is None:
            self.n = 0
            return im, "", "\n".join(rows)
        self.n += 1
        few = lines(was, rows)
        listed = f"(only what changed since the last list, the others are as before)\n{few}" if few is not None else "\n".join(rows)
        if box == ():
            return None, "No new picture: the window looks exactly as in the last one.\n", listed
        return im.crop(box), (f"The picture is only the part of the window that changed: its upper left corner is at [{box[0]}, {box[1]}] of the whole picture you know, same scale. "
                              "All the rest is still exactly as you saw it, you can rely on that. Places you give are always those of the WHOLE picture.\n"), listed


class Flow(threading.Thread):
    """grab(): a small picture of the window, or None while it must not be seen. tops(): {window: its title} of this program."""

    def __init__(self, grab, tops=lambda: {}, each: float = .14):
        super().__init__(daemon=True)
        self.grab, self.tops, self.each, self.off = grab, tops, each, threading.Event()
        self.film: deque = deque(maxlen=24)  # (when, cells, picture)
        self.last, self.known, self.fresh, self.looks, self.at = None, None, {}, 0, time.time()

    def run(self) -> None:
        turn = 0
        while not self.off.is_set():
            t0 = time.time()
            try:
                self.look(turn)
            except Exception:  # noqa: BLE001 - the job goes on without the stream when a window can not be read
                pass
            turn += 1
            used = time.time() - t0
            self.off.wait(max(self.each - used, used, .03))  # never more than half of the time

    def look(self, turn: int = 0) -> None:
        im = self.grab()
        now = time.time()
        if im is None:
            self.film.clear()  # what was taken just before may show it already
            self.last = None
        else:
            c = cells(im)
            self.looks += 1
            if moved(self.last, c) > TINY:
                self.last = c
                im = im.copy()
                im.thumbnail((512, 512))
                self.film.append((now, c, im))
        if turn % 2 == 0:
            tops = self.tops()
            if self.known is None:
                self.known = set(tops)
            for x, title in tops.items():
                if x not in self.known and x not in self.fresh:
                    self.fresh[x] = (now, title)
            self.fresh = {x: v for x, v in self.fresh.items() if x in tops}

    def sent(self) -> None:
        """Claude gets a look now: what comes after this is news."""
        self.at = time.time()
        self.known = (self.known or set()) | set(self.fresh)
        self.fresh = {}

    def news(self, since: float = 0) -> list[str]:
        """The windows that came since the last look, by their titles."""
        return [t for when, t in self.fresh.values() if when >= since]

    def between(self, now: Image.Image | None = None) -> list[bytes]:
        """Small pictures of what came and went since the last look: not what Claude saw then, and not what the window shows now."""
        film = [f for f in list(self.film) if f[0] >= self.at]
        if len(film) < 2:
            return []
        end, out = cells(now) if now is not None else film[-1][1], []
        first = next((f for f in reversed(list(self.film)) if f[0] < self.at), None)
        for when, c, im in film:
            seen = [end, *([first[1]] if first else []), *(x[1] for x in out)]
            if all(moved(s, c) > TINY * 6 for s in seen):
                out.append((when, c, im))
        step = max(1, -(-len(out) // MOST))
        return [jpeg(im, 60) for _, _, im in out[::step]][:MOST]

    def calm(self, most: float, rest: float = .3) -> None:
        """Comes back when nothing has moved for `rest` seconds, or after `most`."""
        end = time.time() + most
        while time.time() < end and not self.off.is_set():
            if not self.film or time.time() - self.film[-1][0] > rest:
                return
            time.sleep(.03)

    def stop(self) -> None:
        self.off.set()


HOLD = re.compile(r"(?:claude,? )?(?:περιμενε|κατσε|στασου|κρατα|παυση|κανε παυση|pause|wait|hold on|hold it|one moment|warte|moment|attends|pausa|espera|aspetta|perimene|katse)"
                  r"(?: (?:λιγο|ενα λεπτο|μισο|μια στιγμη|a (?:bit|moment|second|minute)|un (?:instant|momento|attimo)|kurz|um pouco|ligo))?(?P<more>,? .{0,60})?")
ON = re.compile(r"(?:claude,? )?(?:ωραια|ενταξει|οκ|ok|all right|good|gut|bien|bene|bem)?,? ?(?:συνεχισε|συνεχεια|προχωρα|resume|continue|go on|carry on|weiter|mach weiter|continua|continuer|reprends|sigue|sinexise|synexise)(?: (?:απο εδω|απο εκει|from here|apo edo|von hier|d'ici|desde aqui|da qui|daqui))?")


def held(text: str) -> bool | None:
    """True: wait a moment. False: go on. None: something else. Only for words that come while a job runs."""
    t = plain(text).strip(" .,!;·?…")
    if ON.fullmatch(t):
        return False
    m = HOLD.fullmatch(t)
    # "wait, the other one" is a correction, "wait, I want to change something myself" is a pause
    return True if m and (not m["more"] or re.search(r"\b(?:εγω|μονοσ|i|myself|me|ich|moi|je|yo|io|eu|ego)\b", m["more"])) else None


BACK = ("The person asked you to wait, did something themselves in the meantime, and now says go on. Look at the new picture: what they changed stays as they made it. "
        "Do only what is still missing. Nothing that was agreed to before the pause counts any more.")


def changes(text: str) -> bool:
    """The words correct a job that runs, so it must not go on with the old plan first."""
    return bool(CHANGE.search(plain(text)))
